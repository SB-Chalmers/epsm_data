# Renovation catalogue

*Abbreviations are explained in the [glossary](glossary.md).*

A deliberately limited catalogue of renovation **candidates**: what a measure
installs, never where, how much or at what impact.

## Who owns what

| Package | Owns | Never does |
|---|---|---|
| `epsm_data` | Measure types, candidates (components, window records, ventilation templates, products), duct-layout assumptions, cost-estimate *structure* | Choose targets, compute quantities, totals or impacts |
| `epsm_core` | Target selection, geometric quantity drivers, application through `Building.renovate` (the single renovation path), installations, material flows | Read prices or climate factors |
| `epsm_lca` | Carbon of installed/removed quantities (Boverket), cost = rate × driver per stage | Load catalogues or change buildings |

`Building.renovate` alone enforces measure prerequisites and incompatibilities.

## Independent of archetype renovation states

`standard` and `advanced` archetype states describe buildings that were
renovated **before** they entered the stock. They are baselines, not outcomes of
this catalogue. The catalogue holds no packages per state (the ready-made packages
below apply to any state), and its readiness check
never compares against them. Candidates only reuse the shared LoD2 physical
library (components and window records).

## Payloads and the shared contract

A candidate is a small record (identity, sources, service life, cost, products,
companions) holding one typed **payload** that says what it installs:

| Payload | Measure types | Core resolver |
|---|---|---|
| `LayerAddition` | insulate wall / roof / basement | targets, element areas |
| `WindowSwap` | replace / upgrade window | targets, window area and count |
| `SystemSwap` | upgrade ventilation | airflow, fan power, units, risers, terminals, ducts |
| `HeatingSwap` | install heat pump | design heat load (rated capacity) |
| `PVArray` | install PV | roof area and peak power |
| `DHWReduction` | reduce DHW | floor area |
| `Airtightness` | seal envelope | renovated envelope share (an effect) |

The measure type fixes the payload class, the allowed roles and the defaults
(placement side, retained window unit). Payloads are registered in `PAYLOADS`.
Core has one resolver per payload (`epsm_core.measures.RESOLVERS`) and one applier
per Data operation (`epsm_core.renovation_apply.APPLIERS`). `Building.renovate`
works on `ResolvedMeasure` records only. Adding a type means one payload class and
one resolver.

Names shared by the three packages live in `epsm_data.contract`:

- `QuantityDriver` for cost and product drivers;
- `Carrier` and `EndUse`, with `boundary_name` for energy;
- the factor-reference keys of installed products.

Stage quantities keep priced `drivers` apart from descriptive `effects`.

## Measure types

| Type | Roles | Action | Placement |
|---|---|---|---|
| `insulate_wall` | EXT_WALL | add components | exterior (interior candidates override) |
| `insulate_roof` | TOP_FLOOR (cold attic), ROOF (compact) | add components | exterior / cold side |
| `insulate_basement` | BASEMENT_WALL, GROUND_FLOOR | add components | interior / warm side; ceiling over an unheated basement on its underside |
| `replace_window` | WINDOW | replace element; old unit removed | – |
| `upgrade_window` | WINDOW | replace element; unit retained, glazing installed as a product | – |
| `upgrade_ventilation` | – | replace HVAC template; ducts, units and terminals installed as products | – |
| `install_heat_pump` | – | replace the heating delivery (generator and seasonal COP); the unit installed as a product per kW | – |
| `install_pv` | – | add a roof PV array sized from roof area | – |
| `reduce_dhw` | – | reduce hot-water use; fittings installed as products | – |
| `seal_envelope` | – | reduce infiltration; dependent on a host, priced with it | – |

Default targets are the thermal envelope only: elements with an `Outdoors` or
`Ground` boundary. Party walls and internal floors keep their construction. A
candidate may name other `target_boundaries`: attic floors under a cold attic are
`Internal`, and the ceiling over an unheated basement is the `Internal` ground
floor (core refuses it when the basement is heated). `side` overrides the type's
placement, for interior wall linings.

Candidates may install renovation-only materials, layers and components defined in
the renovation dataset, such as cellulose and wood-fibre loose fill (Boverket
6000000137 / 6000000135) and wood-fibre batts (6000000136). The LoD2 library is
not changed.

## Sealing: a dependent measure

`seal_envelope` stands for the airtightness gained when the envelope is opened
and rebuilt. Its hosts are `replace_window` and `insulate_wall`; those candidates
list it in `companions`. Sealing is still a measure of its own: it has its own
candidate, effect, stage entry and log record, but:

