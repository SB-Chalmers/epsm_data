# Using EPSM Data in a study

When EPSM completes a building from its type and age, or prices and assesses a
renovation, the values come from this package. This page shows a researcher how
to look at those values before trusting them: which archetype a building gets,
which measures and packages exist, which values are sourced and which are
assumptions, how costs are made, and which values you must supply yourself.
Each section links to the page with the details.

The code on this page runs as a test (`tests/test_using_data_doc.py`). It needs
nothing beyond this package.

## 1. Which archetype will my building get?

```python
from epsm_data import Catalogue

catalogue = Catalogue.load()
print(catalogue.dimensions["eras"])  # construction eras and their years

archetype = catalogue.for_year("multi_family", 1968, state="existing")
print(archetype)
for role, u_value in sorted(archetype.envelope_u_values.items()):
    print(f"{role:28} {u_value:5.2f} W/(m² K)")
```

The catalogue covers four building types (`single_family`, `multi_family`,
`office`, `school`), seven construction eras (SE.01 up to 1960 to SE.07 from
2022), three climate zones and three renovation states:

- **existing**: the original construction of the era;
- **standard**: a typical renovation;
- **advanced**: a deep renovation.

`for_year` picks the archetype for a type and construction year. The same
archetype is used in every climate zone unless the catalogue assigns another.
To see every assignment:

```python
slots = catalogue.search(category="multi_family", climate_zone="SE.Zone3",
                         state="existing")
for slot in slots:
    print(slot.key.era, slot.archetype_id, "complete" if not slot.missing_values
          else slot.missing_values)
print(catalogue.completeness(archetype.archetype_id, state="existing"))
```

See [Catalogue](catalogue.md) for how archetypes are composed and handed to Core.

## 2. Which measures and packages exist?

```python
from epsm_data import RenovationCatalogue

renovations = RenovationCatalogue.load(catalogue)
for package in renovations.packages:
    print(package)

for candidate in renovations.filter("insulate_roof"):
    print(candidate.candidate_id, "-", candidate.name)
```

A renovation candidate is one measure, such as 150 mm of stone-wool roof boards,
with what it adds to the building, its service life, products and cost. The four
ready-made packages (`envelope`, `windows_ftx`, `deep` and `heat_pump`) are
what `epsm.RenovationPackage.standard(...)` uses. Look at one candidate in full:

```python
wall = renovations.get("insulate_wall.stone_wool_100")
print(wall.name, wall.service_life_years, "years")
print(wall.notes[0])
print(wall.cost.items[0].source)
```

See [Renovation catalogue](renovation-catalogue.md) for every measure type and
the contract with Core and LCA.

## 3. Sourced or assumed?

Every value in this package names a source or says that it is an EPSM
assumption. That is how you find the values to check, or to replace with your
own.

```python
heat_pump = renovations.get("install_heat_pump.air_water")
ftx = renovations.get("upgrade_ventilation.ftx_080")
print(heat_pump.notes[0])  # Sourced: Danish Energy Agency technology data ...
print(ftx.notes[0])        # ... EPSM assumption: no public table found ...

facade = catalogue.facade_assumptions(archetype.archetype_id)
print(facade["default_wwr"], facade["basis"][:80])
```

Where the values come from:

