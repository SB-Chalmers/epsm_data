# The archetype catalogue

*Abbreviations are explained in the [glossary](glossary.md).*

The catalogue holds representative Swedish buildings, called archetypes. Each
archetype gives the constructions (walls, roofs, floors, windows) that were
typical for one building type and construction era. It is a stock
representative, not a survey of a real building. An address or a measured
building record is optional.

The code is in `epsm_data/catalogue/catalogue.py`; the data is in
`src/epsm_data/datasets/lod2/catalogue.json`.

## What the catalogue contains

| Dimension | Values |
| --- | --- |
| Building type (`category`) | `single_family`, `multi_family`, `office`, `school` |
| Construction era | SE.01 to SE.07, by construction year ([table below](#construction-eras)) |
| Renovation state | `existing`, `standard`, `advanced` for SE.01–SE.06. SE.07 has one state, selected with `state=None`. |
| Climate zone | `SE.Zone1`, `SE.Zone2`, `SE.Zone3` |

That gives 28 archetype families, 76 physical configurations and 228
climate-zone assignments. The three climate zones reuse the same stored
constructions. Use the [climate-zone lookup](climate-zones.md) to find the zone
for a location.

*Existing* is the original construction. *Standard* and *Advanced* are
renovated fabric states. An omitted state selects `existing`.

### Construction eras

| Era | Built |
| --- | --- |
| SE.01 | up to 1960 |
| SE.02 | 1961–1975 |
| SE.03 | 1976–1985 |
| SE.04 | 1986–1995 |
| SE.05 | 1996–2005 |
| SE.06 | 2006–2021 |
| SE.07 | 2022 onwards |

`catalogue.for_year(category, year)` picks the era from the construction year. The
boundaries are in `epsm_data/catalogue/keys.py` (`ERAS`).

### Infiltration

Single-family, office and school archetypes give infiltration in air changes per hour
on the TABULA reference volume (Atemp × 2.5 m). The values are the four air-tightness
classes of the TABULA calculation method (Loga and Diefenbach, IWU 2013, Table 4):
0.4 (high leakage, n50 above 3), 0.2 (medium), 0.1 (low) and 0.05 1/h (minimal, n50 up
to 0.6). Which class an era and state gets is an EPSM assumption: existing SE.01–SE.02
are high and SE.03–SE.06 medium, standard renovation is medium, advanced is medium,
low or minimal by era, and SE.07 is minimal.

Multi-family archetypes give infiltration in L/(s m²) Atemp (0.2, 0.1, 0.05, 0.025).
These have no published source and are marked as assumptions. The two units come from
different authoring routes and have not been aligned
([#81](https://github.com/SB-Chalmers/epsm_data/issues/81)). Each archetype's
`envelope_performance` carries these references and notes.
### Where the existing window U-values come from

Every window value names its source and a `provenance.tier` in
`datasets/sources/custom_thermal.json`. For the existing (or default) state:

| Archetypes | Kind of value | Source |
| --- | --- | --- |
| Single- and multi-family SE.01–SE.05 | Published typology | TABULA original windows |
| School SE.01 | Published typology, matches the survey | TABULA original timber window (2.30), equal to the STIL2 school median |
| School SE.02, office SE.02 | Survey | STIL2 school inspections, ER 2007:11 (office uses schools as a proxy) |
| Office SE.01 | Survey, calibrated | BETSI office inspections (see [validation](validation.md#office-se01-existing-state-betsi-calibrated)) |
| Office SE.03–SE.06, school SE.03–SE.06 | Assumption (`tier: assumption`) | EPSM period tables; no published survey for these eras ([#84](https://github.com/SB-Chalmers/epsm_data/issues/84)) |
| Single- and multi-family SE.06 and SE.07 | Period profile (`tier: derived`), not yet checked against a published source | EPSM period profile, optics from current product sheets |
| Office and school SE.07 | Published typology | TABULA renovation window (0.9) |

Window optics (SHGC, VT) are derived from TABULA pane counts, Poirazis (2008) or product
sheets, whatever the source of the U-value.

## Select an archetype

```python
from epsm_data import Catalogue
from epsm_data.catalogue import ArchetypeKey

catalogue = Catalogue.load()
archetype = catalogue.for_year("multi_family", 1970, state="existing")
wall = archetype.construction_set.elements["EXT_WALL"]  # or BuildingElement.EXT_WALL
print(wall.u_value)  # W/(m² K)
print(archetype.envelope_u_values)  # every role, keyed by role name

key = ArchetypeKey("multi_family", "SE.02", "SE.Zone3", "existing")
slot = catalogue.get_slot(key)
assert slot.key.id == "multi_family:SE.02:SE.Zone3:existing"
assert slot.archetype_id == "mf_se02"
```

`Catalogue.load()` reads the bundled catalogue offline. `Catalogue.load(path)`
reads another catalogue JSON file, or a directory that contains
`catalogue.json`.

| Method | Returns |
| --- | --- |
| `ids(category=None)` | Archetype family IDs, such as `mf_se02` |
| `get(id, state=None, ventilation=None)` | An `Archetype` |
| `for_year(category, year, state=None, ventilation=None)` | The archetype for the era that contains `year` |
| `renovation_states(id)` | Available states; empty for SE.07 |
| `search(category=None, era=None, climate_zone=None, state=None)` | Matching assignments (`ArchetypeSlot`) |
| `get_slot(key)` | One assignment, by `ArchetypeKey` or a four-part string |
| `ventilation_options(id, state=None)` | The ventilation templates the archetype can use |
| `facade_assumptions(id)` | Window-to-wall ratios per orientation |
| `completeness(id, state=None)` | Whether every input is present, with paths to missing values |
| `summary()` | Counts of archetypes, configurations and slots, and any gaps |
| `sanity_report(fixture=None)` | The [sanity screens](sanity.md) |
| `check_sources(online=False, timeout=3)` | The [source cache](sources.md) check |

`ventilation` selects a ventilation template; see [profiles](profiles.md).

### Unknown building type

For a building of unknown type, select `generic`. It borrows the multi-family
archetype for the same era, state and zone, with the residential operating
profile:

```python
generic = catalogue.for_year("generic", 1970, state="standard")
donor = catalogue.get("mf_se02", state="standard")
assert generic.construction_set is donor.construction_set
assert generic.display_name == "Unknown building type — multifamily assumption"
```

The seven generic families (`generic_se01` … `generic_se07`) add no physical
records. `search(category="generic")` returns 57 assignments, and
`ids(category="generic")` lists the multi-family donor IDs. A generic slot keeps
the requested category and names its donor in `selection`. Saved archetypes and
exports keep this assumption.

## How an archetype is composed

Every archetype, from the catalogue or written by hand, uses the same immutable
hierarchy:

**Material → Layer → Component → Element / Window → ConstructionSet → Archetype**

- A **material** links to a thermal record and, where available, a carbon record.
- A **layer** gives a material its thickness in metres. Parallel materials, such
  as timber studs in insulation, carry area fractions that sum to one.
- A **component** groups ordered layers by shearing layer (`ShearingLayer`:
  Skin, Structure, Services, Space, Stuff), the parts of a building that change
  at different rates.
- An **element** is a complete assembly with a role, such as `EXT_WALL` or `ROOF`.
- A **construction set** maps each role to an element. An **archetype** selects
  a construction set and may add an operating profile, a ventilation template and
  envelope inputs.

Identical compositions share one canonical ID and one object. U-values and other
properties are calculated forward from the stored layers; nothing is fitted to a
target.

```python
slot = catalogue.get_slot("multi_family:SE.02:SE.Zone3:existing")
archetype = catalogue.get(slot.archetype_id, state=slot.state)
assert archetype.construction_set is catalogue.construction_sets[slot.construction_set_id]
```

The shared definitions are read-only mappings from ID to object:
`materials`, `windows`, `layers`, `components`, `elements` and
`construction_sets`. The linked source records are in `thermal_materials`,
`boverket_resources` and `carbon_references`.

### Layer order and boundaries

- Opaque elements list layers from outside to inside.
- An intermediate floor lists layers bottom to top, seen from the room above. Its
  matching ceiling lists them in reverse.
- A cold attic has two roles: `TOP_FLOOR`, the insulated ceiling, and `ROOF`, the
  weather shell. Construction sets with a `TOP_FLOOR` record the weather shell
  per configuration instead: `catalogue.weather_shell(archetype_id, state=...)`
  returns it as a `ROOF` element.
- Early school and office sets have both a suspended `GROUND_FLOOR` above an
  unheated basement and a concrete `BASEMENT_FLOOR` against soil.

A construction set offers roles; the building's geometry decides which ones
occur. The physical bottom of a building uses the soil role. The
[nonresidential recipe contract](../evidence/nonresidential_current_recipe_contract.md)
records the period choices for schools and offices.

Slab and buried-wall U-values describe only the material stack. Heat loss to the
ground also depends on geometry and soil, and is calculated by `epsm_core` /
`epsm_rc`.

## Saved forms

| Call | Contents |
| --- | --- |
| `catalogue.to_dict()` | Reference form (schema 2): recipes and material mappings that point to source records |
| `catalogue.resolved_dict()` | Resolved form (schema 1): the same, with thermal and carbon values expanded |

Use the reference form to save catalogue definitions. Use the resolved form for
an audit or as an explicit custom input. `Catalogue(...)` accepts either form.

A material mapping holds `epsm_material_name` (the catalogue's display name),
`kind`, `thermal_ref`, `carbon_ref` and interpretation notes. The values
themselves live in the [source cache](sources.md). `material_mappings` returns
the reference form and `material_records` the resolved one.

### How records are named

Every name is unique within its kind and says what the record is, so a list can be read
without looking up IDs. Names can be improved between releases. Store the ID, not the name.

| Record | Pattern | Example |
|---|---|---|
| Material | product, then the property that sets it apart | `EPS insulation, lambda 0.035 W/(m K)` |
| Window | type, U-value, solar and light transmittance | `Window, U 1.30 W/(m² K), solar 0.42, light 0.53` |
| Layer | material, thickness | `Facade stone wool board, 100 mm` |
| Wall, floor or roof | construction, main insulation, what a renovation added | `Solid brick wall, 380 mm, 100 mm facade insulation` |
| Construction set | building type, years, state | `Multi-family 1976–1985, existing` |

"Fitted to inspected offices" means that EPSM chose the value so that the construction
reaches the U-value inspectors found, not that the product was measured.
`tests/test_catalogue_names.py` checks these rules.

## Catalogue export for other tools

Tools that cannot import Python, such as EPSM Studio, read the catalogue from a
versioned JSON file. Each GitHub release has one attached,
`epsm_data-<version>-catalogue.json`, and you can write it yourself:

```sh
epsm-catalogue --export catalogue.json
```

From Python, `epsm_data.catalogue.export.write_catalogue_export(path, catalogue)` does
the same. It refuses to replace an existing file unless you pass `overwrite=True`
(`--overwrite` on the command line).

The file has a header and the resolved catalogue:

| Field | Meaning |
| --- | --- |
| `format`, `format_version` | `epsm-data-catalogue-export`, version 1 |
| `epsm_data_version`, `source_revision` | The release and git revision that wrote the file (`--revision`) |
| `dataset_id`, `catalogue_schema_version` | The catalogue's own identity and schema |
| `content_sha256` | Hash of the `catalogue` object, to tell whether two files hold the same content |
| `counts` | Records per section |
| `catalogue` | `materials` (opaque materials and whole-window definitions, `kind` `opaque` or `window`), `layers`, `components`, `elements`, `construction_sets`, `archetypes`, `aliases` and the pinned `thermal` and `boverket` source records |
| `renovation`, `renovation_sha256` | The [renovation catalogue](renovation-catalogue.md): measure types, quantity drivers, candidates by ID with their payloads, products and costs, renovation-only records, and the ready-made `packages` |
| `reference`, `reference_sha256` | The bundled reference datasets as shipped, by folder and file name: `profiles` (Sveby and other operating profiles, ventilation and heating-delivery templates, facade assumptions, Boverket's energy-class and Fgeo rules), `lifecycle` (service lives, end-of-life factors, cost indices, carrier scenarios) and `renovation` (the cost model and existing-equipment defaults). Each keeps its `sources`. The cost calibration is not exported |

Records keep their native IDs, so references resolve inside the file. The JSON
Schema ships with the package at `epsm_data/datasets/schemas/catalogue-export-v1.schema.json`
(`epsm_data.catalogue.export.export_schema()`). A new `format_version` comes only with a
change that consumers must handle; new optional fields can appear within a version.

EPD module values in `carbon_references`, and in renovation products derived from EPD
International data, are left empty: EPD International's terms do not
allow redistribution. The identifier tells you which EPD to read.

## Hand the archetype to Core

`catalogue.handover` exports one configuration's constructions, with the nominal
properties `epsm_core` and other adapters read. `validate_nominal_handover` checks
a bundle.

```python
from epsm_data.catalogue import validate_nominal_handover

bundle = catalogue.handover("mf_se02", state="existing")
assert validate_nominal_handover(bundle) == {"honeybee": True, "core": True}
```

For an authored or edited archetype, call `export_nominal_constructions(archetype)`
(in `catalogue/handover.py`) directly; pass `metadata=` to describe its boundaries.

The bundle carries constructions only. Geometry, ground conditions, weather and
the simulation scenario come from the building that uses it; see
[authoring](authoring.md#apply-an-archetype-to-a-building).

The [first example notebook](../examples/01_select_an_archetype.ipynb) walks
through selection and inspection.

## Use an archetype in Honeybee

`epsm_data.honeybee.to_honeybee` turns one configuration into honeybee-energy
objects that you assign to your own Honeybee rooms. It needs the optional extra:
`pip install "epsm_data[honeybee]"`.

```python
from honeybee.room import Room
from epsm_data import Catalogue
from epsm_data.honeybee import to_honeybee, ground_temperature_idf

catalogue = Catalogue.load()
export = to_honeybee(catalogue, "mf_se03", state="existing", ventilation="F")
rooms = [...]                      # your Honeybee rooms, adjacency solved
export.apply_to_rooms(rooms)       # constructions, program, ideal air, windows, airtightness, ground
parameter = export.simulation_parameter("weather.epw")
extra = ground_temperature_idf("weather.epw")   # pass as additional_string
```

| Honeybee | From the catalogue |
| --- | --- |
| ConstructionSet | `handover` constructions: external, ground and basement walls, ground floor, intermediate floor and its reverse, top floor, window |
| ProgramType | Sveby (or `standard="measured"`) people, electricity, hot water, ventilation and setpoints; office and school loads on 225 or 220 working days |
| IdealAirSystem | The ventilation template's heat recovery; no economiser; cooling off unless the profile enables it |
| Windows | `facade_assumptions` WWR on each outdoor wall by orientation |
| Infiltration | The configuration's rate per m2 Atemp, spread over the exposed envelope |
| Ground | An ISO 13370 soil layer on ground floors, with the annual mean outdoor temperature as ground temperature |

Solar shading follows EPSM: by default Sveby's occupant factor for blinds and
curtains (0.71; schools 0.65; none for multi-family) lowers the window g-value, and obstructions come from your
geometry. Use `solar_shading_factor="total"` (0.50) when the model has no
obstructions, or `None` for no shading. Other differences from EPSM's EnergyPlus model: the ground uses ISO 13370 rather than
Kiva; the office and school calendar is an EPSM assumption (weekdays without
Swedish holidays, July and the Christmas break; pass `active_dates` to change it),
and Honeybee simulates the 2017 calendar. Ideal air gives delivered heat; divide
by `export.heating_cop` for heat-pump electricity; pass `heat_pump_type` to
`to_honeybee` to get the COP for the building's pump type and era.
