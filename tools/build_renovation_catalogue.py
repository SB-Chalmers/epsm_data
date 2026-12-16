"""Write the bundled renovation catalogue from authored candidate definitions.

The catalogue is independent of archetype renovation states: Standard and
Advanced describe buildings that were renovated before they entered the stock,
not measures to apply. Candidates only reuse the shared LoD2 physical library
(components and window records) for what they install. Costs are never written
here; supply them as an overlay.

Run: python tools/build_renovation_catalogue.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from epsm_data.contract import QuantityDriver  # noqa: E402
from epsm_data.templates import ventilation_fan_power  # noqa: E402

ROOT = Path(__file__).resolve().parents[1] / "src" / "epsm_data" / "datasets"
BBSR = ("BBSR, Nutzungsdauern von Bauteilen für Lebenszyklusanalysen nach BNB "
        "(Stand 24.02.2017)")
DEA = "Danish Energy Agency, Technology Data – Heating installations 0007 (CC BY 4.0)"
ASSUMED = ("EPSM assumption: no public table found for this part; replace with a sourced "
           "value when one is available. epsm_data.lifecycle.load_service_lives() marks it "
           "'assumed'.")
# Service life per measure type: (years, note). The same sources as
# datasets/lifecycle/service_lives.json; see docs/lifecycle-inputs.md.
SERVICE_LIFE = {
    "insulate_wall": (40, f"Sourced: {BBSR}, 335.641, external thermal insulation composite "
                          "system (insulation with render): 40 a."),
    "insulate_roof": (50, f"Sourced: {BBSR}, 364.211, insulation between, on or under the "
                          "roof structure: ≥ 50 a, entered as the table's 50-year reference "
                          "period."),
    "insulate_basement": (50, "Same as roof insulation (BBSR 364.211, ≥ 50 a): insulation on "
                              "the underside of the basement ceiling is protected in the same "
                              "way. " + ASSUMED),
    "replace_window": (40, f"Sourced: {BBSR}, 334.212, window with plastic or treated "
                           "softwood frame and sash: 40 a."),
    "upgrade_window": (30, f"Sourced: {BBSR}, 334.316, insulating glazing: 30 a."),
    "upgrade_ventilation": (25, "BBSR covers construction elements only and the DEA heating "
                                "data has no ventilation units. " + ASSUMED),
    "seal_envelope": (40, "Assumed equal to the window it is installed with. " + ASSUMED),
    "install_pv": (30, ASSUMED),
    "reduce_dhw": (15, ASSUMED),
    "install_heat_pump": (20, f"Sourced: {DEA}, 207 air-to-water heat pump, single-family "
                              "and apartment: 20 a (range 14–25)."),
}
INSULANTS = ("wool", "eps", "insulation", "cellulose", "fibre")
TYPICAL_WINDOW_M2 = 1.08  # 9x12 module, the unit priced by Swedish renovation price books

BIO_BASIS = ("EPSM representative open-attic / batt grade; verify lambda and density against the "
             "installed product's declaration. Carbon from the Boverket generic record, "
             "excluding biogenic storage.")
MATERIALS = {
    "renovation:material:cellulose_loose_fill": {
        "name": "Cellulose loose fill, open attic, lambda 0.040 W/(m K), 30 kg/m³",
        "conductivity": 0.040, "density": 30.0, "specific_heat": 1900.0,
        "boverket_id": "6000000137", "basis": BIO_BASIS},
    "renovation:material:wood_fibre_loose_fill": {
        "name": "Wood-fibre loose fill, open attic, lambda 0.039 W/(m K), 35 kg/m³",
        "conductivity": 0.039, "density": 35.0, "specific_heat": 2100.0,
        "boverket_id": "6000000135", "basis": BIO_BASIS},
    "renovation:material:wood_fibre_batts": {
        "name": "Wood-fibre batts, lambda 0.038 W/(m K), 50 kg/m³",
        "conductivity": 0.038, "density": 50.0, "specific_heat": 2100.0,
        "boverket_id": "6000000136", "basis": BIO_BASIS},
}
for record in MATERIALS.values():
    record.update(roughness="MediumRough", thermal_absorptance=0.9, solar_absorptance=0.7,
                  visible_absorptance=0.7)
GYPSUM, STONE_WOOL_BATTS, STONE_WOOL_BOARD = (
    "material:1fd89c413e7a4ed7", "material:8c0e602f796d38cb", "material:a224c4024cbc6c40")
# Lime-cement render, 1800 kg/m³, with Boverket's plastering mortar type B (6000000091).
RENDER = "material:cb6437506c8a07cd"
# The LoD2 facade board layers the rendered facade components are built on.
FACADE_BOARD_100, FACADE_BOARD_200 = "layer:f4cb41e41dc390fa", "layer:dd881e6b82916b85"


def layer(name, material_id, thickness):
    return {"name": name, "thickness": thickness,
            "materials": [{"material_id": material_id, "thickness": thickness}]}


LAYERS = {
    "renovation:layer:cellulose_300": layer("Cellulose loose fill, 300 mm",
                                            "renovation:material:cellulose_loose_fill", 0.3),
    "renovation:layer:wood_fibre_loose_300": layer("Wood-fibre loose fill, 300 mm",
                                                   "renovation:material:wood_fibre_loose_fill", 0.3),
    "renovation:layer:wood_fibre_batts_70": layer("Wood-fibre batts, 70 mm",
                                                  "renovation:material:wood_fibre_batts", 0.07),
    "renovation:layer:stone_wool_batts_70": layer("Stone wool batts, 70 mm", STONE_WOOL_BATTS, 0.07),
    "renovation:layer:gypsum_13": layer("Gypsum plasterboard, 13 mm", GYPSUM, 0.013),
    "renovation:layer:stone_wool_board_100": layer("Stone wool board, 100 mm", STONE_WOOL_BOARD, 0.1),
    # A thick render coat on mechanically fixed mineral wool, the usual Swedish rendered
    # facade system. 20 mm is an EPSM assumption; the steel mesh and the fixings are not
    # inventoried.
    "renovation:layer:facade_render_20": layer("Lime-cement render, 20 mm", RENDER, 0.02),
}
COMPONENTS = {
    "renovation:component:attic_cellulose_300": {
        "name": "Attic cellulose loose fill, 300 mm", "application": "TOP_FLOOR",
        "shearing_layer": "Structure", "layers": ["renovation:layer:cellulose_300"]},
    "renovation:component:attic_wood_fibre_300": {
        "name": "Attic wood-fibre loose fill, 300 mm", "application": "TOP_FLOOR",
        "shearing_layer": "Structure", "layers": ["renovation:layer:wood_fibre_loose_300"]},
    "renovation:component:interior_wood_fibre_70_gypsum": {
        "name": "Interior wood-fibre lining, 70 mm, gypsum finish", "application": "EXT_WALL",
        "shearing_layer": "Space",
        "layers": ["renovation:layer:wood_fibre_batts_70", "renovation:layer:gypsum_13"]},
    "renovation:component:interior_stone_wool_70_gypsum": {
        "name": "Interior stone-wool lining, 70 mm, gypsum finish", "application": "EXT_WALL",
        "shearing_layer": "Space",
        "layers": ["renovation:layer:stone_wool_batts_70", "renovation:layer:gypsum_13"]},
    "renovation:component:facade_stone_wool_100_rendered": {
        "name": "Rendered facade insulation, stone wool board 100 mm", "application": "EXT_WALL",
        "shearing_layer": "Skin",
        "layers": ["renovation:layer:facade_render_20", FACADE_BOARD_100]},
    "renovation:component:facade_stone_wool_200_rendered": {
        "name": "Rendered facade insulation, stone wool board 200 mm", "application": "EXT_WALL",
        "shearing_layer": "Skin",
        "layers": ["renovation:layer:facade_render_20", FACADE_BOARD_200]},
    "renovation:component:basement_ceiling_stone_wool_100": {
        "name": "Stone wool board under the basement ceiling, 100 mm", "application": "GROUND_FLOOR",
        "shearing_layer": "Space", "layers": ["renovation:layer:stone_wool_board_100"]},
}

# Public example prices. Licensed price books stay in a private overlay (docs/renovation-catalogue.md).
BEBO_SOURCE = ("BeBo (2024-01-31), Vägledning: Lönsamhet och kostnader, table of example costs; "
               "republished by Boverket, Energiguiden, Räkna på åtgärders lönsamhet")
BEBO_URL = ("https://www.boverket.se/sv/energiguiden/energieffektivisera-flerbostadshus/"
            "energirenovera/byggide/valja-atgarder/rakna-pa-lonsamhet/")
BEBO_NOTE = ("An example cost for multi-family buildings, not a price list: the source says real "
             "prices depend on the building and the contractor. VAT treatment is not stated.")
CIT_SOURCE = ("CIT Energy Management (2013), Utredning av kostnadsoptimal energieffektivisering i "
              "befintliga flerbostadshus, table 2.4 (figures from the project's heat pump industry "
              "working group)")
CIT_URL = ("https://citrenergy.se/app/uploads/2023/03/"
           "effsys_kostnadsoptimal_energieff_befintliga_flerbostadshus.pdf")


def public_cost(rate, driver, description, *notes, source=BEBO_SOURCE, url=BEBO_URL, year=2023,
                missing=()):
    """One all-in example rate (material, labour and contractor's costs together)."""
    return {"currency": "SEK", "price_year": year, "items": [
        {"category": "subcontractor", "rate": rate, "driver": driver,
         "description": description, "source": source}],
        "coverage": "partial" if missing else "complete", "missing_scope": list(missing),
        "source_references": [source, url], "notes": list(notes)}


FACADE_COST = public_cost(
    3900.0, "element_area_m2", "Facade renovation with 170 mm added insulation, render finish",
    BEBO_NOTE,
    "The whole facade job. The same source gives 3,200 SEK/m2 for the facade renovation without "
    "insulation, so insulation adds 700 SEK/m2 where the facade is due for renovation anyway.",
    "The source example is 170 mm on rendered lightweight concrete; the rate is used unchanged "
    "for the 100 mm and 200 mm candidates.")
ATTIC_COST = public_cost(
    450.0, "element_area_m2", "Loose-fill insulation blown onto the attic floor, 300 mm",
    BEBO_NOTE,
    "The source example is 300 mm of loose wool; the rate is used unchanged for other "
    "thicknesses and loose-fill materials.")
WINDOW_COST = public_cost(
    7000.0, "window_area_m2", "Window replacement, wooden windows", BEBO_NOTE,
    "The source does not separate prices by U-value. Aluminium-clad wooden windows are 8,000 "
    "SEK/m2 and renovating the existing windows without energy measures 3,700 SEK/m2.")
GLASS_COST = public_cost(
    6200.0, "window_area_m2", "Window renovation with a pane replaced by energy glass", BEBO_NOTE,
    "Includes renovating the existing window, which the source prices at 3,700 SEK/m2 without "
    "the energy glass.")
FTX_COST = public_cost(
    350000.0, "ahu_count", "Replacement of an old FTX air handling unit, including fans",
    BEBO_NOTE, missing=("supply and exhaust ductwork", "room terminals",
                        "builder's work where the building has no balanced system"))
HEAT_PUMP_COST = public_cost(
    7000.0, "heating_capacity_kw",
    "Air-to-water heat pump with accumulator tank, installed, per kW peak output",
    "Excluding VAT, at the 2013 price level; not escalated. Per kW of peak output including "
    "the electric top-up.", source=CIT_SOURCE, url=CIT_URL, year=2013)
LAYERED_COST = {
    "insulate_wall.stone_wool_100": FACADE_COST,
    "insulate_wall.stone_wool_200": FACADE_COST,
    "insulate_roof.attic_loose_glass_wool_200": ATTIC_COST,
    "insulate_roof.attic_loose_stone_wool_300": ATTIC_COST,
    "insulate_roof.attic_loose_glass_wool_500": ATTIC_COST,
    "insulate_roof.attic_cellulose_300": ATTIC_COST,
    "insulate_roof.attic_wood_fibre_300": ATTIC_COST,
}

# (candidate_id, measure_type, role, component IDs outside-to-inside, roof topologies, options)
LAYERED = [
    ("insulate_wall.stone_wool_100", "insulate_wall", "EXT_WALL",
     ["renovation:component:facade_stone_wool_100_rendered"], [], {}),
    ("insulate_wall.stone_wool_200", "insulate_wall", "EXT_WALL",
     ["renovation:component:facade_stone_wool_200_rendered"], [], {}),
    ("insulate_wall.stone_wool_50_brick_facing", "insulate_wall", "EXT_WALL",
     ["component:983324a412153218"], [], {}),
    ("insulate_roof.attic_loose_glass_wool_200", "insulate_roof", "TOP_FLOOR",
     ["component:67a9e0724a681f18"], ["cold_attic"], {"target_boundaries": ["Outdoors", "Internal"]}),
    ("insulate_roof.attic_loose_stone_wool_300", "insulate_roof", "TOP_FLOOR",
     ["component:b83bab46ec6ff688"], ["cold_attic"], {"target_boundaries": ["Outdoors", "Internal"]}),
    ("insulate_roof.attic_loose_glass_wool_500", "insulate_roof", "TOP_FLOOR",
     ["component:c2126357402a00ec"], ["cold_attic"], {"target_boundaries": ["Outdoors", "Internal"]}),
    ("insulate_roof.roof_stone_wool_board_150", "insulate_roof", "ROOF",
     ["component:33e9e17f807b82bd"], ["compact"], {}),
    ("insulate_roof.roof_stone_wool_board_250", "insulate_roof", "ROOF",
     ["component:e2a8e8a67b26fcbe"], ["compact"], {}),
    ("insulate_basement.wall_stone_wool_40_gypsum", "insulate_basement", "BASEMENT_WALL",
     ["component:a3bd46f13bee5daa"], [], {}),
    ("insulate_basement.floor_eps_45_screed_50", "insulate_basement", "GROUND_FLOOR",
     ["component:3a0a0011bb08284a", "component:51a4bcd2ee5b9126"], [], {}),
    ("insulate_roof.attic_cellulose_300", "insulate_roof", "TOP_FLOOR",
     ["renovation:component:attic_cellulose_300"], ["cold_attic"], {"target_boundaries": ["Outdoors", "Internal"]}),
    ("insulate_roof.attic_wood_fibre_300", "insulate_roof", "TOP_FLOOR",
     ["renovation:component:attic_wood_fibre_300"], ["cold_attic"], {"target_boundaries": ["Outdoors", "Internal"]}),
    ("insulate_wall.interior_wood_fibre_70", "insulate_wall", "EXT_WALL",
     ["renovation:component:interior_wood_fibre_70_gypsum"], [], {"side": "interior"}),
    ("insulate_wall.interior_stone_wool_70", "insulate_wall", "EXT_WALL",
     ["renovation:component:interior_stone_wool_70_gypsum"], [], {"side": "interior"}),
    ("insulate_basement.ceiling_stone_wool_100", "insulate_basement", "GROUND_FLOOR",
     ["renovation:component:basement_ceiling_stone_wool_100"], [],
     {"side": "exterior", "target_boundaries": ["Internal"],
      "description": "Insulation fixed under the floor above an unheated basement."}),
]
WINDOWS = [
    ("replace_window.u_1_22", "window:21eac0c64cab887c"),
    ("replace_window.u_0_90", "window:2a97a2809618c594"),
    ("replace_window.u_0_76", "window:a89c0fe5b1650304"),
]

UPGRADE_WINDOW = {
    "candidate_id": "upgrade_window.insulating_glass_inner_sash",
    "measure_type": "upgrade_window",
    "name": "Low-e insulating glass unit fitted in the inner sash of a coupled window",
    "description": ("Existing coupled frames and sashes are retained and refurbished; the "
                    "inner single pane is replaced by a low-e double insulating glass unit."),
    "role": "WINDOW",
    "window_id": "renovation:window:coupled_ig_u130",
    "performance": {"window_u_w_m2k": 1.3, "shgc": 0.5},
    "typical_window_area_m2": TYPICAL_WINDOW_M2,
    "products": [{
        "product_id": "insulating_glass_unit.double_low_e",
        "description": "Double insulating glass unit (4-16-4), low-e",
        "driver": "window_area_m2", "unit": "m2", "quantity_per_driver": 0.75,
        "mass_kg_per_unit": 20.0, "boverket_id": "6000000175",
        "basis": ("Glazed share 0.75 of window area is an EPSM assumption; mass is the "
                  "Boverket resource's 20 kg/m2 area conversion."),
    }],
    "cost": GLASS_COST,
    "source_references": ["EPSM assumption: retrofit U 1.3 W/(m2 K) for coupled windows "
                          "with an added low-e unit; verify against product data."],
}
UPGRADE_WINDOW_RECORD = {
    "name": "Coupled window with added low-e insulating glass unit, U=1.3 W/(m² K)",
    "archetype": "renovation", "u_value": 1.3, "shgc": 0.5, "vt": 0.6, "boverket_id": None,
}
SEALING = {
    "candidate_id": "seal_envelope.renovated_joints",
    "measure_type": "seal_envelope",
    "name": "Tightened joints at renovated windows and walls",
    "description": ("Window replacement and wall insulation are assumed to meet new-construction "
                    "airtightness where they renovate; sealant and tape are part of the host "
                    "work item, so no product or cost is added."),
    "infiltration_reduction": 0.2,
    "source_references": ["EPSM nominal default: 20 % lower envelope infiltration when the whole "
                          "envelope is renovated, scaled by the renovated share. Replace with "
                          "measured retrofit airtightness when available."],
}
TERMINAL_PRODUCTS = [
    {"product_id": "terminal.supply", "description": "Supply air terminal",
     "driver": "supply_terminal_count", "unit": "item", "mass_kg_per_unit": 0.5,
     "boverket_id": "6000000221", "basis": "Proxy: assessed as galvanised steel."},
    {"product_id": "terminal.exhaust", "description": "Exhaust air valve",
     "driver": "exhaust_terminal_count", "unit": "item", "mass_kg_per_unit": 0.5,
     "boverket_id": "6000000221", "basis": "Proxy: assessed as galvanised steel."},
]
DUCT = {"product_id": "duct.galvanised_steel_d160", "description": "Spiral duct, galvanised steel, Ø160",
        "driver": "duct_length_m", "unit": "m", "mass_kg_per_unit": 2.6, "boverket_id": "6000000221",
        "basis": "0.6 mm wall, 2.37 kg/m plus 10 % fittings and hangers."}
LAYOUT_BASIS = ("BBR 6:251 minimum outdoor airflow 0.35 l/(s m2). Terminal densities, branch and "
                "main duct lengths, riser spacing and unit size are EPSM design assumptions for "
                "multi-family retrofits; calibrate against project data.")
BALANCED_LAYOUT = {
    "mechanical_vent_l_s_m2": 0.35, "supply_area_per_terminal_m2": 15.0,
    "exhaust_area_per_terminal_m2": 25.0, "branch_length_m": 4.0,
    "main_duct_m_per_m2": 0.08, "riser_area_m2": 120.0, "ahu_max_airflow_l_s": 300.0,
    "new_duct_systems": {"S": 2, "F": 1, "FT": 0, "FTX": 0},
    "new_terminals": {"S": ["supply", "exhaust"], "F": ["supply"], "FT": [], "FTX": []},
    "basis": LAYOUT_BASIS,
}


# New fans meet the current general advice; 2021 selects the BBR 29 values.
NEW_FANS = {system: ventilation_fan_power(system, year=2021) for system in ("F", "FTX")}


def ftx(effectiveness, template):
    percent = round(effectiveness * 100)
    return {
        "candidate_id": f"upgrade_ventilation.ftx_{percent:03d}",
        "measure_type": "upgrade_ventilation",
        "name": f"Balanced ventilation with heat recovery (FTX), effectiveness {effectiveness:.2f}",
        "description": ("Central air handling units with heat recovery, new supply and exhaust "
                        "ductwork as required by the existing system, and room terminals."),
        "template_id": template,
        "airflow": {"natural_exchange_ach": 0.0},
        "from_ventilation": ["S", "F", "FT", "FTX"],
        "specific_fan_power_w_per_l_s": NEW_FANS["FTX"].w_per_l_s,
        "performance": {"sensible_recovery_effectiveness": effectiveness,
                        "mechanical_vent_l_s_m2": 0.35},
        "layout": BALANCED_LAYOUT,
        "products": [DUCT,
                     {"product_id": "ahu.ftx_300", "description": "Air handling unit with heat recovery, 300 l/s",
                      "driver": "ahu_count", "unit": "item", "mass_kg_per_unit": 280.0,
                      "boverket_id": "6000000221",
                      "basis": ("Proxy: unit mass assessed as galvanised steel; no Boverket generic record "
                                "exists for air handling units. Replace with an EPD.")},
                     *TERMINAL_PRODUCTS],
        "cost": FTX_COST,
        "source_references": [f"epsm_data:ventilation_templates.json ({template.rsplit('.', 1)[1]})",
                              "Fan power: " + NEW_FANS["FTX"].source],
    }


EXHAUST = {
    "candidate_id": "upgrade_ventilation.f",
    "measure_type": "upgrade_ventilation",
    "name": "Mechanical exhaust ventilation (F) replacing self-draught",
    "description": ("Roof-mounted exhaust fans on new exhaust ductwork; outdoor air enters through "
                    "trickle vents. The low-cost alternative to FTX for self-draught buildings."),
    "template_id": "epsm.ventilation.F",
    "airflow": {"natural_exchange_ach": 0.0},
    "from_ventilation": ["S"],
    "specific_fan_power_w_per_l_s": NEW_FANS["F"].w_per_l_s,
    "performance": {"mechanical_vent_l_s_m2": 0.35},
    "layout": BALANCED_LAYOUT | {
        "new_duct_systems": {"S": 1, "F": 0, "FT": 0, "FTX": 0},
        "new_terminals": {"S": ["exhaust"], "F": [], "FT": [], "FTX": []}},
    "products": [DUCT,
                 {"product_id": "fan.exhaust_300", "description": "Roof exhaust fan, 300 l/s",
                  "driver": "ahu_count", "unit": "item", "mass_kg_per_unit": 45.0,
                  "boverket_id": "6000000221",
                  "basis": "Proxy: fan mass assessed as galvanised steel. Replace with an EPD."},
                 TERMINAL_PRODUCTS[1]],
    "source_references": ["epsm_data:ventilation_templates.json (F)",
                          "Fan power: " + NEW_FANS["F"].source],
}
CO2DATA_URL = "https://co2data.fi/rakentaminen/"
HEAT_PUMP_KG_PER_KW = 15.0
STEEL_PRODUCT_A4 = 0.207  # kg CO2e per kg, Boverket 6000000221 (galvanised steel products), A4
STEEL_A4_NOTE = ("A4 is Boverket's transport value for galvanised steel products (6000000221, "
                 "0.207 kg CO2e/kg) applied to the product's mass, as a proxy. A5.1 is zero: the "
                 "product is installed whole, as Boverket assumes for windows. The rest of A5 "
                 "is unknown.")
# kg CO2e per kg: 40 km x 2.5 MJ/tonne-km x 0.0899 kg CO2e/MJ, Boverket's last-mile lorry
# transport, as in lifecycle/end_of_life.json.
END_OF_LIFE_TRANSPORT = 0.00899
# Public stand-in for the mixer EPDs' A1-A3, kg CO2e per m2 Atemp: CO2data's conservative
# values for a kitchen, a bathroom and a shower faucet (kg CO2e/kg) at the catalogue's
# masses per m2 (1.21, 1.21 and 1.78 kg per 100 m2).
FITTINGS_FALLBACK_A1A3 = round(0.0121 * 6.6 + 0.0121 * 6.4 + 0.0178 * 5.8, 2)
PV_SOURCE = "IEA PVPS National Survey Report Sweden 2024, turnkey price excl. VAT, 10-100 kW"
PV = {
    "candidate_id": "install_pv.roof_south_15",
    "measure_type": "install_pv",
    "name": "Roof PV, due south, 15° tilt",
    "description": ("Mono-Si array on 80 % of a flat roof's footprint or 30 % of a pitched roof's "
                    "surface, at 130 W per m2 of roof used, with 12 % system losses."),
    "pv": {"tilt_deg": 15.0, "azimuth_deg": 180.0, "module_w_m2": 130.0,
           "system_losses_pct": 12.0, "flat_roof_share": 0.8, "pitched_roof_share": 0.3,
           "basis": ("EPSM defaults. 130 W/m2 of roof used is conservative against modern mono-Si "
                     "modules (about 209 W/m2 of module, IEA PVPS T12 2023) and covers spacing "
                     "and setbacks.")},
    "products": [
        {"product_id": "pv.module_mono_si", "description": "Mono-Si PV modules",
         "driver": "pv_capacity_kwp", "unit": "m2", "quantity_per_driver": round(1000 / 209, 3),
         "mass_kg_per_unit": 23.0, "boverket_id": "6000000203",
         "basis": ("Module area at 209 W/m2 (20.9 % efficiency, IEA PVPS T12 2023); Boverket "
                   "6000000203 is stated per m2 of module.")},
        {"product_id": "pv.balance_of_system", "description": "Inverter, mounting and cabling, per kWp",
         "driver": "pv_capacity_kwp", "unit": "item",
         "carbon_reference": {
             "identifier": "epsm-derived:pv.balance_of_system",
             "name": "PV balance of system (inverter, mounting, cabling), per kWp",
             "url": ("https://iea-pvps.org/wp-content/uploads/2024/05/"
                     "Slides_IEA-PVPS-T12_Fact-Sheet-update-2023_v2.0.pdf"),
             "method": "Life-cycle GWP from IEA PVPS Task 12 harmonised LCA, reported as A1-A3",
             "unit": "item", "modules": {"A1A3": 460.0, "A4": 0.0, "A5": None, "A5.1": 0.0,
                                         "C1": 0.0, "C2": 0.0, "C3": 0.0, "C4": 0.0},
             "notes": ["Derived: 3 kWp rooftop, Europe; system 35.8 minus module 20.2 g CO2e/kWh "
                       "at 976 kWh/kWp over 30 years. A life-cycle value including one inverter "
                       "replacement, used as A1-A3. One item is one kWp.",
                       "Transport and end of life are inside that life-cycle value, so A4 "
                       "and C1 to C4 are zero here rather than counted twice. A5.1 is zero: "
                       "the parts are installed whole."]},
         "basis": "No Boverket generic record exists for inverters or mounting."},
    ],
    "cost": {"currency": "SEK", "price_year": 2024, "items": [
        {"category": "material", "rate": 7320.0, "driver": "pv_capacity_kwp",
         "description": "Modules, inverter, mounting and electronics", "source": PV_SOURCE},
        {"category": "labour", "rate": 3981.0, "driver": "pv_capacity_kwp",
         "description": "Installation", "source": PV_SOURCE},
        {"category": "overhead", "rate": 799.0, "driver": "pv_capacity_kwp",
         "description": "Other costs", "source": PV_SOURCE}],
        "source_references": [PV_SOURCE,
                              "IEA PVPS NSR Sweden 2023 Table 11: villa cost split 60.5/32.9/6.6 %"],
        "notes": ["12,100 SEK/kWp gross before subsidy; split by the only published (villa) cost "
                  "structure. 100-250 kW systems averaged 9,400 SEK/kWp."]},
    "source_references": [PV_SOURCE],
}
DHW_COST_SOURCE = "SBUF 11488 (NCC Teknik, 2009): 6,300 SEK per apartment for shower, basin and kitchen fittings"
DHW = {
    "candidate_id": "reduce_dhw.low_flow_fittings",
    "measure_type": "reduce_dhw",
    "name": "Low-flow mixers and shower heads",
    "description": "Shower, washbasin and kitchen mixers replaced with energy-class A low-flow fittings.",
    "dhw_reduction": 0.25,
    "products": [
        {"product_id": "dhw.low_flow_fitting_set", "description": "Low-flow fitting set, per m2 Atemp",
         "driver": "floor_area_m2", "unit": "m2", "mass_kg_per_unit": 0.042,
         "carbon_reference": {
             "identifier": "epsm-derived:dhw.low_flow_fitting_set",
             "name": "Low-flow mixer set, per m2 Atemp",
             "url": "https://www.environdec.com/library/epd7034",
             "method": "EN 15804+A2 GWP-GHG A1-A3 of two product EPDs, combined by EPSM",
             "unit": "m2", "modules": {"A1A3": None, "A4": round(0.042 * STEEL_PRODUCT_A4, 4),
                                       "A5": None, "A5.1": 0.0,
                                       "C1": 0.0, "C2": round(0.042 * END_OF_LIFE_TRANSPORT, 4),
                                       "C3": 0.029, "C4": 0.0},
             "resolve": "on_use",
             "fallback": {
                 "name": "Low-flow mixer set, per m2 Atemp (public fallback value)",
                 "method": "GWP fossil A1-A3, conservative, of three generic faucets in "
                           "CO2data, combined by EPSM",
                 "url": "https://co2data.fi/rakentaminen/",
                 "modules": {"A1A3": FITTINGS_FALLBACK_A1A3},
                 "note": "Fallback value: A1-A3 is 0.26 kg CO2e/m2 from the Finnish emissions "
                         "database CO2data (Syke, CC BY 4.0), version 1.01.011: the "
                         "conservative values 6.6, 6.4 and 5.8 kg CO2e/kg for kitchen, bathroom "
                         "and shower faucets (resources 7000000445, 7000000449, 7000000450), "
                         "weighted by the three mixer masses. Boverket's database has no "
                         "faucet or brass record. The two product EPDs replace this value "
                         "once they are fetched on this machine."},
             "parts": [
                 {"identifier": "S-P-07034", "name": "Gustavsberg Atlantic basin mixer",
                  "url": "https://www.environdec.com/library/epd7034",
                  "read": "GWP-GHG, A1-A3, kg CO2 eq. per kg of product",
                  "kg_per_unit": 0.0242},
                 {"identifier": "EPD-IES-0014428", "name": "FM Mattsson MMIX II shower mixer",
                  "url": "https://www.environdec.com/library/epd14428",
                  "read": "GWP-GHG, A1-A3, kg CO2 eq. per kg of product",
                  "kg_per_unit": 0.0178}],
             "notes": ["Three mixers per 100 m2 apartment: two basin or kitchen mixers of "
                       "1.21 kg (EPD S-P-07034) and one shower mixer of 1.78 kg "
                       "(EPD-IES-0014428).",
                       "The EPDs' A1-A3 is not shipped: EPD International's terms do not "
                       "allow EPD data to be redistributed. Fetch it from the public EPD data "
                       "on your machine with `epsm-catalogue --epd-fetch`, or enter it with "
                       "`epsm-catalogue --epd-set`.",
                       "End of life from the Finnish emissions database CO2data (Syke, CC BY "
                       "4.0), version 1.01.011: C3 0.29, 0.48 and 1.1 kg CO2e/kg for kitchen, "
                       "bathroom and shower faucets (resources 7000000445, 7000000449, "
                       "7000000450), weighted by the three mixer masses: 0.69 kg CO2e/kg x "
                       "0.042 kg/m2. C1 is zero (removed by hand) and C2 is Boverket's "
                       "last-mile lorry transport (40 km).",
                       STEEL_A4_NOTE]},
         "basis": "Removed fittings are not inventoried."}],
    "cost": {"currency": "SEK", "price_year": 2026, "items": [
        {"category": "subcontractor", "rate": 90.0, "driver": "floor_area_m2",
         "description": "Fittings supplied and installed by a plumber", "source": DHW_COST_SOURCE}],
        "source_references": [DHW_COST_SOURCE],
        "notes": ["63 SEK/m2 Atemp at 2009 prices (100 m2 apartments) escalated by an assumed "
                  "45 % to 2026; not index-based. VAT treatment of the source is not stated."]},
    "source_references": [
        "RISE/E2B2 field study, five rental blocks in Borås: 28 % less hot water, no decay; "
        "0.25 used as a rounded-down default",
        "SBUF 11488: 20-40 % hot-water saving"],
}
VENTILATION = [ftx(0.8, "epsm.ventilation.FTX_080"), ftx(0.75, "epsm.ventilation.FTX_075"), EXHAUST]
AIR_WATER_SOURCE = ("TemaNord 2019:502 (Nordsyn, air-to-water): Nordic field SPFH3/H4 1.2-4.3; "
                    "lab-derived SPFH3 2.0-3.2 in an average climate")
HEAT_PUMP = {
    "candidate_id": "install_heat_pump.air_water",
    "measure_type": "install_heat_pump",
    "name": "Air-to-water heat pump",
    "description": ("Outdoor air-to-water heat pump connected to the existing hydronic "
                    "distribution, replacing the current space-heat generator."),
    "heat_pump_type": "air_water",
    "from_heating": ["district_heat", "electric_direct", "fuel", "heat_pump"],
    "heating_basis": ("Seasonal COP 2.4 from epsm_data's heating delivery profile "
                      "(air_water): a Nordic field value, used for new units too because field "
                      "performance sits below rated SCOP. Core sizes the unit from the design "
                      "heat load and keeps the existing distribution. Space heating only; hot "
                      "water keeps its current supply."),
    "performance": {"seasonal_cop": 2.4},
    "products": [
        {"product_id": "heat_pump.air_water_unit",
         "description": "Air-to-water heat pump, outdoor and indoor units, per kW rated capacity",
         "driver": "heating_capacity_kw", "unit": "kW",
         "carbon_reference": {
             "identifier": "epsm-derived:heat_pump.air_water_unit",
             "name": "Air-to-water heat pump, per kW rated capacity",
             "url": CO2DATA_URL,
             "method": ("GWP fossil per kg from the Finnish emissions database CO2data "
                        "(Syke, CC BY 4.0), scaled by an assumed unit mass per kW"),
             "unit": "kW",
             "modules": {"A1A3": round(HEAT_PUMP_KG_PER_KW * 17.0, 2),
                         "A4": round(HEAT_PUMP_KG_PER_KW * STEEL_PRODUCT_A4, 2),
                         "A5": None, "A5.1": 0.0, "C1": 0.0, "C2": round(HEAT_PUMP_KG_PER_KW * END_OF_LIFE_TRANSPORT, 4),
                         "C3": round(HEAT_PUMP_KG_PER_KW * 0.49, 2), "C4": 0.0},
             "proxy_for": "Air-to-water heat pump",
             "notes": ["CO2data resource 7000000442 (Heat pump, air-to-air, split), version "
                       "1.01.011: A1-A3 conservative 17 (typical 14) and C3 0.49 kg CO2e/kg. The "
                       "value includes the R410A charge (2 % of the mass), not leakage.",
                       f"EPSM assumption: {HEAT_PUMP_KG_PER_KW:g} kg of outdoor and indoor unit "
                       "per kW rated capacity. Check against the product chosen.",
                       "C1 is zero (removed by hand) and C2 is Boverket's last-mile lorry "
                       "transport (40 km), as in epsm_data's end-of-life dataset.",
                       STEEL_A4_NOTE]},
         "basis": ("Proxy: no Boverket generic record exists for heat pumps. The mass is not "
                   "inventoried; carbon follows the rated capacity.")}],
    "cost": HEAT_PUMP_COST,
    "source_references": [AIR_WATER_SOURCE, "epsm_data:heating_delivery_v1.json (air_water)"],
}


PAYLOAD_KIND = {"insulate_wall": "layer_addition", "insulate_roof": "layer_addition",
                "insulate_basement": "layer_addition", "replace_window": "window_swap",
                "upgrade_window": "window_swap", "upgrade_ventilation": "system_swap",
                "install_pv": "pv_array", "reduce_dhw": "dhw_reduction",
                "seal_envelope": "airtightness", "install_heat_pump": "heating_swap"}
PAYLOAD_FIELDS = {
    "layer_addition": ("role", "component_ids", "side", "target_boundaries", "roof_topologies"),
    "window_swap": ("window_id", "typical_window_area_m2"),
    "system_swap": ("template_id", "layout", "airflow", "from_ventilation",
                    "specific_fan_power_w_per_l_s"),
    "heating_swap": ("heat_pump_type", "from_heating", "basis"),
    "dhw_reduction": ("fraction",),
    "airtightness": ("nominal_reduction",),
}
RENAMED = {"dhw_reduction": "fraction", "infiltration_reduction": "nominal_reduction",
           "heating_basis": "basis"}


def with_payload(record):
    """Move what a candidate installs into its typed payload (schema 2)."""
    record = {RENAMED.get(k, k): v for k, v in record.items()}
    kind = PAYLOAD_KIND[record["measure_type"]]
    payload = dict(record.pop("pv")) if kind == "pv_array" else {}
    for name in PAYLOAD_FIELDS.get(kind, ()):
        if name in record:
            payload[name] = record.pop(name)
    record.pop("role", None)
    return {**record, "payload": {"kind": kind, **payload}}


def main():
    lod2 = json.loads((ROOT / "lod2" / "catalogue.json").read_text(encoding="utf-8"))
    components = lod2["components"] | {
        cid: dict(c, layers=[{"layer_id": lid} for lid in c["layers"]]) for cid, c in COMPONENTS.items()}
    layers, materials = lod2["layers"] | LAYERS, lod2["materials"]
    candidates = []
    for candidate_id, measure, role, component_ids, topologies, options in LAYERED:
        stack = [layers[s["layer_id"]] for c in component_ids for s in components[c]["layers"]]
        if any(components[c]["application"] != role for c in component_ids):
            raise ValueError(f"{candidate_id}: components must apply to {role}")
        candidates.append({
            "candidate_id": candidate_id, "measure_type": measure, "role": role,
            "name": " + ".join(layer["name"] for layer in stack),
            "component_ids": component_ids, "roof_topologies": topologies,
            "performance": {"nominal_added_insulation_m": round(sum(
                layer["thickness"] for layer in stack
                if any(term in layer["name"].casefold() for term in INSULANTS)), 4)},
            "source_references": ["Physical records: " + ", ".join(component_ids)],
            **({"companions": [SEALING["candidate_id"]]} if measure == "insulate_wall" else {}),
            **({"cost": LAYERED_COST[candidate_id]} if candidate_id in LAYERED_COST else {}),
            **options})
    for candidate_id, window_id in WINDOWS:
        candidates.append({
            "candidate_id": candidate_id, "measure_type": "replace_window", "role": "WINDOW",
            "name": "New window: " + materials[window_id]["epsm_material_name"],
            "window_id": window_id, "typical_window_area_m2": TYPICAL_WINDOW_M2,
            "companions": [SEALING["candidate_id"]], "cost": WINDOW_COST,
            "source_references": [f"epsm_data LoD2 window record {window_id}"]})
    candidates.extend((UPGRADE_WINDOW, *VENTILATION, HEAT_PUMP, PV, DHW, SEALING))
    for record in candidates:
        years, basis = SERVICE_LIFE[record["measure_type"]]
        record["service_life_years"] = years
        record["notes"] = [basis]
    candidates = [with_payload(record) for record in candidates]
    result = {
        "schema_version": 2,
        "dataset_id": "epsm.renovation/1",
        "lod2_dataset_id": lod2["dataset_id"],
        "measure_types": ["insulate_wall", "insulate_roof", "insulate_basement",
                          "replace_window", "upgrade_window", "upgrade_ventilation",
                          "install_heat_pump", "install_pv", "reduce_dhw", "seal_envelope"],
        "quantity_drivers": [d.value for d in QuantityDriver],
        "candidates": candidates,
        "windows": {UPGRADE_WINDOW["window_id"]: UPGRADE_WINDOW_RECORD},
        "materials": MATERIALS,
        "layers": LAYERS,
        "components": COMPONENTS,
    }
    target = ROOT / "renovation" / "catalogue.json"
    target.parent.mkdir(exist_ok=True)
    (target.parent / "__init__.py").touch()
    target.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(candidates)} candidates -> {target}")


if __name__ == "__main__":
    main()
