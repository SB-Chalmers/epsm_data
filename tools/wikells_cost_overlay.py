"""Build a private renovation cost overlay from a Wikells Sektionsdata export.

Wikells prices are licensed. This tool only records which work items price which
measure; the overlay it writes holds the numbers and must stay outside the
repository. Load it with ``RenovationCatalogue.load(library, costs=path)``.

Needs openpyxl, which no package extra installs: python -m pip install openpyxl

Run: python tools/wikells_cost_overlay.py EXPORT.xlsx OVERLAY.json
"""

import json
import statistics
import sys
from pathlib import Path

import openpyxl

PRICE_YEAR = 2026
DATABASE = "Wikells Sektionsdata ROT 2026-10-01"

# Measure-type or candidate keys -> (Wikells post code, Core driver, per-unit divisor).
ENVELOPE = {
    "insulate_wall": ("7.039", "element_area_m2"),
    "insulate_roof/TOP_FLOOR": ("9.032", "element_area_m2"),
    "insulate_roof/ROOF": ("11.024", "element_area_m2"),
    "insulate_basement/BASEMENT_WALL": ("6.005", "element_area_m2"),
    "insulate_basement/GROUND_FLOOR": ("4.022", "element_area_m2"),
    # Candidate-specific posts where the type default does not describe the work.
    "insulate_wall.interior_wood_fibre_70": ("7.029", "element_area_m2"),
    "insulate_wall.interior_stone_wool_70": ("7.029", "element_area_m2"),
    "insulate_basement.ceiling_stone_wool_100": ("9.028", "element_area_m2"),
}
PROXY_NOTES = {
    "insulate_wall.interior_wood_fibre_70": "Priced as interior mineral-wool lining; wood fibre not separately priced.",
    "insulate_roof/TOP_FLOOR": "Loose-fill attic insulation; cellulose and wood fibre priced as glass wool "
                               "(Wikells snedtak posts 11.020-11.022 differ by under 1 %).",
    "insulate_basement.ceiling_stone_wool_100": "Underside insulation of a floor over an unheated basement.",
}
# Further posts that describe the same work as a candidate's main post above. The
# calibration compares the candidate with each of them as well, so that a work type with
# few candidates can still rest on three or more price-book items. The overlay itself
# keeps one estimate per key and does not use them.
ALTERNATIVES = {}
# Where no post has a candidate's build-up, the calibration rebuilds it from resource
# lines instead: each variant is a list of (post, line row, factor) whose material cost is
# scaled by ``factor`` (the candidate's layer thickness over the line's), while labour and
# subcontracted cost are kept as they are. The candidate is then compared with these
# variants and not with whole posts. Line costs are per unit of their post (m2 here).
COMPOSITES = {
    # Stone wool board 100 mm fixed to the underside of a basement ceiling.
    "insulate_basement.ceiling_stone_wool_100": (
        (("9.028", 8, 1.0),),                      # 100 board fixed from below (EPS board)
        (("9.029", 6, 1.0), ("9.029", 7, 100 / 45)),  # battens and stone wool board
        (("9.031", 1, 1.0),),                      # 100 stone wool on a timber floor
    ),
    # EPS 45 mm and a 50 mm screed on an existing slab.
    "insulate_basement.floor_eps_45_screed_50": (
        (("4.022", 5, 45 / 100), ("9.025", 3, 1.0)),   # EPS on slab, 50 overlay concrete
        (("9.028", 8, 45 / 100), ("9.025", 3, 1.0)),   # EPS board, 50 overlay concrete
        (("4.022", 5, 45 / 100), ("4.009", 1, 50 / 30)),  # EPS on slab, levelling screed
    ),
}
# Resource lines that price one of the model's material factors, with the line's layer
# thickness in metres. Used for a report of SEK per m3 against the model's factors.
MATERIAL_LINES = {
    "material.stone_wool_batts": (("7.029", 8, 0.045), ("7.031", 4, 0.070),
                                  ("6.004", 8, 0.070), ("6.005", 6, 0.095),
                                  ("9.029", 7, 0.045), ("9.031", 1, 0.100)),
    "material.gypsum_board": (("7.029", 9, 0.013), ("7.031", 7, 0.013), ("6.004", 9, 0.013),
                              ("6.005", 8, 0.013), ("9.032", 6, 0.013)),
    "material.eps": (("4.022", 5, 0.100), ("9.028", 8, 0.100), ("11.024", 3, 0.100)),
}
WINDOW_STANDARD, WINDOW_LOW_ENERGY, WINDOW_REMOVAL = "16.029", "16.031", "16.001"
LOW_ENERGY_U = 0.85
VENTILATION_TERMINAL = "200x200 tallriksventil-al"


