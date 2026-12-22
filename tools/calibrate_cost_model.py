"""Fit the cost model's calibration factors to a Wikells Sektionsdata export.

The cost-centre model prices every renovation candidate from public quantities and
price factors. This tool compares it with a licensed price book on the licence
holder's machine and fits one dimensionless factor per work type (``k_work``).

Only the factors, rounded to two significant figures, the edition they were fitted
to, the number of compared candidates and items and the width of their spread are
printed or written. No price, hour or item text from the price book leaves this process.

A factor fitted to one price-book item, multiplied by the public model price, would
give that item's price back. So a factor must rest on at least ``--min-items``
compared items (three by default) and is their geometric mean, which is no single
item's ratio. An item is one candidate compared with one price-book post: each
candidate is compared with its main post and with any further posts that describe the
same work (``wikells_cost_overlay.ALTERNATIVES``). Work types with fewer items are
pooled within their group (``POOLS``): together they share one factor when they reach
the minimum, and otherwise stay at 1.0. A work type with its own factor is kept out of
the pool, so that no two published factors differ by fewer than the minimum number of
items. The lowest and highest ratios are not stored, because each belongs to one item.

A candidate is compared per unit when both prices use the same single quantity, for
example SEK per m2 of element. Otherwise both are priced on a small reference
building, which needs epsm_core. Partial price-book estimates are left out.

Needs openpyxl: python -m pip install openpyxl

Run: python tools/calibrate_cost_model.py EXPORT.xlsx            (report only)
     python tools/calibrate_cost_model.py EXPORT.xlsx --write    (update the calibration file)
"""

import argparse
import json
import statistics
import sys
from math import floor, log10
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CALIBRATION = ROOT / "src" / "epsm_data" / "datasets" / "renovation" / "cost_calibration.json"
VAT = 1.25
MIN_ITEMS = 3
# Widest spread (highest over lowest ratio) a factor may have. Wider means the items
# disagree about the work, and the factor stays at 1.0.
MAX_SPREAD = 3.0
# Work types that are similar enough to share one factor when one of them has too few
# price-book items of its own.
POOLS = {
    "exterior_insulation": ("facade_board_render", "facade_board_brick",
                            "roof_board_above_deck"),
    "interior_insulation": ("interior_lining", "ceiling_boards", "floor_insulation_screed"),
    "windows": ("window_replacement", "window_glazing_upgrade"),
    "building_services": ("ventilation_ftx", "ventilation_exhaust", "heat_pump_install",
                          "pv_install", "fittings_swap"),
}
DESIGN_OUTDOOR_TEMPERATURE_C = -16.0


def rounded(value, figures=2):
    """Round to significant figures, so a factor cannot carry a price's digits."""
    return round(value, figures - 1 - floor(log10(abs(value))))


def reference_quantities(library, candidate):
    """Driver values of ``candidate`` on a three-storey reference building, or None."""
    try:
        from epsm_core import Building, Footprint
        from epsm_core.measures import apply_candidates
        from epsm_core.specs import GeometrySpec
    except ImportError:
        return None
    building = Building(
        preset="illustrative-reference",
        construction_set=library.get("mf_se02", state="existing").construction_set,
        geometry=GeometrySpec.from_footprint(
            Footprint.rectangle(20, 12), storeys=3, storey_height_m=2.8))
    try:
        child = apply_candidates(building, candidate, companions=False,
                                 design_outdoor_temperature_c=DESIGN_OUTDOOR_TEMPERATURE_C)
    except ValueError:
        return None
    return dict(child.stages[0].quantities[0].drivers)


def total(estimate, quantities=None):
    """Cost excluding VAT: per unit of the single driver, or on the given quantities."""
    amount = sum(item.rate * (1.0 if quantities is None else quantities[item.driver])
                 for item in estimate.items)
    return amount / VAT if estimate.includes_vat else amount


