# Release notes

## Unreleased

### New

- Materials, layers, walls, floors, roofs and windows in the catalogue have unique,
  descriptive names: "Ext Wall", shared by 45 walls, is now for example "Concrete sandwich
  wall, 80 mm stone wool, 150 mm inner concrete". Construction sets have a name for the
  first time. IDs and values are unchanged, but code that looks a record up by name must
  use the new name or, better, the ID
  ([#231](https://github.com/SB-Chalmers/epsm_data/issues/231)).
- Sand fill and coke-ash fill have a public A1–A3 carbon value, from CO2data (Syke,
  CC BY 4.0). Existing offices, schools and multi-family buildings from before 1961 now
  have a production factor for every product without any download. The coke-ash value is
  a stand-in, incinerator bottom ash. The expired crushed-granite EPD
  (EPD-IES-0005222) is no longer used
  ([#232](https://github.com/SB-Chalmers/epsm_data/issues/232)).
- Make a material from Boverket's climate database: `Material.search_boverket("hemp")`
  finds it and `Material.from_boverket(boverket_id)` fills in its climate impact, density
  and, where Boverket gives one value, conductivity. `material.layer(thickness_mm=120)`
  makes a layer, and `RenovationCandidate.insulation("wall", layers)` a renovation measure
  ([#226](https://github.com/SB-Chalmers/epsm_data/issues/226)).
- Preschools have their own operating profile, `select_operating_profile("preschool")`,
  from Sveby's table 2.1 ([#220](https://github.com/SB-Chalmers/epsm_data/issues/220)).
- `standard="measured"` describes when a school or preschool is used: a day that builds
  up and tapers off, and some electricity at night. These are EPSM assumptions that keep
  Sveby's yearly electricity. Normal use is unchanged
  ([#223](https://github.com/SB-Chalmers/epsm_data/issues/223)).
- `night_setpoint_c` and `closed_setpoint_c` lower the heating of a school at night and
  on closed days. It stays on without them
  ([#221](https://github.com/SB-Chalmers/epsm_data/issues/221)).
- `epsm_data.swedish_calendar` holds the Swedish calendar the Honeybee export had, for all
  packages. `school_days(year)` gives a typical school or preschool year with its breaks.
  `swedish_active_dates(year, n_days, "school")` gives Sveby's 220 days with public
  holidays, the days between Christmas and Epiphany and one summer break closed. The
  Honeybee export uses it for schools, whose days in use therefore change
  ([#222](https://github.com/SB-Chalmers/epsm_data/issues/222)).
- New docs page [How renovation costs are set up](docs/costing-guide.md): an illustrated
  guide to the cost-centre model, the Wikells calibration rules, the current factors,
  the checks and the limits ([#217](https://github.com/SB-Chalmers/epsm_data/issues/217)).
- The cost calibration reports how the model ranks candidates against the price book
  on a reference building (Spearman's rho, swapped pairs, largest rank shift)
  ([#214](https://github.com/SB-Chalmers/epsm_data/issues/214)).
- A cost-model measure can price a material with another factor (`material_factors`).
  The basement ceiling's stone wool board is priced at the batts rate instead of the
  facade-board rate, and its calibration factor is refitted with it
  ([#211](https://github.com/SB-Chalmers/epsm_data/issues/211)).
- The cost calibration can rebuild a candidate's build-up from price-book resource
  lines when no whole post matches it (basement ceiling and floor), and prints a check
  of the model's material price factors per m³ against the price book's lines
  ([#208](https://github.com/SB-Chalmers/epsm_data/issues/208)).
- `tools/check_public_costs.py` compares the cost-centre model with the bundled public
  example costs and writes the table in `docs/renovation-catalogue.md`. Where BeBo also
  prices the job without the energy measure, the model is compared with that increment
  too. The docs now state the cost basis: per-job contractor costs for a stated scope,
  calibrated to Wikells, with the public examples as a range check
  ([#209](https://github.com/SB-Chalmers/epsm_data/issues/209)).
- The cost calibration counts compared items, not candidates: a candidate can be
  compared with more than one price-book post that describes the same work, so the
  basement ceiling and floor work types can be fitted. The calibration file's `fit`
  block now also gives the number of items behind each factor, and a factor whose
  items spread wider than a factor of three (`--max-spread`) stays at 1.0
  ([#203](https://github.com/SB-Chalmers/epsm_data/issues/203)).
- A fetched EPD keeps every EN 15804+A2 indicator its dataset names without doubt
  (ODP, AP, EP, POCP, ADP, WDP, the GWP parts and the primary-energy, secondary-material
  and fresh-water indicators), beside the unchanged climate values.
  `parse_ilcd_epd_indicators`, `load_resolved_indicators`, `save_resolved(indicators=)`
  and the `INDICATORS` table are in `epsm_data.sources.epd`
  ([#187](https://github.com/SB-Chalmers/epsm_data/issues/187)).
- `epsm_data.municipalities.municipality_for_point(lon, lat)` finds the municipality
  that contains a point, offline, from SCB's municipality boundaries (CC0), and flags
  points near a boundary. `build_municipality_boundaries` refreshes the bundled file
  ([#196](https://github.com/SB-Chalmers/epsm_data/issues/196)).
- The catalogue export (`epsm-catalogue --export`) carries the reference datasets in a
  `reference` section with its own `reference_sha256`: operating profiles, ventilation
  and heating-delivery templates, facade assumptions, energy-class and Fgeo rules,
  service lives, end-of-life factors, cost indices, carrier scenarios, the renovation
  cost model and existing-equipment defaults, each with its sources. The cost
  calibration stays out ([#193](https://github.com/SB-Chalmers/epsm_data/issues/193)).
- Boverket's energy performance number and A to G energy class, as in force from
  1 October 2026: `energy_performance_number` weights delivered energy per carrier
  (BFS 2026:9) and `energy_class` reads the class from the limits in BFS 2026:10 for
  every building category, with the municipality's Fgeo
  ([#182](https://github.com/SB-Chalmers/epsm_data/issues/182)).
- Printing a `ConstructionSet`, `Element`, `Component`, `Layer`, `Material`,
  `EnvironmentalFactor` or `RenovationMeasure` now gives one short line with its key
  values and a suggested next step, instead of the full nested record
  ([#169](https://github.com/SB-Chalmers/epsm_data/issues/169)).
- [Using Data in a study](docs/using-data-in-a-study.md): a researcher's tour of what a
  study takes from this package (archetypes, the renovation catalogue and packages,
  sourced and assumed values, the uncalibrated cost model, EPD values and their
  fallbacks, and the opt-ins). Its code runs as a test (#173).
- `tools/calibrate_cost_model.py` fits a calibration factor only from at least three
  price-book items (`--min-items`), as their geometric mean. Work types with fewer are
  pooled within a group of similar work or stay at 1.0, and the stored fit no longer
  holds the lowest and highest ratio, so no stored figure gives back one item's price.
  An estimate says `(uncalibrated)` when its own work type was not fitted (#170).
- The cost model is calibrated to Wikells Sektionsdata ROT 2026-10-01 under the
  three-item rule: `k_work` is 0.85 for facade boards (render and brick) and roof boards
  above the deck (pooled as exterior insulation), 1.3 for blown loose fill in the attic
  and 1.4 for interior lining. The other work types have fewer than three items and stay
  at 1.0. Pass `k_work=1.0` to `estimate()` for the uncalibrated model.
- Two EPD-based references have a climate value on a fresh install. Until its EPD is
  fetched, loose glass wool uses Boverket's generic record for glass wool blown onto an
  attic floor, and the low-flow fitting set uses 0.26 kg CO2e per m2 for A1–A3 from
  CO2data's generic faucets (Boverket has none). Each reference is labelled as the
  fallback while it is in use (#166).
- End-of-life factors for the renovation catalogue's own insulation materials:
  cellulose loose fill, and wood fibre loose fill and batts by proxy, so a step that
  replaces them gets a climate total (#163).
- The cost model prices existing equipment: `CostModel.removal_cost(product_id,
  quantity)` for taking out a heat generator, exhaust fan or air handling unit that a
  measure replaces (labour hours, with their own `k_work`), and
  `replacement_cost(product_id, quantity)` for buying it again when its service life
  ends. Heat-generator prices are derived from the Danish Energy Agency's Technology
  Data (CC BY 4.0), converted from 2025 euros; the rest are marked assumptions
  ([#156](https://github.com/SB-Chalmers/epsm_data/issues/156)).
- **PyPI packaging.** The version is written in `pyproject.toml`, so tools can read it
  without building, and the package metadata carries the README, authors, keywords,
  classifiers and project links. Publishing to PyPI: tagging `v<version>` now runs
  `.github/workflows/release.yml`, which builds the sdist and wheel, checks them with
  twine and that the tag names the package version, and publishes them to PyPI by trusted
  publishing (GitHub environment `pypi`, no stored token). Development checks now install
  the built wheel in a fresh environment. (#101)
- Opt-in measured internal gains: `select_operating_profile(..., internal_gains="measured")`
  sets office business electricity to 57.1 kWh/m² (STIL survey) instead of Sveby's 50.
  Not cohort-tested; other uses keep Sveby with a note (#34).
- End-of-life transport (C2) now uses Boverket's own lorry, fuel and last-mile
  distance (0.00899 kg CO2e/kg) in place of a CO2data lorry value and an assumed 50 km.
  CO2data remains only where Boverket has no value: waste processing, disposal and the
  heat pump unit ([#151](https://github.com/SB-Chalmers/epsm_data/issues/151)).
- Existing heat generators as products, so a measure that replaces one can count
  its removal: `RenovationCatalogue.existing_equipment()` and
  `existing_heat_generator(carrier, fuel=None)` give a district-heating substation,
  oil, gas or biomass boiler, or electric boiler per kW of rated capacity, assessed as
  galvanised steel with assumed masses (#149).
- `tools/calibrate_cost_model.py` fits the cost model's `k_work` factors to a licensed
  price book export on the licence holder's machine and stores only the rounded
  factors ([#143](https://github.com/SB-Chalmers/epsm_data/issues/143)).
- A public cost-centre model prices every renovation candidate
  (`epsm_data.renovation.load_cost_model()`): material quantities from the candidate's
  own layers and products, labour hours and plant by work type, transport and
  overhead, each with a unit, a price factor and a status. It returns the usual
  `CostEstimate` per Core driver and has one calibration factor per work type
- Price trends per cost centre: `epsm_data.lifecycle.load_cost_indices()` gives
  Statistics Sweden's construction cost index for materials, labour, plant, transport
  and overheads, 1990 to 2026. `CostEstimate.at_price_year(year, indices)` moves each
  cost item with its own series, and `growth=` projects beyond the last published
  year. Cost items may now use the categories `plant` and `transport`
  ([#143](https://github.com/SB-Chalmers/epsm_data/issues/143)).
- End-of-life climate factors (modules C1 to C4) for every Boverket resource the
  catalogues use: `epsm_data.lifecycle.load_end_of_life_factors()`. Waste processing
  and disposal come from the Finnish emissions database CO2data (Syke, CC BY 4.0);
  taking the part out and transport are stated assumptions. The heat pump unit now has
  a proxy carbon value per kW, and the low-flow fittings and PV balance of system carry
  end-of-life modules and a proxy transport value, so packages that remove or replace parts can get a climate total
  ([#119](https://github.com/SB-Chalmers/epsm_data/issues/119)). See
  [lifecycle inputs](docs/lifecycle-inputs.md#end-of-life-factors).
- An API reference built from the docstrings with Sphinx (`docs/conf.py`, `docs/index.rst`,
  the new `docs` extra). Pull-request checks build it with `-W` and run the docstring
  examples ([#98](https://github.com/SB-Chalmers/epsm_data/issues/98)).
- Public example prices for more renovation measures: exterior wall insulation, attic
  loose fill, window replacement, insulating glass, FTX air handling units (partial)
  and the air-to-water heat pump. Sources are BeBo's 2024 cost guide as republished by
  Boverket, and CIT Energy Management (2013) for the heat pump. 16 of 26 candidates
  now carry a price; `examples/renovation_costs_example.json` shows how to supply your
  own ([#86](https://github.com/SB-Chalmers/epsm_data/issues/86)).
- `ventilation_fan_power(system, year=None)` gives the specific fan power of F, FT and
  FTX systems from Boverket's general advice to BBR section 9:6, with its source. The
  ventilation renovation measures now carry the current values (FTX 1.5, F 0.5 W per
  l/s) as `SystemSwap.specific_fan_power_w_per_l_s`, so a building that gets fans also
  gets their electricity. See [profiles](docs/profiles.md#fan-power)
  ([#120](https://github.com/SB-Chalmers/epsm_data/issues/120)).
- `epsm_data.lifecycle`: yearly carrier climate factors and prices
  (`load_carrier_scenarios`) and component service lives (`load_service_lives`), each
  value with its source. Missing values raise `IncompleteValueError`, never zero.
  Four Energimyndigheten 2025 scenarios give yearly electricity and district heating
  climate factors for 2023–2060, converted by `tools/build_carrier_scenarios.py`.
  Electricity (SCB, 2025) and district heating (Nils Holgersson, 2025) prices are
  filled, and service lives of windows, doors, roof coverings, render and roof
  insulation come from BBSR's 2017 table. See
  [lifecycle inputs](docs/lifecycle-inputs.md).
- `Catalogue.weather_shell(archetype_id, state=None)` returns a configuration's
  representative weather shell as a layered `ROOF` element, so an authoring model
  over a cold attic can carry the same roof that the handover's thermal values
  describe ([#115](https://github.com/SB-Chalmers/epsm_data/issues/115)).
- Carbon references and environmental factors can be stated per `kW` of rated
  capacity, so a heat pump's carbon can follow its size.
- A heat-pump renovation measure, `install_heat_pump.air_water`: a new `install_heat_pump`
  measure type with a `HeatingSwap` payload that replaces the heating delivery
  (seasonal COP 2.4), a `heating_capacity_kw` quantity driver, products per `kW`, and a
  `heat_pump` package. `applies_to` and `StandardPackage.select` take the current
  heating carrier as `heating=`. Carbon and cost are marked incomplete. Core needs a
  resolver for the new payload (SB-Chalmers/epsm_core#146).
- A versioned catalogue export for tools that cannot import Python:
  `epsm-catalogue --export FILE`, covering the LoD2 catalogue, the renovation candidates
  and the ready-made packages, with a JSON Schema in the package. Each GitHub release
  gets the file attached. See [catalogue export](docs/catalogue.md#catalogue-export-for-other-tools).
- `Catalogue.reduced_order_inputs(archetype_id)` returns the values a reduced-order
  (RC) model needs for one configuration: U-values, window properties and ratios,
  infiltration, the ventilation template and the room-side layers that store heat. It
  replaces hard-coded presets such as epsm_rc's `create_swedish_villa`; see
  [reduced-order models](docs/reduced-order.md).
- Three ready-made renovation packages, `envelope`, `windows_ftx` and `deep`, built from
  existing candidates: `RenovationCatalogue.packages`, `RenovationCatalogue.package(id)`
  and `StandardPackage.select(...)`, which picks the candidates that fit one building
  and lists the steps that don't apply. See
  [ready-made packages](docs/renovation-catalogue.md#ready-made-packages).

### Renamed or removed

These old names are gone; importing or reading them now fails. Use the new name.

| Old | Use instead |
| --- | --- |
| `folder=` on `epsm_data.sources.epd.load_resolved`, `save_resolved`, `resolve_reference`, `pending` and `fetch_resolved`; the `"folder"` key in `epsm-catalogue --epd-...` output | `directory=`; the `"directory"` key ([#191](https://github.com/SB-Chalmers/epsm_data/issues/191)) |
| `epsm_data.classification` | `epsm_data.catalogue.keys` |
| `epsm_data.library` | `epsm_data.catalogue.catalogue` |
| `epsm_data.nominal` | `epsm_data.catalogue.handover`, or `epsm_data.catalogue` |
| `epsm_data.operations` | `epsm_data.renovation.operations` |
| `epsm_data.serialization` | `epsm_data.catalogue.serialization`, or `epsm_data.catalogue` |
| `epsm_data.thermal.boundary_conditions.get_boundary_resistances` | `epsm_data.domain.element.surface_resistances` |
| `Catalogue.honeybee_materials` | `Catalogue.thermal_materials` |
| `epsm_data.thermal.boundary_conditions.get_rsi`, `get_rse` | `surface_resistances(...)[0]`, `[1]` |
| `honeybee_id` in `Catalogue.material_records` and handover material references | `thermal_id` |

Saved catalogue payloads that still use `honeybee` and `honeybee_id` keys load as before.

The top level of `epsm_data` is now a short list: `Catalogue`, `RenovationCatalogue`,
`Archetype`, `ConstructionSet`, `Element`, `Component`, `Layer`, `Material`,
`EnvironmentalFactor`, `RenovationMeasure`, `OperatingProfile` and `HVACTemplate`. The
other names are imported from their subpackages. The objects are the same; only the
import line changes, and there are no deprecated aliases
([#141](https://github.com/SB-Chalmers/epsm_data/issues/141)).

| Old name, as `epsm_data.<name>` | Use instead |
| --- | --- |
| `archetype_from_dict`, `archetype_to_dict`, `ArchetypeKey`, `ArchetypeSlot`, `build_archetype`, `construction_set_from_dict`, `construction_set_to_dict`, `export_nominal_constructions`, `reference_construction_set`, `reference_hvac_template`, `validate_nominal_handover` | `epsm_data.catalogue.<name>` |
| `AmbiguousClimateZoneError`, `build_climate_zone_boundaries`, `climate_zone_for_building`, `climate_zone_for_county`, `climate_zone_for_point` | `epsm_data.climate_zones.<name>` |
| `boundary_name`, `Carrier`, `EndUse`, `QuantityDriver` | `epsm_data.contract.<name>` |
| `build_construction_set`, `BuildingArchetype`, `BuildingElement`, `CarbonReference`, `EmbodiedCarbon`, `EnvelopePerformance`, `LayerMaterial`, `LayerSlot`, `OpaqueMaterial`, `RenovationEvent`, `Roughness`, `ShearingLayer`, `WindowElement`, `WindowMaterial` | `epsm_data.domain.<name>` |
| `available_operating_profiles`, `load_generic_other_template`, `load_operating_profile`, `load_standard_record`, `select_dhw_profile`, `select_epc_comparison_terms`, `select_operating_profile` | `epsm_data.profiles.<name>` |
| `Airtightness`, `AirtightnessOperation`, `ConstructionOperation`, `CostEstimate`, `CostItem`, `DHWOperation`, `DHWReduction`, `HeatingSwap`, `LayerAddition`, `MEASURE_TYPES`, `ParameterDefinition`, `Payload`, `PAYLOADS`, `Product`, `PVArray`, `PVOperation`, `RenovationCandidate`, `SystemOperation`, `SystemSwap`, `VentilationLayout`, `WindowSwap` | `epsm_data.renovation.<name>` |
| `check_catalogue`, `load_sanity_fixture` | `epsm_data.sanity.<name>` |
| `SourceCache` | `epsm_data.sources.<name>` |
| `facade_assumptions`, `heating_delivery_template`, `ventilation_fan_power`, `ventilation_template_id`, `ventilation_templates` | `epsm_data.templates.<name>` |

### Documentation

- [Sources: Licensed data](docs/sources.md#licensed-data) sets out in one place how
  licensed values are handled: none ship, EPD values are fetched onto your machine,
  Wikells stays with the licence holder apart from rounded calibration factors, and a
  missing value means incomplete, never zero
  ([#91](https://github.com/SB-Chalmers/epsm_data/issues/91)).
- The ventilation era defaults and heat-recovery values now cite their sources where
  public ones exist: residential defaults up to 2005 follow Boverket's BETSI stock
  inspection, and the 0.75 and 0.80 recovery values are set against the EU minimum
  rated efficiency for heat recovery units (Regulation (EU) No 1253/2014). The premises
  defaults, the residential FTX default from 2006 and recovery for units before 2006
  stay labelled as EPSM assumptions. No value changes
  ([#82](https://github.com/SB-Chalmers/epsm_data/issues/82)).

- The ventilation templates say which heat-recovery values are assumptions (0.60 and
  0.75 for older FTX, and the recovery of an observed FTX before 2022) and which have
  sources ([#82](https://github.com/SB-Chalmers/epsm_data/issues/82)). No values change.
- Window-to-wall ratios say plainly which parts have a source: the single- and
  multi-family defaults come from TABULA, while the office and school ratios and every
  orientation split are assumptions. `facade_assumptions()` returns a new
  `orientation_tier` ([#83](https://github.com/SB-Chalmers/epsm_data/issues/83)). No
  values change.
- Infiltration now names its source in every archetype: the single-family, office and
  school rates are the TABULA air-tightness classes, assigned per era by EPSM; the
  multi-family per-area rates are marked as assumptions. The catalogue guide explains
  the two units ([#81](https://github.com/SB-Chalmers/epsm_data/issues/81)). No values
  change.
- The existing window U-values of office SE.03–SE.06 and school SE.03–SE.06 are now
  marked as assumptions in their provenance (they come from internal period tables), and
  the catalogue guide lists where every existing window value comes from
  ([#84](https://github.com/SB-Chalmers/epsm_data/issues/84)). No values change.
- Licence notices for third-party data: `LICENSE-boverket.txt` and
  `LICENSE-epd-international.txt` ship next to the source files, and the README lists
  each provider's terms ([#67](https://github.com/SB-Chalmers/epsm_data/issues/67)).
- [Validation](docs/validation.md#one-building-one-year) says the ±20 % match band is
  a working choice, that match rates depend strongly on it, and that matching one of
  three states should be judged against chance.
- [Validation](docs/validation.md#area-basis-and-per-m-reporting) requires per-m²
  heating and the Atemp-to-model area ratio for every building, and puts any oracle or
  ceiling on the same area basis as the score.
- A [glossary](docs/glossary.md), a table of construction-era years in
  [catalogue](docs/catalogue.md#construction-eras), a citation file
  ([CITATION.cff](CITATION.cff)) and a [contributing guide](CONTRIBUTING.md).
- The [validation](docs/validation.md) page is a reference page: one table of adopted
  values with their sources and status.
- The construction recipe notes moved to `evidence/constructions/`
  (`single_family_layers.md`, `multi_family_layers.md`, `office_layers.md`,
  `school_layers.md`); source locators in the catalogue point to the new paths.
  [evidence/README.md](evidence/README.md) lists every evidence file.
- The self-draught template note and [profiles](docs/profiles.md#ventilation-templates)
  explain that 0.5 ACH is the BBR flow of 0.35 L/(s m²) at a 2.5 m room height, so a
  consumer that applies the flow on a building's own volume gets a lower ACH. The value
  is unchanged.

### Changed values

- Roof boards now fit a flat roof that a building holds as its top floor, which is how
  Core hands over a compact roof. Before, no roof insulation applied to flat-roofed
  buildings made from archetypes of homes, schools and offices built before 1960, so
  the `envelope` and `deep` packages ran without their roof step. Results of these
  packages change for such buildings
  ([#225](https://github.com/SB-Chalmers/epsm_data/issues/225)).
- Soft wood-fibre board and wood shavings, two historic materials, now have carbon
  factors from open ÖKOBAUDAT datasets (free of charge for all users and uses): the
  generic wet-process wood fibre board (A1–A3 0.722 kg CO₂e/kg) and the Baufritz HOIZ
  planer-shavings EPD (A1–A3 0.211, A4 0.027 kg CO₂e/kg), both on the GWP-GHG basis
  (GWP-fossil plus GWP-luluc). Before, both were unknown. Historic coke-ash fill stays
  unknown, listed as a known gap in [Sources](docs/sources.md#historic-materials)
  ([#88](https://github.com/SB-Chalmers/epsm_data/issues/88)).
- `epsm-catalogue --epd-fetch` saves a `0` in a module the EPD does not declare as
  unknown, not as zero. A module counts as declared when at least one result or exchange
  in the dataset gives it a non-zero value. For EPD-IES-0005222:003 (Tagene rock fines)
  this turns A4 and C2 to C4 from 0 into unknown; fetch again to update a saved file
  ([#202](https://github.com/SB-Chalmers/epsm_data/issues/202)).
- `evidence/swedish_product_inventory.json` no longer copies GWP figures from EPD Norge
  (NEPD-4340-3565-EN) or EPD Danmark (MD-22046-EN). Like EPD International, their figures
  are not redistributed: the EPD numbers and links stay, and the thermal values that cite
  these EPDs are unchanged. Neither figure was used in any calculation
  ([#85](https://github.com/SB-Chalmers/epsm_data/issues/85)).
- Exterior wall insulation (`insulate_wall.stone_wool_100` and `.stone_wool_200`) now
  installs a 20 mm lime-cement render (Boverket 6000000091, 36 kg per m2) outside the
  stone wool board. Before, only the board was inventoried, while the price and the
  40-year service life were those of a rendered facade. The measure's production impact
  rises from about 14 to about 24 kg CO2e per m2 of wall at 100 mm, and the render is
  counted again when the facade is renewed. The 20 mm thickness is an EPSM assumption;
  the steel mesh and the fixings are still not inventoried. The cost model prices the
  render as before, so costs do not change. The wall's U-value changes by under 1 %
  ([#200](https://github.com/SB-Chalmers/epsm_data/issues/200)).
- **Renovation service lives** now cite their source (#87): wall insulation 40 years
  (BBSR 335.641, was 50), glazing upgrade 30 (BBSR 334.316, was 25); roof insulation,
  windows and the heat pump keep their values, now sourced from BBSR and the Danish
  Energy Agency. Ventilation, sealing, PV, low-flow fittings and basement insulation stay
  marked as EPSM assumptions. The existing-component table's wall insulation is 40 too.
- **Office SE.01, existing state**: wall 0.52, window 2.2 and attic floor 0.26 W/(m² K)
  from Boverket's BETSI office inspections (were wall 0.70 and window 2.3 from the STIL2
  school proxy, and attic 0.48). Recorded as calibrated, not validated: the values were
  chosen after seeing this cohort's EPC result. The standard and advanced attic floors add
  their insulation on top of the existing one (0.135 and 0.091, were 0.176 and 0.108)
  ([#132](https://github.com/SB-Chalmers/epsm_data/issues/132)).
- **Honeybee thermal bridges**: when the surcharge is larger than the most resistive layer
  can carry, as in an attic with two insulation layers, every layer now gives up the same
  share of its resistance instead of the export failing. Other constructions are unchanged.

### Changed

- File reading and writing now live in one module, `epsm_data.io`; the catalogue,
  renovation, lifecycle, profile and source modules call it. Results are unchanged.
  `load_cost_model(path=..., calibration=...)` now reads your own files as UTF-8, as
  every other loader already did ([#176](https://github.com/SB-Chalmers/epsm_data/issues/176)).
- EPD values are no longer shipped. EPD International's terms do not allow EPD data to
  be redistributed, so the three EPD-based carbon references (the Tagene rock fines, the
  Knauf glass wool and the low-flow mixer set) now ship only the EPD identifier, link and
  where to read the value. Fetch them from EPD International's public EPD data with
  `epsm-catalogue --epd-fetch all`, or enter them with `epsm-catalogue --epd-set`; until
  then they are listed in `Catalogue.unresolved_epds` and use a public fallback where
  one exists (the rock fines have none and stay unknown). They do not make
  archetypes incomplete. See `docs/sources.md`.

## 0.9.0rc2 — release candidate (27 November 2026)

A candidate for 0.9.0. It replaces 0.9.0rc1, which was never published. The reasoning and
sources for each changed value are in [validation](docs/validation.md) and
[profiles](docs/profiles.md).

### Changed values

- **Service lives of heating equipment**: the heat pump (20 years, was assumed), district
  heating substation (25) and boiler (20) now come from the Danish Energy Agency and
  Energinet's *Technology Data – Heating installations* (CC BY 4.0). Radiators and
  hot-water heaters still have no public source and stay missing
  ([#125](https://github.com/SB-Chalmers/epsm_data/issues/125)).
- **School SE.01 and SE.02, existing state**: external wall and window U-values from
  Energimyndigheten's STIL2 school inspections (ER 2007:11). SE.01: wall 0.70, window 2.3
  (were 1.19 and 2.8). SE.02: wall 0.40, window 1.9 (were 0.48 and 2.7).
- **Office SE.01 and SE.02, existing state**: the same STIL2 school values, as a proxy
  (no office survey with U-values exists). SE.01: wall 0.70, window 2.3 (were 0.95 and
  2.8). SE.02: wall 0.40, window 1.9 (were 0.60 and 2.8).
- **SE.07 heat recovery**: FTX in SE.07 uses an in-use recovery of 0.60 for every
  building type (was 0.80), as the era default and for an observed FTX. Advanced
  renovation still installs 0.80.
- **Exhaust-air heat pumps in SE.07**: seasonal COP 3.0 (top of the Energimyndigheten
  2013 range for floor heating).
- In the changed states, roof, ground, airtightness, standard and advanced are
  unchanged.

### New features

- `heating_delivery_template("heat_pump", heat_pump_type=..., era=...)`: seasonal COP by
  the heat-pump type in the EPC: ground 2.75; exhaust air 2.4 before 2006, 2.75 from 2006
  and 3.0 in SE.07; air–water 2.4; air–air 2.0. Without a pump type it is 2.75.
- `epsm_data.honeybee.to_honeybee(catalogue, id, ...)` exports a configuration as a
  honeybee-energy ConstructionSet, ProgramType and IdealAirSystem. `apply_to_rooms` adds
  windows, airtightness, thermal bridges and an ISO 13370 ground floor. Windows carry
  Sveby's occupant shading factor (0.71; schools 0.65; none for multi-family). Install
  with `pip install "epsm_data[honeybee]"`.
- `ventilation_templates.json` has an optional table, `observed_ftx_by_category_era`,
  that overrides the observed-FTX recovery per building type.

### Removed

- Unused names: `ComponentState`, `RenovationMeasureType`, `BuildingElement.from_name`,
  `ShearingLayer.sort_order` and `resolve_fractions`.

### How to upgrade

Code that used the removed names should drop them; nothing replaces them. Results for
SE.07 buildings and for school and office SE.01–SE.02 existing states will change.

## 0.8.0 — 21 November 2026

### New features

- `heating_delivery_template("heat_pump")`: a sourced delivery template with the
  Swedish field-average seasonal COP of 2.75.
- `select_epc_comparison_terms(type, municipality_code=...)`: the terms an EPC's measured
  heating includes but a building model does not simulate (window airing with the BFS
  2026:9 Fgeo table, and BEN's hot-water circulation).

### Changed

- Measured-use office source locators now name their evidence: operator examples in
  Sveby kontor 1.0, p. 12.
- `docs/validation.md` describes how the catalogue was calibrated.

## 0.7.0 — 29 October 2026

Works with EPSM Core 0.9.0, LCA 0.3.0 and RC 0.11.0, which read it through `epsm_data.contract`.

### Renovation catalogue

- `RenovationCatalogue.load()` reads a limited renovation catalogue (schema 2):
  25 candidates over nine measure types, independent of archetype states. Each
  candidate carries one typed payload (`LayerAddition`, `WindowSwap`,
  `SystemSwap`, `PVArray`, `DHWReduction`, `Airtightness`), its products and a
  `CostEstimate`. Licensed prices are applied from an overlay outside the package.
- `epsm_data.contract` names what Data, Core and LCA share: `QuantityDriver`,
  `Carrier`, `EndUse`, `boundary_name` and the inventory factor-reference keys.
- Products without a Boverket record carry a `CarbonReference`.
- New operations: `AirtightnessOperation`, `PVOperation`, `DHWOperation`.
- Removed: the old in-memory `RenovationCatalogue` and `Cost`; `RenovationMeasure.cost`
  is a `CostEstimate`.

See [docs/renovation-catalogue.md](docs/renovation-catalogue.md).

### New module layout

The package is grouped by task. `from epsm_data import ...` is unchanged.

| Old module | New module |
| --- | --- |
| `library.py` | `catalogue/catalogue.py` |
| `classification.py` | `catalogue/keys.py` |
| `nominal.py` | `catalogue/handover.py` |
| `serialization.py`, `reference.py` | `catalogue/serialization.py`, `catalogue/reference.py` |
| `usecases/build_archetype.py` | `catalogue/authoring.py` |
| `catalogue.py` (renovation measures) | `renovation/measures.py` |
| `operations.py` | `renovation/operations.py` |
| `sanity.py`, `sanity_physics.py`, `sanity_reference.py`, `sanity_nonresidential.py` | `sanity/catalogue.py`, `physics.py`, `references.py`, `nonresidential.py` |
| `sources.py`, `source_cache.py` | `sources/records.py`, `sources/cache.py` |
| `carbon_scope.py` | `carbon.py` |
| `reporting/section_drawing.py` | `plotting.py` |
| `domain/building.py` | `domain/archetype.py` |
| `datasets/standards/` | `datasets/profiles/` |

`profiles.py` and `templates.py` keep their names. `facade_assumptions`,
`ventilation_template_id` and `ventilation_templates` are now exported from `epsm_data`.
Loggers are named after the package area (`epsm_data.catalogue`, `epsm_data.renovation`)
rather than the file, so moving a module no longer renames its logger.

API tidying:

- `ConstructionSet.elements` accepts a role name as well as a `BuildingElement`:
  `elements["EXT_WALL"]`.
- `envelope_u_values` keys are role names throughout; the averaged exterior wall is
  `"EXT_WALL"` (was `"wall"`).
- `Catalogue.handover(archetype_id, state=...)` exports a configuration for Core in one
  call, supplying `nominal_metadata`.
- `repr(Catalogue)` reports `archetypes=` (was `families=`), matching `summary()`.
- Docstrings now state SE.07's single configuration (`state=None`), the ventilation
  template rules per state, which measured-use inputs need an era, and the material
  identity fields.

- For one release, these old paths still import: `epsm_data.classification`,
  `library`, `nominal`, `operations`, `serialization`, and
  `epsm_data.thermal.boundary_conditions` (`get_boundary_resistances`, `get_rsi`,
  `get_rse`, now backed by `domain.element.surface_resistances`). Import from
  `epsm_data` or the new modules instead.
- Removed: the `thermal/` package, the `explorer/` web inspector, the example
  scripts (`archetype.py`, `renovations.py`, `sections.py`,
  `catalogue_composition.py`) and eleven evidence files that nothing cited.
- Examples are four notebooks, `examples/01_` to `04_`. Tests are named
  `tests/test_<area>_<topic>.py`.
- The documentation is seven pages: catalogue, authoring, profiles, sources,
  sanity, climate zones and validation.

### Catalogue

- One normalized offline catalogue: four Swedish building types, seven eras,
  76 physical configurations and 228 climate-zone assignments.
- Shared immutable materials, layers, components, elements and construction sets;
  custom authoring uses the same classes as catalogue selections.
- Portable archetype exchange, forward nominal exports, operating profiles,
  declarative renovation definitions and offline climate-zone lookup.
- Forward sanity checks report thermal, carbon, operation and reference coverage
  separately, with affected catalogue assignments.
- School and office definitions distinguish basement ceilings from soil slabs,
  cold-attic ceilings from weather roofs, and reciprocal intermediate-floor order.
- Source mappings include explicit external carbon references. The retained sand
  proxy has a production factor and unknown A4/A5 modules, which remain visible.
- Every thermal grade is an EPSM record with structured provenance (Swedish
  product declarations, design values, TABULA grades or derivations); the bundled
  Honeybee libraries are removed. Unsourced renovation grades block readiness.
- TABULA-covered windows match TABULA exactly; window optics derive from glazing
  g and light transmittance with a 0.30 frame fraction.
- Resolved payloads use a `thermal` section and `thermal_id`. Older `honeybee` /
  `honeybee_id` payloads still load, `Catalogue.honeybee_materials` remains an
  alias and nominal references carry both ids.
- Every archetype can use any ventilation system: `get(..., ventilation="S"|"F"|"FT"|"FTX")`
  selects the template for a building's observed (EPC) system, with an era default
  when unknown; Advanced installs FTX 0.80. epsm_core applies it automatically, and
  `Catalogue.facade_assumptions()` gives window-to-wall ratios per orientation.
- Ground floors and basement walls are no longer compared with TABULA; ground heat
  transfer belongs to epsm_core / epsm_rc. See [validation](docs/validation.md)
  for how the catalogue is compared with measured heating.
- Removed unused modules (graph visualisation, logging configuration, airflow
  conversion, duplicate thermal engine) and per-archetype snapshot tests.

See [catalogue](docs/catalogue.md), [authoring](docs/authoring.md) and
[sanity checks](docs/sanity.md) for the current interfaces.

## 0.6.0 — 15 October 2026

Unified catalogue and custom authoring, immutable editing, sourced operating
profiles and portable format-4 exchange. The library runs independently of Core
and EPSM.

## 0.5.0 — 15 October 2026

Standard Python logging for catalogue operations, with optional operation context
and explicit standalone configuration. Importing the library configures no output.
