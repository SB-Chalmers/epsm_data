"""Write the scenario climate-factor trajectories into the bundled carrier scenarios.

Energimyndigheten's long-term scenarios 2025 give electricity generation and district
heating supply by technology and fuel, but no climate factor per kWh. This script turns
each scenario's mixes into yearly kgCO2e/kWh trajectories:

Electricity
    Domestic net generation weighted by IPCC AR5 WGIII Annex III lifecycle medians per
    technology (``ELECTRICITY_G_PER_KWH``). Net trade is left out.

District heating
    Fuel and technology supply weighted by Boverket klimatdatabas factors for the fuels
    it lists, the same year's electricity factor for electric boilers and heat pumps, and
    zero for waste heat. Coal and "other fuels" (mainly waste and peat) have no Boverket
    record; they share one residual factor, calibrated so that 2023 matches
    Energiföretagen's national average. Emissions are divided by deliveries, so network
    losses are included and none of the emissions are moved to CHP electricity.

Years between the published points (2023 statistics, then every five years 2030-2060)
are interpolated linearly. Every trajectory holds its 2060 value after 2060.

Run: python tools/build_carrier_scenarios.py
"""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence" / "lifecycle_sources"
DATASET = ROOT / "src" / "epsm_data" / "datasets" / "lifecycle" / "carrier_scenarios.json"

SCENARIOS = {
    "Lokal miljöhänsyn": "lokal_miljohansyn",
    "Globalt miljöperspektiv": "globalt_miljoperspektiv",
    "Regional försörjning": "regional_forsorjning",
    "Internationell tillväxt": "internationell_tillvaxt",
}
BASE_YEAR = 2023
LAST_YEAR = 2060

#: IPCC AR5 WGIII Annex III, Table A.III.2, lifecycle median, gCO2e/kWh.
ELECTRICITY_G_PER_KWH = {
    "Vattenkraft": 24,           # hydropower
    "Vindkraft, land": 11,       # wind onshore
    "Vindkraft, hav": 12,        # wind offshore
    "Kärnkraft, befintlig": 12,  # nuclear
    "Kärnkraft, ny": 12,
    "Solkraft, tak": 41,         # PV rooftop
    "Solkraft, mark": 48,        # PV utility
    "Kraftvärme": 230,           # CHP, as biomass dedicated
    "Industriell kraftvärme": 230,
    "Övrig värmekraft": 490,     # other thermal, as gas combined cycle
}
ELECTRICITY_SERIES_IGNORED = {"Totalt", "Import minus export", "Elanvändning"}

#: Boverket klimatdatabas 02.07.000, GWP-GHG A1-A3, kg/MJ converted to g/kWh (x 3600).
DISTRICT_HEATING_G_PER_KWH_FUEL = {
    "Biobränslen": 0.006 * 3600,          # forest wood chips
    "Petroleumprodukter": 0.081 * 3600,   # fuel oil, mean of 1 and 2-5
    "Naturgas": 0.0742 * 3600,            # natural gas
    "Spillvärme": 0.0,                    # waste heat
    "Kärnbränsle": 0.0,
}
DISTRICT_HEATING_ELECTRIC = {"Elpannor": 1.0, "Värmepumpar": 1 / 3.0}  # kWh el per kWh
DISTRICT_HEATING_RESIDUAL = ("Kol inkl. koks- och masugnsgas", "Övriga bränslen")
DISTRICT_HEATING_DELIVERIES = "Fjärrvärmeleveranser"
ENERGIFORETAGEN_2023 = 0.0535  # kgCO2e/kWh delivered heat, national average