def overlay_key(overlay, candidate):
    """The overlay key that prices ``candidate``, by the catalogue's key rules, or None."""
    role = candidate.payload.target_role.value if candidate.payload.target_role else None
    for key in (candidate.candidate_id, f"{candidate.measure_type}/{role}",
                candidate.measure_type):
        if key in overlay:
            return key
    return None


def book_estimate(overlay, candidate):
    """The price-book estimate for ``candidate``, by the catalogue's overlay key rules."""
    from epsm_data.renovation.candidates import CostEstimate

    key = overlay_key(overlay, candidate)
    return None if key is None else CostEstimate.from_dict(overlay[key])


def ratios(library, renovations, overlay, model, indices, alternatives=None, composites=None):
    """Price book over uncalibrated model per candidate, one ratio per compared item.

    Each candidate is compared with its main price-book estimate and with the further
    estimates in ``alternatives`` under the same overlay key. A candidate in
    ``composites`` is compared only with the estimates rebuilt from resource lines for
    its own build-up. Returns the ratios per candidate and, for candidates left out,
    the reason.
    """
    from epsm_data.renovation.candidates import CostEstimate

    alternatives = alternatives or {}
    composites = composites or {}
    found, skipped = {}, {}
    for candidate_id in model.priced():
        candidate = renovations.get(candidate_id)
        key = overlay_key(overlay, candidate)
        if candidate_id in composites:
            books = [CostEstimate.from_dict(entry) for entry in composites[candidate_id]]
        elif key is None:
            skipped[candidate_id] = "no price-book item is mapped to it"
            continue
        else:
            books = [CostEstimate.from_dict(overlay[key]),
                     *(CostEstimate.from_dict(e) for e in alternatives.get(key, ()))]
        modelled = model.estimate(candidate, k_work=1.0)
        values, reasons = [], []
        for book in books:
            if book.coverage != "complete":
                reasons.append("the price-book estimate is partial")
                continue
            book = book.at_price_year(modelled.price_year, indices)
            drivers = {item.driver for item in (*book.items, *modelled.items)}
            quantities = None
            if len(drivers) > 1:
                quantities = reference_quantities(library, candidate)
                if quantities is None or not drivers <= set(quantities):
                    reasons.append("the prices use different quantities and the "
                                   "reference building cannot supply them")
                    continue
            values.append(total(book, quantities) / total(modelled, quantities))
        if values:
            found[candidate_id] = values
        else:
            skipped[candidate_id] = reasons[0]
    return found, skipped


def material_report(model, prices, indices, *, min_items=MIN_ITEMS, max_spread=MAX_SPREAD,
                    price_year=None):
    """Price book over model per material factor, per m3 of finished layer.

    Only material factors with at least ``min_items`` price-book lines are reported,
    as a rounded geometric mean and the width of the spread. This is a check on the
    model's assumed material prices; nothing is stored.
    """
    from epsm_data.renovation.candidates import CostEstimate

    report = {}
    for key, values in sorted(prices.items()):
        values = [v for v in values if v > 0]
        if len(values) < min_items:
            continue
        model_per_m3 = model.factor(key).value * (1 + model.waste)
        moved = []
        for value in values:
            book = CostEstimate.from_dict({
                "currency": "SEK", "price_year": price_year or model.price_year,
                "items": [{"category": "material", "rate": value,
                           "driver": "element_area_m2"}]})
            moved.append(book.at_price_year(model.price_year, indices).items[0].rate
                         / model_per_m3)
        factor, spread = _mean(moved)
        report[key] = {"ratio": factor, "lines": len(moved), "spread": spread,
                       "within_spread": max(moved) / min(moved) <= max_spread}
    return report


def _ranks(values):
    order = sorted(range(len(values)), key=values.__getitem__)
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def rank_agreement(first, second):
    """Spearman's rho, the share of pairs ordered differently and the largest rank shift."""
    a, b = _ranks(first), _ranks(second)
    rho = statistics.correlation(a, b) if len(a) > 2 else float("nan")
    pairs = [(i, j) for i in range(len(a)) for j in range(i + 1, len(a))]
    swapped = sum(1 for i, j in pairs if (first[i] - first[j]) * (second[i] - second[j]) < 0)
    return {"candidates": len(a), "spearman": round(rho, 2),
            "pairs_swapped": round(swapped / len(pairs), 2) if pairs else 0.0,
            "largest_rank_shift": int(max(abs(x - y) for x, y in zip(a, b))) if a else 0}