def measures(path):
    workbook = openpyxl.load_workbook(path, read_only=True)
    rows = list(workbook["Measures"].iter_rows(values_only=True))
    header = rows[0]
    posts = {row[header.index("Code")]: dict(zip(header, row)) for row in rows[1:]}
    prices = list(workbook["PriceList"].iter_rows(values_only=True))
    return posts, prices


def post_items(post, driver, *, divisor=1.0, label=None):
    """Split one post's unit price into material, labour, subcontractor and overhead."""
    source = f"{DATABASE} {post['Code']} {post['Measure']} ({post['Unit']})"
    description = label or post["Measure"]
    items = []
    for category, column in (("material", "Material_SEK"), ("labour", "Labour_SEK"),
                             ("subcontractor", "Subcontractor_SEK"), ("overhead", "Overhead_SEK")):
        value = (post[column] or 0.0) / divisor
        if value <= 0:
            continue
        item = {"category": category, "rate": round(value, 2), "driver": driver,
                "description": description, "source": source}
        if category == "labour":
            item["labour_hours"] = round((post["Labour_h"] or 0.0) / divisor, 4)
        items.append(item)
    return items


def estimate(items, *, missing=(), notes=()):
    return {"currency": "SEK", "price_year": PRICE_YEAR, "items": items,
            "coverage": "partial" if missing else "complete", "missing_scope": list(missing),
            "includes_vat": False, "source_references": [DATABASE], "notes": list(notes)}


def build_overlay(export):
    """Return the cost overlay for a Sektionsdata export, keyed as the catalogue expects."""
    from epsm_data import Catalogue, RenovationCatalogue

    posts, prices = measures(export)
    hourly = statistics.median(p["Labour_SEK"] / p["Labour_h"] for p in posts.values()
                               if p["Labour_h"] and p["Labour_SEK"])
    overlay = {}
    for key, (code, driver) in ENVELOPE.items():
        overlay[key] = estimate(post_items(posts[code], driver), notes=[
            "One representative work item per measure type and role; layer thicknesses of "
            "individual candidates are not re-priced.", *([PROXY_NOTES[key]] if key in PROXY_NOTES else [])])
    renovations = RenovationCatalogue.load(Catalogue.load())
    for candidate in renovations.filter("replace_window"):
        code = WINDOW_LOW_ENERGY if candidate.payload.window.u_value <= LOW_ENERGY_U else WINDOW_STANDARD
        overlay[candidate.candidate_id] = estimate(
            post_items(posts[code], "window_count") + post_items(
                posts[WINDOW_REMOVAL], "window_count", label="Existing window removed"),
            notes=["Priced per 9x12 window unit; window_count uses the candidate's typical area."])
    header = prices[0]
    terminal = next(dict(zip(header, row)) for row in prices[1:]
                    if row[header.index("Benämning")] == VENTILATION_TERMINAL)
    def terminal_items(driver):
        return [
            {"category": "material", "rate": round(terminal["Material"], 2), "driver": driver,
             "description": "Air terminal, builder supply", "source": f"{DATABASE} price list ZSD {VENTILATION_TERMINAL}"},
            {"category": "labour", "rate": round(terminal["Tid"] * hourly, 2), "driver": driver,
             "labour_hours": terminal["Tid"], "description": "Air terminal, builder fitting",
             "source": f"{DATABASE} price list ZSD; labour at the median implied rate {hourly:.0f} SEK/h"}]
    overlay["upgrade_ventilation"] = estimate(
        terminal_items("supply_terminal_count") + terminal_items("exhaust_terminal_count"),
        missing=("air handling units and fans", "ductwork supply and installation",
                 "controls, commissioning and builder's work in shafts"),
        notes=["Wikells ROT prices ventilation installation as a zero subcontractor placeholder "
               "(20.004 LUFT); only builder-side terminals are priced."])
    return overlay


