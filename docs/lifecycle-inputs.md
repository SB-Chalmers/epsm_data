# Lifecycle inputs

LCA and LCC need two inputs that do not come from the building model:

- the climate factor and price of each energy carrier, year by year, over the operating period;
- how long each component lasts, so existing parts can be replaced at the right time.

`epsm_data.lifecycle` holds both, each value with its source. A value that is not in the dataset yet has the status `missing`. Asking for it raises `IncompleteValueError`, so a result can show it as incomplete. It is never read as zero.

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
| External wall insulation | 50 | assumed | Renovation candidate value; BBSR gives 50 for cavity insulation, 40 for ETICS |
| Heat pump | 20 | sourced | DEA 207, air-to-water (ground-to-water 22, air-to-air 14, exhaust-air 15) |
| District heating substation | 25 | sourced | DEA 203, direct and indirect |
| Boiler | 20 | sourced | DEA 201/202/204, single-family oil, gas and biomass (apartment buildings 25, electric 25) |
| Ventilation unit, PV array | 25, 30 | assumed | Renovation candidate values |
| Radiators, hot-water heater | — | missing | No public source yet |

BBSR's table, *Nutzungsdauern von Bauteilen für Lebenszyklusanalysen nach BNB* (24 February 2017), covers construction elements only. Heat generation and substations come from the Danish Energy Agency and Energinet's *Technology Data – Heating installations* (version 0007, April 2026, CC BY 4.0), using the central technical lifetime for 2025. Neither source covers radiators, hot-water heaters, ventilation units or PV, so those entries stay `assumed` or `missing`. The DEA values for a single-family house and an apartment building differ for boilers; the default is the single-family value. BBSR lists alternatives for other materials, such as an aluminium window frame (≥ 50) or a steel roof (45). Use an era entry or a replacement file when a building differs from the default.

## Replacing a source

Every entry names a source in the file's `sources` table, so a source can be replaced without touching code:

1. Copy `src/epsm_data/datasets/lifecycle/carrier_scenarios.json` (or `service_lives.json`).
2. Add the new source to `sources`. Then point the entries at it and give their values and status.
3. Load the copy with `load_carrier_scenarios(path)` or `load_service_lives(path)`.

The same route works for licensed values that cannot be shipped publicly: keep the edited file private and load it by path.