- it is never applied by itself; without a host in the same stage, core raises;
- `apply_candidates` adds it automatically after its hosts (`companions=False` opts out);
- it adds no products or cost, because sealant and tape are inside the host's work item
  (`priced_with_host`);
- its effect is a nominal default (`infiltration_reduction`, 20 % for a fully
  renovated envelope), scaled by the share of outdoor envelope area its hosts
  renovated. Core logs `renovation.sealing.default_applied` every time.

## Candidate record

`datasets/renovation/catalogue.json` (schema 2, payloads), written by
`tools/build_renovation_catalogue.py`:

- `candidate_id`, `measure_type`, `name`, `description`, `role`
- what is installed: `component_ids` (outside → inside), `window_id`, or
  `template_id` + `airflow` overrides
- applicability: `roof_topologies`, `from_ventilation`
- dependencies: `companions` (host side), `infiltration_reduction` (sealing side)
- `performance` (declared, for checking), `service_life_years`
- `products`: items outside the layered envelope, each with a quantity
  `driver`, `unit` (item, m, m2), `mass_kg_per_unit` and `boverket_id`
- `layout` (ventilation only): design airflow, terminal densities, branch and
  main duct lengths, riser spacing, unit size, and the duct networks and terminals
  that are new for each existing system (S, F, FT, FTX)
- `cost`: a `CostEstimate`, bundled where a public price exists or supplied by an overlay (see below)

## PV

`install_pv` sizes one array per building: 80 % of the footprint on flat roofs,
30 % of the actual roof surface on pitched roofs, at 130 W per m2 of roof used,
due south, 15° tilt, 12 % system losses. Core appends a `PVSpec` to the
building's renewables. Carbon: mono-Si modules from Boverket 6000000203 (per m2 of
module at 209 W/m2) plus 460 kg CO2e/kWp for inverter and mounting derived from
IEA PVPS Task 12 (2023). Cost: 12,100 SEK/kWp excl. VAT (IEA PVPS NSR Sweden
2024, 10–100 kW), split by the published villa cost structure.

## Heat pump