def rank_check(library, renovations, overlay, model, indices, composites=None):
    """Do the model and the price book rank the candidates the same way?

    Every candidate with a complete price-book estimate is priced on the same reference
    building, by the price book (its main post or first rebuilt estimate) and by the
    model, uncalibrated and calibrated. Only rank statistics are returned.
    """
    from epsm_data.renovation.candidates import CostEstimate

    composites = composites or {}
    book_costs, raw, calibrated = [], [], []
    for candidate_id in model.priced():
        candidate = renovations.get(candidate_id)
        if candidate_id in composites:
            book = CostEstimate.from_dict(composites[candidate_id][0])
        else:
            book = book_estimate(overlay, candidate)
        if book is None or book.coverage != "complete":
            continue
        quantities = reference_quantities(library, candidate)
        uncal = model.estimate(candidate, k_work=1.0)
        cal = model.estimate(candidate)
        book = book.at_price_year(model.price_year, indices)
        drivers = {item.driver for item in (*book.items, *uncal.items)}
        if quantities is None or not drivers <= set(quantities):
            continue
        book_costs.append(total(book, quantities))
        raw.append(total(uncal, quantities))
        calibrated.append(total(cal, quantities))
    return {"uncalibrated": rank_agreement(raw, book_costs),
            "calibrated": rank_agreement(calibrated, book_costs)}


def _mean(values):
    """Geometric mean and width of the spread (highest over lowest), both rounded."""
    return (rounded(statistics.geometric_mean(values)),
            rounded(max(values) / min(values)))


def fit(model, found, *, min_items=MIN_ITEMS, pools=None, max_spread=MAX_SPREAD):
    """One factor per work type that has enough price-book items behind it.

    ``found`` maps each candidate to its ratios, one per compared item. A work type
    with at least ``min_items`` items gets their geometric mean. Those with fewer, but
    at least one, are pooled with the other such work types of their pool and get the
    pooled geometric mean when together they reach ``min_items``. Every other work type
    is left out and stays at 1.0, and so is one whose items spread wider than
    ``max_spread`` (highest over lowest ratio). Each row gives the factor, its basis, the number of
    candidates and items behind it and the width of their spread.
    """
    if min_items < 2:
        raise ValueError("min_items must be at least 2: one item would give its price back")
    pools = POOLS if pools is None else pools
    by_work = {}
    for candidate_id, values in found.items():
        by_work.setdefault(model.measures[candidate_id]["work_type"], []).append(
            list(values))
    items = {work: [r for values in rows for r in values] for work, rows in by_work.items()}
    pool_of = {work: name for name, members in pools.items() for work in members}
    fitted = {}
    for work in sorted(by_work):
        basis, members = "own items", [work]
        if len(items[work]) < min_items:
            name = pool_of.get(work)
            members = [member for member in pools.get(name, ())
                       if 0 < len(items.get(member, ())) < min_items]
            if sum(len(items[member]) for member in members) < min_items:
                continue
            basis = f"pooled: {name}"
        values = [r for member in members for r in items[member]]
        if max(values) / min(values) > max_spread:
            continue
        factor, spread = _mean(values)
        fitted[work] = {"k_work": factor, "basis": basis,
                        "candidates": sum(len(by_work[member]) for member in members),
                        "items": len(values), "spread": spread}
    return fitted