def _read(name):
    table = {}
    with open(EVIDENCE / name, encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            key = (row["scenario"], int(row["year"]))
            table.setdefault(key, {})[row["series"]] = float(row["twh"])
    return table


def electricity_factor(mix):
    """kgCO2e per kWh of domestic net generation."""
    unknown = set(mix) - set(ELECTRICITY_G_PER_KWH) - ELECTRICITY_SERIES_IGNORED
    if unknown:
        raise ValueError(f"No factor for electricity series {sorted(unknown)}")
    generation = {k: v for k, v in mix.items() if k in ELECTRICITY_G_PER_KWH}
    total = sum(generation.values())
    return sum(v * ELECTRICITY_G_PER_KWH[k] for k, v in generation.items()) / total / 1000


def _district_heating_parts(supply, electricity):
    known = residual = 0.0
    for series, twh in supply.items():
        if series == DISTRICT_HEATING_DELIVERIES:
            continue
        if series in DISTRICT_HEATING_G_PER_KWH_FUEL:
            known += twh * DISTRICT_HEATING_G_PER_KWH_FUEL[series] / 1000
        elif series in DISTRICT_HEATING_ELECTRIC:
            known += twh * DISTRICT_HEATING_ELECTRIC[series] * electricity
        elif series in DISTRICT_HEATING_RESIDUAL:
            residual += twh
        else:
            raise ValueError(f"No factor for district heating series {series!r}")
    return known, residual, supply[DISTRICT_HEATING_DELIVERIES]


def residual_factor(supply, electricity):
    """kgCO2e/kWh for coal and other fuels so that the base year matches Energiföretagen."""
    known, residual, deliveries = _district_heating_parts(supply, electricity)
    return (ENERGIFORETAGEN_2023 * deliveries - known) / residual


def district_heating_factor(supply, electricity, residual_kg):
    known, residual, deliveries = _district_heating_parts(supply, electricity)
    return (known + residual * residual_kg) / deliveries


def _interpolate(points):
    years = sorted(points)
    values = []
    for start, end in zip(years, years[1:]):
        for year in range(start, end):
            share = (year - start) / (end - start)
            values.append(points[start] + share * (points[end] - points[start]))
    values.append(points[years[-1]])
    return [round(v, 5) for v in values]


def build():
    electricity = _read("energimyndigheten_ls2025_electricity_generation.csv")
    heat = _read("energimyndigheten_ls2025_district_heating_supply.csv")
    base_el = electricity_factor(electricity[("Statistik", BASE_YEAR)])
    residual = residual_factor(heat[("Statistik", BASE_YEAR)], base_el)
    trajectories = []
    for label, scenario in SCENARIOS.items():
        years = sorted(y for (s, y) in electricity if s == label)
        el = {BASE_YEAR: base_el}
        dh = {BASE_YEAR: ENERGIFORETAGEN_2023}
        for year in years:
            el[year] = electricity_factor(electricity[(label, year)])
            dh[year] = district_heating_factor(heat[(label, year)], el[year], residual)
        if max(el) != LAST_YEAR:
            raise ValueError(f"{label} ends in {max(el)}, not {LAST_YEAR}")
        for carrier, points, method in (
            ("electricity", el, "IPCC AR5 lifecycle medians on the scenario's domestic "
             "generation"),
            ("district_heating", dh, "Boverket fuel factors on the scenario's supply, coal and "
             f"other fuels at {residual:.3f} kgCO2e/kWh (calibrated to Energiföretagen 2023)"),
        ):
            trajectories.append({
                "carrier": carrier, "quantity": "climate_factor", "scenario": scenario,
                "unit": "kgCO2e/kWh", "method": "yearly", "first_year": BASE_YEAR,
                "values": _interpolate(points), "source": "energimyndigheten-ls-2025",
                "status": "sourced", "extend": "hold_last",
                "note": (f"Energimyndigheten scenario '{label}': {method}. 2023 is statistics; "
                         "years between the 5-year points are interpolated; the 2060 value is "
                         "held after 2060. Built by tools/build_carrier_scenarios.py."),
            })
    return trajectories, base_el, residual


def main():
    data = json.loads(DATASET.read_text(encoding="utf-8"))
    trajectories, base_el, residual = build()
    keep = [t for t in data["trajectories"]
            if not (t["quantity"] == "climate_factor"
                    and t["source"] == "energimyndigheten-ls-2025")]
    data["trajectories"] = keep + trajectories
    DATASET.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"electricity 2023 {base_el:.4f} kgCO2e/kWh; residual fuel factor {residual:.4f}")


if __name__ == "__main__":
    main()