| Values | Source |
| --- | --- |
| Constructions and U-values | Published typologies (TABULA) and stock surveys (BETSI, STIL2). Each window value names its source and a provenance tier |
| Window shares | TABULA reference geometry. The split by orientation is an assumption and says so |
| Operating profiles | Sveby 2.0 by default. Measured stock values are an option (see [Opt-ins](#6-opt-ins)) |
| Service lives | BBSR (2017) for the envelope and Danish Energy Agency technology data for heat generators. Ventilation, sealing, PV and basement insulation are assumptions |
| Material climate data | Boverket's climate database, or an EPD you fetch yourself (see [EPD values](#5-epd-values-you-supply)) |
| Climate factors and prices by year | Boverket, Energiföretagen, Energimyndigheten scenarios, SCB and Nils Holgersson ([lifecycle inputs](lifecycle-inputs.md)) |

The catalogue is tested against measured heating, but never fitted to single
buildings. See [Validation](validation.md) for the test and its targets.

## 4. Costs

Each candidate carries a cost estimate. Where a public example cost exists (the
BeBo cost table for multi-family buildings), that is used. Data's cost-centre
model prices every candidate from quantities, labour hours and price factors, so
a study is never left without a modelled cost:

```python
from epsm_data.renovation import load_cost_model

model = load_cost_model()
estimate = model.estimate(renovations.get("insulate_roof.roof_stone_wool_board_150"))
print(model.price_year, model.currency, sum(item.rate for item in estimate.items))

uncalibrated = sorted(name for name, k in model.k_work.items() if k == 1.0)
print(f"{len(uncalibrated)} of {len(model.k_work)} work types uncalibrated")
```

**The cost model is not yet calibrated.** Its labour rate comes from SCB pay
statistics. Most material prices, hours and plant are rounded assumptions,
marked `assumed` factor by factor (`model.factors[...].status`). Each work type
has a calibration factor `k_work`, which stays 1.0 until a holder of a licensed
price book (Wikells Sektionsdata) fits it. The fitting script stores only the
rounded factors, never licensed prices. Until then, use costs to compare
packages, not as quotes. To use your own prices, pass an overlay file. See
[Renovation catalogue: costs](renovation-catalogue.md#cost-centre-model) and
[Using your own prices](renovation-catalogue.md#using-your-own-prices).

## 5. EPD values you supply

EPD International's terms do not allow EPD values to be redistributed, so a few
materials ship with only the EPD's identifier and where to read the value:

```python
print(catalogue.unresolved_epds)
```

Two EPD-based references have a public fallback, so results are complete before
you fetch anything:

- Loose glass wool uses Boverket's generic record for glass wool blown onto an
  attic floor.
- The low-flow fitting set uses CO2data's generic faucets.

While a fallback is in use, its reference says "fallback" in its name, method and
first note. The rock-fines fill has no fallback. It is existing fill that stays
in place, so it does not affect a renovation's climate impact.

A factor that is still unknown is `None`, never zero. The life-cycle modules that
need it stay incomplete in the results, and the rows name the missing factor. To
replace the fallbacks with the EPD values, fetch them on your own machine from EPD
International's public data, or type them in from the EPD. This needs a network
connection, so it is not run here:

```text
epsm-catalogue --epd                      # list them, with links and where to read
epsm-catalogue --epd-fetch all            # fetch the values; nothing is uploaded
epsm-catalogue --epd-set EPD-IES-0005222:003 A1A3=<value from the EPD>
```

Check a fetched value against the EPD's PDF. See
[Sources: EPD values](sources.md#epd-values-are-entered-on-your-machine).

## 6. Opt-ins

Some choices are not on by default, because they have not passed the cohort test
or because they change results for existing studies.

**Measured office internal gains.** This replaces Sveby's business electricity
with a measured stock value (57.1 instead of 50 kWh/m² a year, from the STIL
office survey). It has not passed the cohort test, and the profile says so:

```python
from epsm_data.profiles import select_operating_profile

office = select_operating_profile("office", internal_gains="measured")
print(office.values["use"]["business_electricity_kwh_m2_year"])
print(office.values["measured_internal_gains"]["status"])  # not_cohort_tested
```

**Stacked zoning for mixed-use buildings.** This belongs to EPSM's record route,
not to this package. A building with shops below and flats above gets one zone
per storey band, each with its own operating profile, in place of one blended
profile. Turn it on with `ModelPolicy(zoning="stacked")` in
`epsm.record_assembly`. See the EPSM
[record route](https://github.com/SB-Chalmers/epsm/blob/dev/docs/guide.md#buildings-from-database-records-record-route).

## Where next

- [EPSM tutorial](https://github.com/SB-Chalmers/epsm/blob/dev/docs/tutorial.md):
  these values in a full study.
- [How the results were checked](https://github.com/SB-Chalmers/epsm/blob/dev/docs/validation.md):
  the evidence behind archetypes, costs and engines.
- [Profiles](profiles.md), [Authoring](authoring.md) and
  [Reduced-order models](reduced-order.md): change or extend the values.
