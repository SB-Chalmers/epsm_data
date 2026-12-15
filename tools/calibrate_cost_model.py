"""Fit the cost model's calibration factors to a Wikells Sektionsdata export.

The cost-centre model prices every renovation candidate from public quantities and
price factors. This tool compares it with a licensed price book on the licence
holder's machine and fits one dimensionless factor per work type (``k_work``).

Only the factors, rounded to two significant figures, the edition they were fitted
to and the spread of price book over model are printed or written. No price, hour or
item text from the price book leaves this process.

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


def book_estimate(overlay, candidate):
    """The price-book estimate for ``candidate``, by the catalogue's overlay key rules."""
    from epsm_data.renovation.candidates import CostEstimate

    role = candidate.payload.target_role.value if candidate.payload.target_role else None
    for key in (candidate.candidate_id, f"{candidate.measure_type}/{role}",
                candidate.measure_type):
        if key in overlay:
            return CostEstimate.from_dict(overlay[key])
    return None


def ratios(library, renovations, overlay, model, indices):
    """Price book over uncalibrated model per candidate, and why others were left out."""
    found, skipped = {}, {}
    for candidate_id in model.priced():
        candidate = renovations.get(candidate_id)
        book = book_estimate(overlay, candidate)
        if book is None:
            skipped[candidate_id] = "no price-book item is mapped to it"
            continue
        if book.coverage != "complete":
            skipped[candidate_id] = "the price-book estimate is partial"
            continue
        modelled = model.estimate(candidate, k_work=1.0)
        book = book.at_price_year(modelled.price_year, indices)
        drivers = {item.driver for item in (*book.items, *modelled.items)}
        quantities = None
        if len(drivers) > 1:
            quantities = reference_quantities(library, candidate)
            if quantities is None or not drivers <= set(quantities):
                skipped[candidate_id] = ("the prices use different quantities and the "
                                         "reference building cannot supply them")
                continue
        found[candidate_id] = total(book, quantities) / total(modelled, quantities)
    return found, skipped


def fit(model, found):
    """Median ratio per work type, with the number of candidates and their spread."""
    by_work = {}
    for candidate_id, ratio in found.items():
        by_work.setdefault(model.measures[candidate_id]["work_type"], []).append(ratio)
    return {work: {"k_work": rounded(statistics.median(values)), "candidates": len(values),
                   "lowest_ratio": rounded(min(values)), "highest_ratio": rounded(max(values))}
            for work, values in sorted(by_work.items())}


def calibrate(export, *, calibration=CALIBRATION, write=False):
    """Fit the factors; with ``write`` store them in ``calibration``. Returns the report."""
    sys.path.insert(0, str(ROOT / "src"))
    sys.path.insert(0, str(ROOT / "tools"))
    import wikells_cost_overlay

    from epsm_data import Catalogue, RenovationCatalogue
    from epsm_data.lifecycle import load_cost_indices
    from epsm_data.renovation import load_cost_model

    library = Catalogue.load()
    model = load_cost_model()
    found, skipped = ratios(library, RenovationCatalogue.load(library),
                            wikells_cost_overlay.build_overlay(export), model,
                            load_cost_indices())
    fitted = fit(model, found)
    report = {"fitted_to": wikells_cost_overlay.DATABASE, "price_year": model.price_year,
              "work_types": fitted,
              "not_fitted": sorted(set(model.k_work) - set(fitted)), "left_out": skipped}
    if write:
        path = Path(calibration)
        data = json.loads(path.read_text(encoding="utf-8"))
        data["fitted_to"] = wikells_cost_overlay.DATABASE
        data["k_work"].update({work: row["k_work"] for work, row in fitted.items()})
        data["fit"] = {work: {key: row[key] for key in
                              ("candidates", "lowest_ratio", "highest_ratio")}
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
    options = parser.parse_args(arguments)
    report = calibrate(options.export, calibration=options.calibration, write=options.write)
    print(f"Fitted to {report['fitted_to']}, model price year {report['price_year']}")
    for work, row in report["work_types"].items():
        print(f"  {work:28s} k_work {row['k_work']:<6g} from {row['candidates']} candidate(s), "
              f"ratios {row['lowest_ratio']:g} to {row['highest_ratio']:g}")
    for work in report["not_fitted"]:
        print(f"  {work:28s} not fitted, stays as it is")
    for candidate_id, reason in report["left_out"].items():
        print(f"  left out {candidate_id}: {reason}")
    print("Written to the calibration file." if options.write
          else "Nothing written; add --write to store the factors.")


if __name__ == "__main__":
    main()
