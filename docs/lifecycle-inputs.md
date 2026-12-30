# Lifecycle inputs

LCA and LCC need inputs that do not come from the building model:

- the climate factor and price of each energy carrier, year by year, over the operating period;
- how long each component lasts, so existing parts can be replaced at the right time;
- what a renovation measure needs while it is in place (maintenance, repair, refurbishment) and the price of water;
- the climate factor of a removed part's end of life.

`epsm_data.lifecycle` holds them all, each value with its source. A value that is not in the dataset yet has the status `missing`. Asking for it raises `IncompleteValueError`, so a result can show it as incomplete. It is never read as zero.

The bundled values are a first set from public sources. The sources were chosen in [data#92](https://github.com/SB-Chalmers/epsm_data/issues/92); the `missing` entries are being filled from them.

## Carrier scenarios

```python
from epsm_data.lifecycle import load_carrier_scenarios

scenarios = load_carrier_scenarios()
grid = scenarios.get("electricity", "climate_factor", "constant")
grid.values_for(2026, 50)        # one kgCO2e/kWh value per year, 2026-2075
grid.describe()                  # "Boverket, Boverkets klimatdatabas (02.07.000)"
scenarios.names("district_heating", "climate_factor")
scenarios.incomplete()           # trajectories without values yet
```

Each trajectory is one carrier (`electricity`, `district_heating`, `fuel`), one quantity and one scenario:

| Quantity | Unit | Meaning |
|---|---|---|
| `climate_factor` | kgCO2e/kWh | Delivered energy, for module B6 |
| `price` | SEK/kWh | Real price at `price_year` |

A `constant` trajectory has one value for every year. A `yearly` trajectory has one value per calendar year from `first_year`. It is never extended: asking for years outside it raises `ValueError`.

| Carrier | Scenario | Status | Source |
|---|---|---|---|
| Electricity | `constant` | sourced | Boverket klimatdatabas, Swedish mix: 0.037 |
| District heating | `constant` | sourced | Boverket klimatdatabas, Swedish average: 0.056 |
| District heating | `historical` | sourced | Energiföretagen, national averages 2010–2024 |
| Electricity, district heating | `lokal_miljohansyn`, `globalt_miljoperspektiv`, `regional_forsorjning`, `internationell_tillvaxt` | sourced, 2023–2060, held after 2060 | Energimyndigheten, *Långsiktiga scenarier 2025*, converted as below |
| Electricity | price `constant` | sourced: 2.06 SEK/kWh (2025, households using 15 000 kWh or more) | SCB, *Elpriser och elavtal* |
| District heating | price `constant` | sourced: 1.225 SEK/kWh (2025, incl. VAT) | Nils Holgersson survey 2025 |

### Scenario factors

Energimyndigheten's four 2025 scenarios publish electricity generation and district heating supply mixes, not factors. `tools/build_carrier_scenarios.py` converts them from the extracts in `evidence/lifecycle_sources/`. It writes one yearly trajectory per scenario, starting in 2023 (statistics) and running to 2060. Years between the five-year points are interpolated, and the 2060 value is held after 2060 (`extend: "hold_last"`).

- **Electricity:** domestic net generation, weighted by the IPCC AR5 WGIII Annex III lifecycle medians. These are hydro 24, wind 11–12, nuclear 12, PV 41–48, CHP 230 (as dedicated biomass) and other thermal 490 gCO2e/kWh. Net trade is left out. Applied to 2015–2017 statistics, the method gives 0.037 kgCO2e/kWh, the same as Boverket's Swedish mix for those years.
- **District heating:** supply by fuel, weighted by Boverket klimatdatabas fuel factors: forest chips 21.6, fuel oil 292 and natural gas 267 g/kWh. Electric boilers and heat pumps use the same year's electricity factor, with heat pumps at a seasonal COP of 3. Waste heat counts as zero. Coal and other fuels (mainly waste) have no Boverket record. They share one factor, 0.139 kgCO2e/kWh, chosen so that 2023 matches Energiföretagen's national average of 0.0535. Emissions are divided by deliveries, so network losses are included and nothing is moved to CHP electricity.

| Scenario | Electricity 2030 / 2045 / 2060 | District heating 2030 / 2045 / 2060 |
|---|---|---|
| Lokal miljöhänsyn | 0.032 / 0.022 / 0.022 | 0.043 / 0.030 / 0.019 |
| Globalt miljöperspektiv | 0.031 / 0.020 / 0.020 | 0.043 / 0.028 / 0.018 |
| Regional försörjning | 0.033 / 0.024 / 0.024 | 0.047 / 0.037 / 0.034 |
| Internationell tillväxt | 0.031 / 0.020 / 0.020 | 0.044 / 0.033 / 0.028 |

All values are kgCO2e/kWh. To change a factor or the method, edit the constants at the top of the script and run it again.

To use a trajectory in epsm_lca, pass its values for the assessment period:

```python
from epsm_lca.profiles import FactorTrajectory

values = grid.values_for(2026, 50)
factor = FactorTrajectory.from_values(values, grid.unit, grid.describe())
```

## Service lives

```python
from epsm_data.lifecycle import load_service_lives

lives = load_service_lives()
lives.years("window")                                  # 40.0
lives.years("window", era="SE.02")                     # era entry if there is one
lives.remaining("window", installed=1995, assessment_year=2026)   # 9.0
```

An entry can be limited to construction eras. An era entry takes precedence over the general entry for the same component. No public source we know of gives service life by era, so for now the era only sets the install year of an original part. `remaining` returns 0 for a part that is already past its service life.

| Component | Years | Status | Source |
|---|---|---|---|
| Window | 40 | sourced | BBSR 334.212 (softwood or plastic frame) |
| Roof covering | 50 | sourced | BBSR 363.512/363.513 (clay or concrete tiles, ≥ 50) |
| Facade render | 45 | sourced | BBSR 335.311 (mineral render on solid backing) |
| External door | 35 | sourced | BBSR 334.115 (softwood) |
| Roof insulation | 50 | sourced | BBSR 364.211 (≥ 50) |
| External wall insulation | 40 | sourced | BBSR 335.641, insulation with render (ETICS), as the renovation candidates; cavity insulation is ≥ 50 |
| Heat pump | 20 | sourced | DEA 207, air-to-water (ground-to-water 22, air-to-air 14, exhaust-air 15) |
| District heating substation | 25 | sourced | DEA 203, direct and indirect |
| Boiler | 20 | sourced | DEA 201/202/204, single-family oil, gas and biomass (apartment buildings 25, electric 25) |
| Ventilation unit, PV array | 25, 30 | assumed | Renovation candidate values |
| Radiators, hot-water heater | — | missing | No public source yet |

BBSR's table, *Nutzungsdauern von Bauteilen für Lebenszyklusanalysen nach BNB* (24 February 2017), covers construction elements only. Heat generation and substations come from the Danish Energy Agency and Energinet's *Technology Data – Heating installations* (version 0007, April 2026, CC BY 4.0), using the central technical lifetime for 2025. Neither source covers radiators, hot-water heaters, ventilation units or PV, so those entries stay `assumed` or `missing`. The DEA values for a single-family house and an apartment building differ for boilers; the default is the single-family value. BBSR lists alternatives for other materials, such as an aluminium window frame (≥ 50) or a steel roof (45). Use an era entry or a replacement file when a building differs from the default.

## Use stage: maintenance, repair, refurbishment and water

```python
from epsm_data.lifecycle import load_use_stage

use = load_use_stage()
use.activities("install_heat_pump.air_water")   # two B2 activities: per unit and per kW
use.activities("insulate_wall.stone_wool_200")  # (): declared as none
use.missing                                     # candidates with no source yet
use.water.price_per_m3                          # 46.41 SEK/m3, excluding VAT
```

Each renovation candidate has an entry. An entry lists its EN 15978 use-stage activities (B1 in-use emissions, B2 maintenance, B3 repair, B5 refurbishment) as carbon in kg CO2e and cost in SEK, excluding VAT, per unit of one of the candidate's quantity drivers. An activity recurs each year, or every `interval_years`. A value the source does not give is `None`, so that part of a result stays unknown. epsm_lca's `assess_use_stage` uses these entries as its defaults.

| Candidates | Activities | Status | Source |
|---|---|---|---|
| Air-to-water heat pump | B2 service, 3069 SEK per unit plus 114.9 SEK per kW a year; carbon unknown | sourced | DEA 207, existing building, "Fixed O&M (other)": a straight line through the single-family (7 kW, 350 EUR) and apartment-block (320 kW, 3600 EUR) values, at 11.0671 SEK/EUR |
| Insulation, sealing, low-flow fittings | none | assumed | EPSM: no regular care within the service life; replacement is B4 |
| Windows, window upgrade, ventilation, PV | — | missing | No public source with permissive terms yet |

B7 water is each building state's water use times the water entry. The price, 46.41 SEK/m³ excluding VAT (58.01 including it), is Svenskt Vatten's 2026 mean annual charge for its Typhus B (a block of 15 flats, 116 027 SEK) divided by the type house's 2 000 m³ a year, as Göteborgs Stad reproduces the definition. It is an average that includes fixed charges, so it overstates what a smaller water use saves. No public Swedish carbon factor for one m³ of water supply and treatment has been found yet, so B7 carbon is `missing`.

Heat pump refrigerant leakage (B1) is not declared. The IPCC 2006 Guidelines (vol. 3, ch. 7) give 1–10 % of the charge a year, but the product's charge and refrigerant are not known. `use.not_covered` says so.

## End-of-life factors

Boverket's climate database has production, transport and site-waste factors, but none for the end of life (modules C1 to C4). Without them, a result that removes or replaces a part has no complete climate total. `load_end_of_life_factors()` gives the four modules in kg CO2e per kg for every Boverket resource the catalogues use, and for the insulation and building boards you are likely to choose for a renovation of your own:

```python
from epsm_data.lifecycle import load_end_of_life_factors

factors = load_end_of_life_factors()
window = factors.get("6000000103")                 # by Boverket resource ID
window.modules["C3"].value_kgco2e_per_kg           # 0.018
window.modules["C3"].describe()                    # source, edition, status and record
```

| Module | Value | Status | Source |
|---|---|---|---|
| C1, taking the part out | 0 | assumed | EPSM: removed by hand or with light tools |
| C2, transport to waste handling | 0.00899 kg CO2e/kg | assumed | Boverket's last-mile lorry transport: 40 km at 2.5 MJ per tonne-km on diesel MK1 (0.0899 kg CO2e/MJ, resource 6000000010) |
| C3, waste processing | per material, for example window 0.018, EPS 3.0, steel 0.002 | sourced | CO2data, the matching product |
| C4, disposal | per material, for example stone wool 0.057 | sourced | CO2data, the matching product |

Transport uses the same lorry, fuel and distance that Boverket's own A4 values use for the last trip to the site; it is marked `assumed` only because it is applied to the trip away from the site. Boverket has no waste-processing or disposal values, so the C3 and C4 values come from CO2data, the Finnish national emissions database for construction (Finnish Environment Institute, Syke, versions 1.01.011 and 1.01.012, CC BY 4.0). It sends each product either to waste processing or to disposal, so one of the two is zero. Values are fossil GWP: the biogenic carbon that wood releases at end of life is left out, as in Boverket's GWP-GHG. Resources without a matching product use a proxy, marked `assumed`, with a note that names it: the all-wood window, EPDM rubber, cement-bonded wood wool, two stone wool boards, PIR insulation, two gypsum boards, and wood fibre and hemp insulation, which use the cellulose insulation records. The values describe Finnish waste handling, the nearest public source to Swedish practice that we found.

Products with their own carbon reference (heat pump, low-flow fittings, PV balance of system) carry their end-of-life modules in that reference. A material whose reference is a product declaration without end-of-life modules shares the entry of its material: `factors.get("EPD-IES-0013025:003")` returns the glass wool entry (`also_for` in the file).

## Price trends per cost centre

Materials, labour and overheads do not follow one inflation rate. `load_cost_indices()` gives a yearly price index for each cost centre, from Statistics Sweden's construction cost index for dwellings (BKI, table PR0502A, excluding wage drift and VAT), 1990 to 2026, for multi-family and single-family buildings:

```python
from epsm_data.lifecycle import load_cost_indices

indices = load_cost_indices()
indices.cost_centres                              # material, labour, plant, transport, overhead, ...
indices.get("labour").factor(2015, 2025)          # 1.26: wages rose by 26 %
indices.get("material").factor(2015, 2025)        # 1.66
indices.get("labour").factor(2026, 2030, growth=0.02)   # your own trend after the series ends
```

A cost estimate moves to another price year one item at a time, each with the index of its own category:

```python
estimate_2025 = candidate.cost.at_price_year(2025, indices)
```

`subcontractor` is the series for the contractor's whole cost and is used for all-in rates. The index describes new construction; there is no public index for renovation work, so the same trend is assumed. The last year, 2026, is provisional: it is linked from the monthly index and lacks December. A year after it needs `growth=`, one number or one per category, so that a projection is always a stated choice.

## Replacing a source

Every entry names a source in the file's `sources` table, so a source can be replaced without touching code:

1. Copy `src/epsm_data/datasets/lifecycle/carrier_scenarios.json` (or `service_lives.json`).
2. Add the new source to `sources`. Then point the entries at it and give their values and status.
3. Load the copy with `load_carrier_scenarios(path)` or `load_service_lives(path)`.

The same route works for licensed values that cannot be shipped publicly: keep the edited file private and load it by path.