def resources(path):
    """Resource lines by (post code, row); costs and hours are per unit of the post."""
    workbook = openpyxl.load_workbook(path, read_only=True)
    if "Resources" not in workbook.sheetnames:
        return {}
    rows = list(workbook["Resources"].iter_rows(values_only=True))
    header = rows[0]
    return {(row[header.index("Code")], row[header.index("Row")]): dict(zip(header, row))
            for row in rows[1:]}


def composite(posts, lines, parts, driver="element_area_m2"):
    """A price-book estimate rebuilt from resource lines, with the posts' own overhead."""
    material = labour = hours = subcontractor = 0.0
    shares = []
    for code, row, factor in parts:
        line, post = lines[(code, row)], posts[code]
        material += (line["Material_SEK"] or 0.0) * factor
        line_hours = line["Labour_h"] or 0.0
        hours += line_hours
        if post["Labour_h"]:
            labour += line_hours * post["Labour_SEK"] / post["Labour_h"]
        subcontractor += line["Subcontractor_SEK"] or 0.0
        direct = post.get("Direct_cost_SEK") or sum(
            post[c] or 0.0 for c in ("Material_SEK", "Labour_SEK", "Subcontractor_SEK"))
        if direct:
            shares.append((post["Overhead_SEK"] or 0.0) / direct)
    overhead = (material + labour + subcontractor) * (statistics.mean(shares) if shares else 0.0)
    source = f"{DATABASE} resource lines"
    items = []
    for category, value in (("material", material), ("labour", labour),
                            ("subcontractor", subcontractor), ("overhead", overhead)):
        if value > 0:
            item = {"category": category, "rate": round(value, 2), "driver": driver,
                    "description": "Rebuilt from resource lines", "source": source}
            if category == "labour":
                item["labour_hours"] = round(hours, 4)
            items.append(item)
    return estimate(items, notes=["Rebuilt from price-book resource lines for the calibration."])


def build_composites(export):
    """The rebuilt estimates per candidate, for the calibration only."""
    posts, _ = measures(export)
    lines = resources(export)
    return {key: [composite(posts, lines, parts) for parts in variants]
            for key, variants in COMPOSITES.items()
            if all((code, row) in lines for parts in variants for code, row, _ in parts)}


def material_prices(export):
    """Price-book material cost per m3 of finished layer, per model material factor."""
    lines = resources(export)
    return {key: [(lines[(code, row)]["Material_SEK"] or 0.0) / thickness
                  for code, row, thickness in entries if (code, row) in lines]
            for key, entries in MATERIAL_LINES.items()}


def build_alternatives(export):
    """Return the further price-book estimates per overlay key, for the calibration only."""
    posts, _ = measures(export)
    return {key: [estimate(post_items(posts[code], driver), notes=[
                "Alternative work item for the calibration; not used as the candidate's cost."])
                  for code, driver in entries]
            for key, entries in ALTERNATIVES.items()}


def main(export, target):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    overlay = build_overlay(export)
    Path(target).write_text(json.dumps({"source": DATABASE, "costs": overlay}, indent=2,
                                       ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(overlay)} cost estimates -> {target}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