`install_heat_pump.air_water` replaces the space-heat generator with an air-to-water heat
pump on the existing hydronic distribution. Its `HeatingSwap` payload names the pump
type, and the seasonal COP comes from the [heating delivery profile](profiles.md#heat-pump-delivery):
2.4, a Nordic field value (TemaNord 2019:502). The field value is used for new units too,
because installed performance sits below rated SCOP. The operation replaces only the
delivery section of the building's HVAC system, so airflow and PV stay as they are.
Hot water keeps its current supply.

`from_heating` lists the current carriers it may replace (`district_heat`,
`electric_direct`, `fuel`, `heat_pump`); pass the building's carrier as `heating=` to
`applies_to` or `StandardPackage.select`. Core sizes the unit from the design heat load
and reports it under the `heating_capacity_kw` driver. The product
`heat_pump.air_water_unit` is per kW of rated capacity. Boverket has no generic record
for heat pumps, so its carbon is a proxy: the Finnish emissions database CO2data gives
17 kg CO2e per kg for a split air-to-air heat pump, including the refrigerant charge,
and the unit is assumed to weigh 15 kg per kW. That is 255 kg CO2e per kW for
production and 7 kg CO2e per kW at end of life. Check the mass against the product you
choose. Its 20-year service life is the Danish Energy Agency's central value for an air-to-water heat pump.

### Existing heat generators

A heat pump replaces whatever generator the building has, so LCA also needs the
removed unit: its end of life (C1 to C4) and the like-for-like replacements made before
the swap. `existing_equipment.json` holds those units as products, per kW of rated
capacity under the `heating_capacity_kw` driver. `RenovationCatalogue.existing_equipment()`
returns them by ID, and `existing_heat_generator(carrier, fuel=None)` maps Core's
heating carrier to one:

| Carrier | Fuel | Product | Mass per kW |
|---|---|---|---|
| `district_heat` | | `heat_generator.district_heating_substation` | 1.5 kg |
| `fuel` | `oil` (default) | `heat_generator.boiler_oil` | 10 kg |
| `fuel` | `gas` | `heat_generator.boiler_gas` | 2 kg |
| `fuel` | `biomass` | `heat_generator.boiler_biomass` | 15 kg |
| `electric_direct` | | `heat_generator.electric_boiler` | 5 kg |
| `heat_pump` | | `heat_pump.air_water_unit` (above) | 15 kg |

Boverket has no generic record for heat generators either, so each unit's mass is
assessed as galvanised steel (6000000221), which gives production from Boverket and end
of life from the [end-of-life factors](lifecycle-inputs.md#end-of-life-factors). The masses are EPSM assumptions
from typical single-family units and leave out oil and accumulator tanks. A building
with direct electric heating usually has panel radiators and no central unit; the
electric boiler stands in for it.

## Low-flow DHW

`reduce_dhw` lowers `dhw_kwh_m2_year` by 25 % (RISE/E2B2 measured 28 %) in the
operation profile and in zone use overrides. Cost 90 SEK/m2 Atemp (SBUF 11488,
2009, escalated by an assumed 45 %). The A1–A3 carbon comes from two mixer EPDs once you
have fetched them (see [sources](sources.md)); until then a public fallback of
0.26 kg CO2e/m2 from CO2data's generic faucets is used and labelled as such.
Products without a Boverket record carry a `CarbonReference` stated per the
product's unit, with its source URL and method. Transport (A4) is a proxy from
Boverket's value for galvanised steel products and site waste (A5.1) is zero,
since the product is installed whole; the rest of A5 is an explicit unknown.
Core passes the reference with each installation and
LCA reads it like any other external declaration.

## Cost attribute

```
CostEstimate(currency, price_year, items, coverage="complete"|"partial",
             missing_scope, includes_vat=False, source_references, notes)
CostItem(category: material|labour|subcontractor|overhead,
         rate per driver unit, driver, labour_hours per driver unit, source)
```

Drivers are the quantities Core resolves: `element_area_m2`, `window_area_m2`,
`window_count`, `floor_area_m2`, `airflow_l_s`, `duct_length_m`,
`supply_terminal_count`, `exhaust_terminal_count`, `ahu_count`, `riser_count`,
`building`. An estimate marked partial must name what it does not price. LCA then
reports the priced subtotal but leaves the total open.

### Which measures come with a price

The bundled prices are public example costs, good for comparing packages and for a
first estimate. They are not quotes: use your own prices when a study depends on them.

| Measure | Bundled price | Source |
|---|---|---|
| Exterior wall insulation, 100 and 200 mm | 3,900 SEK per m2 of facade, the whole facade job (2023) | BeBo 2024, republished by Boverket |
| Attic loose fill, all thicknesses and materials | 450 SEK per m2 of attic floor (2023) | BeBo 2024, republished by Boverket |
| Window replacement, all three windows | 7,000 SEK per m2 of window (2023) | BeBo 2024, republished by Boverket |
| Insulating glass in the inner sash | 6,200 SEK per m2 of window, with the window renovation (2023) | BeBo 2024, republished by Boverket |
| FTX ventilation | 350,000 SEK per air handling unit (2023). Partial: ducts, terminals and builder's work are not priced | BeBo 2024, republished by Boverket |
| Air-to-water heat pump | 7,000 SEK per kW of peak output, installed, excl. VAT (2013, not escalated) | CIT Energy Management 2013 |
| Roof PV | 12,100 SEK per kWp, excl. VAT (2024) | IEA PVPS NSR Sweden 2024 |
| Low-flow fittings | 90 SEK per m2 Atemp (2026) | SBUF 11488 |
| Brick-faced and interior wall insulation, roof boards, basement insulation, exhaust ventilation (F) | none: supply your own | |

Sealing is priced with its host measure. The BeBo table gives one example cost per
measure for multi-family buildings and does not say whether VAT is included. It has
one insulation thickness per measure, so the same rate is used for every thickness;
each estimate's `notes` say what the source example was. The facade and window rates
are the price of the whole job. Where the facade or the windows are due for
maintenance anyway, the same table prices the work without the energy measure
(3,200 SEK per m2 of facade, 3,700 SEK per m2 of window), and the difference is what
the energy measure adds.

### Cost basis and the public range check

EPSM's costs are per-job contractor costs for a stated scope: the added layers, the new
window or the installed unit, priced the same way for every measure so that packages
can be compared. They come from the cost-centre model below, calibrated to the Wikells
price book. The split between the cost of the energy measure and work that would be
done anyway (a facade that is due for new render) is not made yet; the full cost of the
stated scope is used.

The public example costs above are one figure per measure for a typical multi-family
job, so they are a range check, not a target. Where BeBo also prices the job without
the energy measure, the model's scope should lie between that increment and the whole
job. `python tools/check_public_costs.py --write` regenerates this table from public
data only (model price divided by public price, at the model's price year):

<!-- public-check:start -->
| Candidate | Work type | Model / public, uncalibrated | Model / public, calibrated | Model / energy-measure increment |
|---|---|---|---|---|
| `insulate_wall.stone_wool_100` | facade_board_render | 0.45 | 0.38 | 2.14 |
| `insulate_wall.stone_wool_200` | facade_board_render | 0.53 | 0.45 | 2.51 |
| `insulate_roof.attic_loose_glass_wool_200` | attic_blow_loose_fill | 0.47 | 0.62 |  |
| `insulate_roof.attic_loose_stone_wool_300` | attic_blow_loose_fill | 0.72 | 0.94 |  |
| `insulate_roof.attic_loose_glass_wool_500` | attic_blow_loose_fill | 0.97 | 1.27 |  |
| `insulate_roof.attic_cellulose_300` | attic_blow_loose_fill | 0.64 | 0.83 |  |
| `insulate_roof.attic_wood_fibre_300` | attic_blow_loose_fill | 0.89 | 1.16 |  |
| `replace_window.u_1_22` | window_replacement | 0.76 | 1.52 | 3.22 |
| `replace_window.u_0_90` | window_replacement | 0.93 | 1.86 | 3.94 |
| `replace_window.u_0_76` | window_replacement | 1.10 | 2.20 | 4.66 |
| `upgrade_window.insulating_glass_inner_sash` | window_glazing_upgrade (not fitted) | 0.25 | 0.25 | 0.61 |
| `install_heat_pump.air_water` | heat_pump_install (not fitted) | 1.04 | 1.04 |  |
| `install_pv.roof_south_15` | pv_install (not fitted) | 1.21 | 1.21 |  |
| `reduce_dhw.low_flow_fittings` | fittings_swap (not fitted) | 0.54 | 0.54 |  |
<!-- public-check:end -->

The facade candidates lie inside their range: more than the insulation increment,
because they include new render, and less than the whole facade renovation. Attic loose
fill is close to the public example. Window replacement, calibrated, is 1.5 to 2.2 times
the BeBo example; the price book prices single windows with removal, while the BeBo
figure is a whole-building job. The insulating-glass upgrade has no price-book item and
is well below its public example.

### Cost-centre model

For a step-by-step, illustrated walk-through, see [How renovation costs are set up](costing-guide.md).

`load_cost_model()` prices every candidate from public quantities and price factors,
so a study is never left without a cost. Per unit of one of Core's drivers:

```
cost = k_work × (1 + overhead) × (material × (1 + transport) + labour + plant)
```

| Centre | Quantity per driver unit | Price factor |
|---|---|---|
| material, layers | m³ of material per m² of element: the layer thickness plus 5 % waste | SEK per m³ |
| material, products and finishes | the product's unit per driver unit (m² of window, item, kW, kWp, m of duct) | SEK per that unit |
| labour | hours per driver unit, by work type | SEK per hour |
| plant | m² of scaffold or roof access per driver unit, by work type | SEK per m² |
| transport, overhead | 5 % of material; 15 % of the direct cost | shares |

A measure row in `cost_model.json` can price one of its materials with another factor
(`material_factors`), where the same material is used in a different form of work. The
stone wool board under a basement ceiling is priced at the batts rate, not the rigid
facade-board rate.

```python
from epsm_data.renovation import load_cost_model
model = load_cost_model()
estimate = model.estimate(renovations.get("insulate_roof.attic_cellulose_300"))
model.quantities(renovations.get("insulate_wall.stone_wool_200"))   # what is priced
```

The result is a `CostEstimate` with one item per centre and driver, so Core, LCA and
`evaluate()` read it like any other estimate. Every quantity and price factor states
its unit, and the model raises when they do not match. Sealing is priced with its
host measure and has no estimate of its own.

The labour rate is derived from SCB's 2024 pay statistics for carpenters plus
employer contributions. The material prices, hours and plant are rounded EPSM
assumptions, marked `assumed` row by row in `datasets/renovation/cost_model.json`.
Each work type has one calibration factor `k_work` in `cost_calibration.json`; all
are 1.0 until they are fitted. A licence holder fits them with
`python tools/calibrate_cost_model.py EXPORT.xlsx`, which compares the uncalibrated
model with a Wikells Sektionsdata export at the model's price year.

A factor fitted to one price-book item, times the public model price, would give that
item's price back. So every factor rests on at least three compared items
(`--min-items`) and is their geometric mean, which is no single item's ratio. An item is
one candidate compared with one price-book post; a candidate can be compared with more
than one post that describes the same work (`ALTERNATIVES` in
`tools/wikells_cost_overlay.py`), so a work type with a single candidate can still be
fitted. Where no post has the candidate's build-up, the candidate is instead compared
with estimates rebuilt from the price book's resource lines (`COMPOSITES`): the lines
for the same layers and tasks, with material scaled to the candidate's thickness and
labour kept, plus the posts' own overhead share. The tool also prints, without storing
it, how the price book's material cost per m³ compares with the model's material price
factors where three or more lines price the same material. It also checks whether the model ranks
the candidates like the price book, each priced on the same reference building. On the
2026-10 edition (11 candidates, the basement floor priced by its rebuilt estimate):
Spearman 0.72 uncalibrated and 0.98 calibrated, no pair in a different order and no
candidate more than one rank away. The factors were fitted to the same items, so this
shows the fit working rather than an independent test. The price book gives several
candidates of one measure the same price (insulation thicknesses, the two lower-grade
windows), because they map to one post; the model orders those by quantity. Work types with fewer items are pooled within a group of similar work (exterior insulation,
interior insulation, windows, building services) and share one factor when together
they reach the minimum; otherwise they stay at 1.0. A factor whose items disagree by
more than a factor of three (highest over lowest ratio, `--max-spread`) also stays at
1.0, because its items do not describe the same work closely enough. A work type with its own factor is
kept out of the pool, so no two published factors differ by fewer than three items.

The tool prints, and with `--write` stores, only the factors rounded to two significant
figures, the edition they were fitted to, each factor's basis (own items or a pool),
the number of candidates and items and the width of their spread. No price, hour, item text or
single item's ratio is printed or stored. An estimate's first note says
`(uncalibrated)` when its own work type was not fitted. The public example costs stay as
a range check on the model (see [Cost basis and the public range check](#cost-basis-and-the-public-range-check)). To use your own figures, copy either file, change
rows and pass the copies: `load_cost_model(path, calibration=...)`.

### Existing equipment: removal and like-for-like replacement

The same file prices the equipment a building already has
(`RenovationCatalogue.existing_equipment()` and the catalogue's exhaust fan and air
handling unit):

```python
model.removal_cost("heat_generator.district_heating_substation", 12.0)   # kW
model.replacement_cost("fan.exhaust_300", 2)                             # units
```

- **Removal** is what a measure pays to take the old unit out: labour hours at the
  labour rate plus overhead, times `k_work` of the `equipment_removal` work type. A
  heat generator takes 12 h plus 0.1 h per kW. The 12 h reproduce the 490 EUR the
  Danish Energy Agency gives for dismantling and disposing of a single-family heat
  installation; the per-kW part and the hours for ventilation units (2 h for a fan,
  8 h for an air handling unit) are EPSM assumptions.
- **Replacement** is the all-in price of buying the unit again when its service life
  ends. Heat generators follow a straight line, a price per unit plus a price per kW,
  through the Danish Energy Agency's 2025 figures for an existing single-family
  house and an existing apartment block (equipment plus installation, which includes
  taking out the old unit). They are Danish prices at 11.0671 SEK per EUR, not
  Swedish quotes. Ventilation units use the model's own price factors and hours.
  Replacement prices are not scaled by `k_work`.

Windows and envelope layers need no entry: their removal is part of the work type
that replaces them.

### Using your own prices

Prices from licensed price books must stay outside the repository. Put them, or any
other prices of your own, in an overlay file. An overlay replaces the bundled
estimate for the measures it names. [`examples/renovation_costs_example.json`](../examples/renovation_costs_example.json)
shows the format with made-up values. Overlay keys are a candidate ID, `<measure_type>/<role>`
or `<measure_type>`, and the most specific key wins:

```python
renovations = RenovationCatalogue.load(Catalogue.load(), costs="private/costs.json")
```

`tools/wikells_cost_overlay.py EXPORT.xlsx OUT.json` builds such an overlay from a
Wikells Sektionsdata export. It records which work item prices which measure.

## Service lives

Each candidate's `service_life_years` comes from the same sources as
[`load_service_lives()`](lifecycle-inputs.md#service-lives), and its first note says which:

| Measure type | Years | Source |
|---|---|---|
| `insulate_wall` | 40 | BBSR 2017, 335.641 (insulation with render) |
| `insulate_roof` | 50 | BBSR 2017, 364.211 (≥ 50 a) |
| `replace_window` | 40 | BBSR 2017, 334.212 (plastic or softwood frame) |
| `upgrade_window` | 30 | BBSR 2017, 334.316 (insulating glazing) |
| `install_heat_pump` | 20 | Danish Energy Agency, Technology Data 0007, 207 |
| `insulate_basement` | 50 | Assumed, as roof insulation |
| `upgrade_ventilation` | 25 | Assumed |
| `seal_envelope` | 40 | Assumed, as the window |
| `install_pv` | 30 | Assumed |
| `reduce_dhw` | 15 | Assumed |

BBSR covers construction elements only, and the Danish data covers heat generation, so
services other than the heat pump have no public source yet.

## Ventilation quantities (Core)

For each conditioned part, with a conditioned basement counted as a storey:

- airflow = the building's own mechanical airflow per m² × floor area, and at least
  `mechanical_vent_l_s_m2` (0.35 l/s per m², the minimum for homes). A school or an office
  keeps its larger airflow
- units = ⌈airflow / `ahu_max_airflow_l_s`⌉
- risers = ⌈footprint / `riser_area_m2`⌉
- duct length = new networks × Σ(risers × height + storeys × footprint ×
  `main_duct_m_per_m2`) + new terminals × `branch_length_m`

Existing networks are retained. S → FTX adds two networks and both terminal kinds;
F → FTX adds the supply network and supply terminals.

## Ready-made packages

Four packages bundle existing candidates for quick studies and the sample dataset.
They are stored in `datasets/renovation/packages.json` and loaded with the bundled
catalogue:

| Package | Steps (candidates, preferred first) |
|---|---|
| `envelope` | wall: stone wool 100 mm; roof: attic loose glass wool 200 mm, or roof board 150 mm on a compact roof; windows: U 0.90 |
| `windows_ftx` | windows: U 0.90; ventilation: FTX 0.80 |
| `heat_pump` | heat pump: air-to-water |
| `deep` | wall: stone wool 200 mm; roof: attic loose glass wool 500 mm, or roof board 250 mm; ground floor: EPS 45 mm + screed; windows: U 0.76; ventilation: FTX 0.80 |

The envelope and deep packages follow the usual and advanced refurbishment levels of
the Swedish TABULA typology for roofs, floors and windows. The walls use the nearest
candidates here (TABULA adds 45 mm or 70 mm with panelling, which this catalogue does
not have). They are EPSM assumptions, not measured renovation practice. Sealing is
added by Core with its hosts, as for single candidates.

A package is data: it chooses no targets and computes nothing. `select` picks, for one
building, the first candidate of each step that applies to its construction, roof and
ventilation. A step with no applicable candidate is listed in `not_applicable`, and the
rest of the package still applies.

```python
from epsm_data import Catalogue
from epsm_data.renovation import RenovationCatalogue

catalogue = Catalogue.load()
renovations = RenovationCatalogue.load(catalogue)
deep = renovations.package("deep")
selection = deep.select(renovations, catalogue.get("sf_se02").construction_set,
                        roof_topology="cold_attic", ventilation="S")
selection.candidate_ids   # pass these to Core's Building.renovate, in this order
```

`RenovationCatalogue.load(..., packages=path)` reads your own package file in the same
format.

## Readiness

`RenovationCatalogue.readiness(library)` checks every measure type against every
archetype's current construction (Existing, or the single default state). It
reports candidate counts, priced and fully priced counts, archetypes without an
installable candidate, and any operation that fails to apply.

## Known gaps

- Upgrade-window U 1.3, the glazed share, the ventilation layout, and the
  AHU/terminal masses (galvanised-steel proxies) are EPSM assumptions to calibrate.
- Service lives for ventilation, sealing, PV, low-flow fittings and basement insulation are EPSM assumptions; no public table covers them yet (see [Service lives](#service-lives)).
- Materials whose carbon comes from an EPD reference (for example the loose
  glass wool) need external-carbon support in `epsm_lca`.
- No public price was found for ventilation ductwork and terminals, exhaust
  ventilation, roof boards, basement insulation, or brick-faced and interior wall
  insulation.
- The heat pump's carbon is a proxy from an air-to-air unit and an assumed mass per kW.
  There is no ground-source candidate (its COP is known, but borehole quantities are not).