def calibrate(export, *, calibration=CALIBRATION, write=False, min_items=MIN_ITEMS,
              max_spread=MAX_SPREAD):
    """Fit the factors; with ``write`` store them in ``calibration``. Returns the report.

    Work types that are not fitted are written as 1.0, so a factor from an earlier
    run with fewer items behind it does not survive.
    """
    sys.path.insert(0, str(ROOT / "src"))
    sys.path.insert(0, str(ROOT / "tools"))
    import wikells_cost_overlay

    from epsm_data import Catalogue, RenovationCatalogue
    from epsm_data.lifecycle import load_cost_indices
    from epsm_data.renovation import load_cost_model

    library = Catalogue.load()
    model = load_cost_model()
    indices = load_cost_indices()
    found, skipped = ratios(library, RenovationCatalogue.load(library),
                            wikells_cost_overlay.build_overlay(export), model, indices,
                            wikells_cost_overlay.build_alternatives(export),
                            wikells_cost_overlay.build_composites(export))
    fitted = fit(model, found, min_items=min_items, max_spread=max_spread)
    overlay = wikells_cost_overlay.build_overlay(export)
    ranking = rank_check(library, RenovationCatalogue.load(library), overlay, model, indices,
                         wikells_cost_overlay.build_composites(export))
    materials = material_report(model, wikells_cost_overlay.material_prices(export), indices,
                                min_items=min_items, max_spread=max_spread,
                                price_year=wikells_cost_overlay.PRICE_YEAR)
    report = {"fitted_to": wikells_cost_overlay.DATABASE, "price_year": model.price_year,
              "min_items": min_items, "max_spread": max_spread, "work_types": fitted,
              "not_fitted": sorted(set(model.k_work) - set(fitted)), "left_out": skipped,
              "materials": materials, "ranking": ranking}
    if write:
        path = Path(calibration)
        data = json.loads(path.read_text(encoding="utf-8"))
        data["fitted_to"] = wikells_cost_overlay.DATABASE
        data["k_work"] = {work: fitted[work]["k_work"] if work in fitted else 1.0
                          for work in data["k_work"]}
        data["min_items"] = min_items
        data["max_spread"] = max_spread
        data["fit"] = {work: {key: row[key] for key in ("basis", "candidates", "items", "spread")}
                       for work, row in fitted.items()}
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def main(arguments=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("export", help="Wikells Sektionsdata export (.xlsx)")
    parser.add_argument("--write", action="store_true",
                        help="store the fitted factors in the calibration file")
    parser.add_argument("--calibration", default=CALIBRATION,
                        help="calibration file to update (the packaged one by default)")
    parser.add_argument("--min-items", type=int, default=MIN_ITEMS,
                        help="fewest price-book items a factor may rest on (default 3)")
    parser.add_argument("--max-spread", type=float, default=MAX_SPREAD,
                        help="widest highest-over-lowest ratio a factor may have (default 3)")
    options = parser.parse_args(arguments)
    report = calibrate(options.export, calibration=options.calibration, write=options.write,
                       min_items=options.min_items, max_spread=options.max_spread)
    print(f"Fitted to {report['fitted_to']}, model price year {report['price_year']}, "
          f"at least {report['min_items']} items per factor, spread at most "
          f"{report['max_spread']:g}")
    for work, row in report["work_types"].items():
        print(f"  {work:28s} k_work {row['k_work']:<6g} {row['basis']}, "
              f"{row['candidates']} candidates, {row['items']} items, "
              f"highest over lowest ratio {row['spread']:g}")
    for work in report["not_fitted"]:
        print(f"  {work:28s} too few items or too wide a spread, 1.0")
    for key, row in report["materials"].items():
        print(f"  material {key:30s} price book / model {row['ratio']:g} per m3, "
              f"{row['lines']} lines, highest over lowest {row['spread']:g}"
              + ("" if row["within_spread"] else " (too wide to rely on)"))
    for name, row in report["ranking"].items():
        print(f"  ranking, {name} model vs price book on a reference building: "
              f"{row['candidates']} candidates, Spearman {row['spearman']:g}, "
              f"{row['pairs_swapped']:.0%} of pairs in a different order, "
              f"largest rank shift {row['largest_rank_shift']}")
    for candidate_id, reason in report["left_out"].items():
        print(f"  left out {candidate_id}: {reason}")
    print("Written to the calibration file." if options.write
          else "Nothing written; add --write to store the factors.")


if __name__ == "__main__":
    main()
