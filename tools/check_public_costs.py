"""Compare the cost-centre model with the public example costs bundled in the catalogue.

EPSM's costs are per-job contractor costs with a stated scope, calibrated to a price
book. The bundled public costs (BeBo's 2024 table, republished by Boverket, and the
other sources in the catalogue) are one example per measure for a typical job, so they
are a range check on the model, not a target.

Some BeBo examples price the whole job, for example a facade renovation that includes
the added insulation. The same table prices the job without the energy measure, and the
difference is what the energy measure adds. Where it does, the check gives both: the
model's scope (the added layers or the new window) should lie between the increment and
the whole job.

Only public figures are read: the catalogue's bundled costs and the public model with
the calibration factors in the repository.

Run: python tools/check_public_costs.py           (print the table)
     python tools/check_public_costs.py --write   (update the table in the docs)
"""

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "renovation-catalogue.md"
START, END = "<!-- public-check:start -->", "<!-- public-check:end -->"
VAT = 1.25
# Work without the energy measure, from the same BeBo table and in the same unit as the
# bundled whole-job example: facade renovation without insulation and renovating the
# existing windows (BeBo 2024, Vägledning: Lönsamhet och kostnader, 2023 prices).
WITHOUT_MEASURE = {
    "facade_board_render": 3200.0,
    "window_replacement": 3700.0,
    "window_glazing_upgrade": 3700.0,
}


def _total(estimate, quantities=None):
    amount = sum(item.rate * (1.0 if quantities is None else quantities[item.driver])
                 for item in estimate.items)
    return amount / VAT if estimate.includes_vat else amount


def _reference_quantities(library, candidate):
    sys.path.insert(0, str(ROOT / "tools"))
    from calibrate_cost_model import reference_quantities

    return reference_quantities(library, candidate)


def compare():
    """One row per candidate with a complete public cost and a model price."""
    sys.path.insert(0, str(ROOT / "src"))
    from epsm_data import Catalogue, RenovationCatalogue
    from epsm_data.lifecycle import load_cost_indices
    from epsm_data.renovation import load_cost_model

    library = Catalogue.load()
    renovations = RenovationCatalogue.load(library)
    model = load_cost_model()
    indices = load_cost_indices()
    rows = []
    for candidate_id in model.priced():
        candidate = renovations.get(candidate_id)
        public = candidate.cost
        if public is None or public.coverage != "complete":
            continue
        rate = public.items[0].rate if len(public.items) == 1 else None
        public = public.at_price_year(model.price_year, indices)
        uncalibrated = model.estimate(candidate, k_work=1.0)
        calibrated = model.estimate(candidate)
        drivers = {item.driver for item in (*public.items, *uncalibrated.items)}
        quantities = None
        if len(drivers) > 1:
            quantities = _reference_quantities(library, candidate)
            if quantities is None or not drivers <= set(quantities):
                continue
        work = model.measures[candidate_id]["work_type"]
        whole = _total(public, quantities)
        increment = None
        if work in WITHOUT_MEASURE and rate:
            # Both figures are from the same table and year, so the share the energy
            # measure adds is kept when the whole-job price is moved to the model's year.
            increment = whole * (1 - WITHOUT_MEASURE[work] / rate)
        rows.append({
            "candidate": candidate_id, "work_type": work,
            "uncalibrated": _total(uncalibrated, quantities) / whole,
            "calibrated": _total(calibrated, quantities) / whole,
            "increment": None if increment is None else _total(calibrated, quantities) / increment,
            "fitted": bool(model.fitted_work_types) and work in model.fitted_work_types,
        })
    return rows


def table(rows):
    """The comparison as a Markdown table."""
    lines = ["| Candidate | Work type | Model / public, uncalibrated | Model / public, "
             "calibrated | Model / energy-measure increment |", "|---|---|---|---|---|"]
    for row in rows:
        increment = "" if row["increment"] is None else f"{row['increment']:.2f}"
        fitted = "" if row["fitted"] else " (not fitted)"
        lines.append(f"| `{row['candidate']}` | {row['work_type']}{fitted} | "
                     f"{row['uncalibrated']:.2f} | {row['calibrated']:.2f} | {increment} |")
    return "\n".join(lines)


def write(text, doc=DOC):
    content = Path(doc).read_text(encoding="utf-8")
    pattern = re.compile(re.escape(START) + ".*?" + re.escape(END), re.S)
    if not pattern.search(content):
        raise ValueError(f"{doc} has no {START} ... {END} block")
    Path(doc).write_text(pattern.sub(lambda _: f"{START}\n{text}\n{END}", content),
                         encoding="utf-8")


def main(arguments=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--write", action="store_true", help="update the table in the docs")
    options = parser.parse_args(arguments)
    text = table(compare())
    print(text)
    if options.write:
        write(text)


if __name__ == "__main__":
    main()
