"""Write the price index series per cost centre into the bundled cost indices.

Statistics Sweden's construction cost index for dwellings (BKI, excluding wage drift
and VAT, 1968=100) has one yearly series per cost type for multi-family buildings and
for group-built single-family houses. This script reads the saved extract and writes
one series per EPSM cost centre, so that a cost in one year's prices can be moved to
another year one cost centre at a time.

Run: python tools/build_cost_indices.py
"""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXTRACT = ROOT / "evidence" / "lifecycle_sources" / "scb_pr0502_construction_cost_index_annual.csv"
DATASET = ROOT / "src" / "epsm_data" / "datasets" / "lifecycle" / "cost_indices.json"

FIRST_YEAR = 1990
BUILDINGS = {"FLERBO": "multi_family", "GRUPPSMÅ": "single_family"}
# EPSM cost centre -> (SCB cost type, what the series covers).
CENTRES = {
    "material": ("MATERIAL", "Building, plumbing and electrical materials"),
    "labour": ("ARBL", "Wages of construction workers, excluding wage drift"),
    "plant": ("MASK", "Machinery"),
    "transport": ("TRANS", "Transport, fuel and electricity"),
    "overhead": ("OMK", "Contractor's overheads, including salaried staff"),
    "subcontractor": ("ETTILLFEM", "Contractor's cost: materials, wages, machinery, "
                                   "transport and overheads together"),
    "client": ("BYGGKOST", "Client's costs, such as design, interest and fees"),
    "total": ("TOTAL", "Whole construction cost"),
}
SOURCE = {
    "scb-bki-pr0502": {
        "title": "Byggkostnadsindex (BKI) för bostäder exkl. löneglidning och moms, 1968=100, "
                 "efter hustyp och kostnadsslag. År",
        "publisher": "Statistics Sweden (SCB)",
        "version": "Table PR0502A/FPIBOAr, years 1975-2025",
        "year": 2026,
        "url": "https://www.statistikdatabasen.scb.se/pxweb/sv/ssd/START__PR__PR0502__PR0502A/FPIBOAr/",
        "licence": "CC0, Statistics Sweden's open data",
        "note": "Yearly index per cost type for multi-family buildings (flerbostadshus) and "
                "group-built single-family houses (gruppbyggda småhus). New construction; "
                "used for renovation work for want of a renovation index.",
    },
}


def main():
    values = {}
    with EXTRACT.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            if int(row["year"]) >= FIRST_YEAR:
                values.setdefault((row["building_type"], row["cost_type"]), {})[
                    int(row["year"])] = float(row["index_1968_100"])
    series = []
    for scb_building, building in BUILDINGS.items():
        for centre, (cost_type, covers) in CENTRES.items():
            by_year = values[scb_building, cost_type]
            series.append({
                "cost_centre": centre, "building": building, "scb_cost_type": cost_type,
                "covers": covers, "source": "scb-bki-pr0502", "status": "sourced",
                "values": {str(year): by_year[year] for year in sorted(by_year)}})
    data = {
        "schema_version": 1,
        "basis": ("Price index per cost centre and year, 1968=100, excluding VAT. Only ratios "
                  "between two years of one series are meaningful."),
        "sources": SOURCE,
        "series": series,
    }
    DATASET.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(series)} series -> {DATASET}")


if __name__ == "__main__":
    main()
