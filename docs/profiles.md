# Operating profiles and system templates

*Abbreviations are explained in the [glossary](glossary.md).*

An archetype describes the building fabric. How the building is used and
ventilated comes from two further inputs:

- an **operating profile**: occupancy, setpoints, gains, hot water and
  ventilation rates;
- a **system template**: the ventilation system and heat recovery, plus window
  areas per facade.

Both are immutable, read offline from `src/epsm_data/datasets/profiles/`, and
can be reused across archetypes. The code is in `epsm_data/profiles.py`
and `epsm_data/templates.py`.

## Normal use (Sveby)

```python
from epsm_data.profiles import available_operating_profiles, select_operating_profile

profiles = available_operating_profiles()
profile = select_operating_profile("multi_family")
assert profile.values["use"]["dhw_kwh_m2_year"] == 21
print(profile.values["requirements"])
```

`select_operating_profile(building_type, standard="sveby", version=None, era=None)`
supports `single_family`, `multi_family`, `office`, `school` and `preschool`.

| Use | Source |
| --- | --- |
| Single- and multi-family | Sveby *Brukarindata bostadshus* 2.0, 2024 (single-family uses the residential values, as the source allows) |
| Office | Sveby *Brukarindata kontor* 1.0, 2012 |
| School | Sveby *Brukarindata undervisning* 1.0, 2016, table 2.2 |
| Preschool | Sveby *Brukarindata undervisning* 1.0, 2016, table 2.1 |

Sveby intensities are per m² **Atemp**, the heated floor area. Office, school and preschool
schedules need a calendar with active dates; a representative study calendar is
fine. Core expands the schedules and applies the values to the building.

`load_operating_profile(name)` loads a profile by name. `generic_other` is a
screening assumption for a use the catalogue does not cover.
`load_standard_record(name)` returns the underlying source data as plain JSON.

## Measured stock use

Sveby describes normal use. Existing Swedish buildings run warmer and ventilate
more than that. `standard="measured"` returns the Sveby profile with measured
stock values substituted. Use it to compare simulations of existing buildings
with measured energy; use Sveby for compliance-style calculations.

```python
measured = select_operating_profile("multi_family", standard="measured", era="SE.03")
assert measured.values["use"]["heating_setpoint_c"] == 22.5
```

| Use | Input | Sveby | Measured | Source |
| --- | --- | --- | --- | --- |
| Multi-family | Heating setpoint | 21 °C | 22.2–23.0 °C by era | BETSI (Boverket 2010) table 3.6 |
| Multi-family | Self-draught total air change | 0.5 ACH + infiltration | 0.39 ACH in total | BETSI section 4.2.2 |
| Office | Ventilation flow and hours | 1.3 L/(s m²), 07–19 | 1.6 L/(s m²), 06–20 | Sveby kontor 1.0, named operator examples |

Each value passed the cohort test in [validation](validation.md) on a
calibration and a hold-out sample. The housing values are measured stock surveys.
The office values are named operator examples in Sveby kontor 1.0 (p. 12), not a
survey: Brostaden's 1.6 L/(s m²) and Skanska's 06–20. SE.06 and SE.07 postdate BETSI and use its
newest class (1996–2005).

The self-draught value already includes envelope infiltration. It is stored in
`values["measured_use"]["ventilation"]["S"]`. The consumer sets natural
ventilation to this total minus the building's infiltration, with a floor of
0.05 ACH. Single-family houses have no measured value and return the
Sveby profile with a note.

### Schools and preschools: when the building is used

No measured operating value was found for schools. `standard="measured"` keeps Sveby's
yearly electricity, body heat and hot water, and describes *when* the building is used.
**These are EPSM assumptions, not survey values**, and Sveby normal use is unchanged:

| Input | Normal use (Sveby) | Measured use |
| --- | --- | --- |
| Heating setpoint | 22 °C all year | The same |
| Days in use | 220 (school), 235 (preschool) | A typical Swedish calendar, `school_days(year)` |
| People, lighting, equipment | On or off | Build up in the morning and taper off in the afternoon |
| Electricity at night and on closed days | None | Lighting 20 % and equipment 37 % of the daytime value |
| Ventilation | School 07-17, preschool 06-18 | 06-18 on days in use |

The references and the reasoning are in `load_standard_record("school_day_v1")`.
The heating stays on unless you lower it, because schools differ in this and no survey
was found that says how many do. `night_setpoint_c` is the setpoint at night (from 17:00
or 18:00 to 05:00) and `closed_setpoint_c` the one on weekends and other closed days,
with normal use too. 18 °C is a reasonable value; examples from schools give 14 to 19 °C:

```python
from epsm_data.swedish_calendar import school_days

school = select_operating_profile(
    "school", standard="measured", night_setpoint_c=18, closed_setpoint_c=18
)
assert school.values["use"]["closed_setpoint_c"] == 18
print(school.notes[-1])

days = school_days(2023, sports_week=7)   # Gothenburg's sports break
assert len(days) == 179
```

`school_days` closes a school on weekends and public holidays, and over Christmas, the
sports week, the week after Easter, week 44 and the summer. Each municipality sets its
own breaks, so use the building's own dates where they are known.

### Measured internal gains (opt-in)

`internal_gains="measured"` replaces the business electricity, which sets the
equipment gains, with a measured stock value. It is separate from `standard`, so it
works with Sveby or measured use:

```python
office = select_operating_profile("office", internal_gains="measured")
assert office.values["use"]["business_electricity_kwh_m2_year"] == 57.1
```

| Use | Input | Sveby | Measured | Source |
| --- | --- | --- | --- | --- |
| Office | Business electricity | 50 kWh/m² | 57.1 kWh/m² | STIL office survey (Persson 2006), as given in Boverket (2007) table 8 |

Unlike the values above, this one has **not** passed the cohort test; the profile
records `status: "not_cohort_tested"` under `values["measured_internal_gains"]`. The
share available as heat stays Sveby's 70 %. Housing and schools keep their Sveby value
with a note: the apartment metering study's tables disagree, so no value is adopted.

## Hot water for energy declarations (BEN)

```python
from epsm_data.profiles import select_dhw_profile

ben = select_dhw_profile("multi_family", purpose="epc_normal_use")
assert ben.values["dhw_kwh_m2_year"] == 25
assert ben.values["area_basis"] == "Atemp"
```

This is the useful hot-water heat in BEN (BFS 2016:12, amended by BFS 2017:6),
before production losses and excluding circulation and storage losses. It
supports `single_family`, `multi_family`, `office`, `school` and
`non_residential`. `purpose` must be given. It does not change the Sveby profile.

## Heat that an EPC includes

```python
from epsm_data.profiles import select_epc_comparison_terms

terms = select_epc_comparison_terms("multi_family", municipality_code="1485")
assert round(terms.values["window_airing_kwh_m2_year"], 2) == 3.6
assert round(terms.values["hot_water_circulation_kwh_m2_year"], 2) == 8.33
```

Measured EPC heating includes energy that a simulation does not. These terms are
kWh/m² Atemp per year of heat, before the heating system's efficiency or COP:

| Use | Window airing | Hot-water circulation |
| --- | --- | --- |
| Housing | 4 × Fgeo (Sveby bostadshus 2.0, p. 9; BFS 2026:9 Tabell 1) | BEN hot water × (1/0.75 − 1) (BEN 3 kap. 3 §) |
| School | 4, no Fgeo (Sveby undervisning 1.0, chapter 6) | None: to be measured |
| Office | 0, negligible (Sveby kontor 1.0, p. 13) | None: no default |

Housing needs `municipality_code`. These are definitions: which types a
comparison applies them to is its own decision, see [validation](validation.md).

## Energy performance number and energy class

```python
from epsm_data.profiles import energy_class, energy_performance_number

etal = energy_performance_number({"district_heating": 12000, "electricity": 2000}, 120)
assert etal == 100.0
result = energy_class(etal, "multi_family", municipality_code="1480")
assert result.letter == "D" and result.fgeo == 0.9
```

The rules in force from 1 October 2026. The energy performance number
(energiprestandatal, Etal) weights a normal year's delivered energy per carrier
and divides by Atemp (BFS 2026:9, 1 kap. 7–9 §§, bilaga 1 tabell 1):

| Carrier | Weighting factor |
| --- | --- |
| `electricity` | 1.8 |
| `district_heating` | 0.7 |
| `district_cooling` | 0.6 |
| `renewable_fuel` | 0.6 |
| `fossil_fuel` | 1.8 |

Etal covers heating, comfort cooling, hot tap water, ventilation and fixed
lighting in common areas. Energy from sun, wind or ambient heat produced on site
is not counted. The function only weights the figures it is given: say which
uses they cover where you report the result.

`energy_class` reads the class from the limits in BFS 2026:10, bilaga 1. The
highest Etal for each class A to F is a + b·Fgeo, with a and b per building
category, and G is above F. Categories are `small_house` (which needs `atemp_m2`
for its band: under 90, 90 to 130, from 130 m²), `multi_family`, `office`,
`education`, `hospital`, `hotel_and_restaurant`, `sports`,
`retail_and_culture` and `other`. Fgeo is the municipality's value in BFS
2026:9. The result keeps the limits it used and the source. Class A0 is for
zero-emission buildings and is not decided by Etal, so it is never returned.

## Heat-pump delivery

```python
from epsm_data.templates import heating_delivery_template

template = heating_delivery_template("heat_pump")
```

An `HVACTemplate` with the Swedish field-average seasonal COP of 2.75 (field SPF
2.7–2.9, Haglund Stignor et al. 2015). Pass the building's pump type, read from
its EPC heat-pump electricity split, for a type-specific value:

```python
heating_delivery_template("heat_pump", heat_pump_type="exhaust_air", era="SE.04")  # COP 2.4
```

| Pump type | Seasonal COP | Evidence |
| --- | --- | --- |
| `ground` | 2.75 | Swedish field SPF 2.7–2.9 (Haglund Stignor et al. 2015) |
| `exhaust_air` | 2.4 before 2006, 2.75 from 2006, 3.0 in SE.07 | Energimyndigheten 2013 test: 2.2–2.6 with radiators, 2.4–3.0 with floor heating; SE.07 takes the top of the range (current units rated SCOP 4.5 at 35 °C) |
| `air_water` | 2.4 | Nordic field SPF 1.2–4.3, lab-derived 1.8–3.2 (TemaNord 2019:502) |
| `air_air` | 2.0 | Field SPFH4 1.8–2.1 (TemaNord 2019:504) |

These are sourced values, supported on unseen single-family houses (see
[validation](validation.md)). A modern 3.9 for new ground-source houses was tested and
rejected. Exhaust air without an era falls back to the field average.

## Custom profiles

`OperatingProfile(profile_id, values, source_references=(), notes=())` freezes
JSON-compatible values. For a custom Core handover, place partial `use`,
`airflow` and `facade` inputs under `values["building_assumptions"]`.
`HVACTemplate` carries system inputs the same way. `to_dict()`, `from_dict()` and
`with_changes()` work as on the other classes.

## Ventilation templates

Any archetype can use any ventilation system. Pass the building's observed
system, for example its energy-declaration (EPC) ventilation type; without it,
the era default below applies.

```python
archetype = catalogue.for_year("multi_family", 1970, state="existing", ventilation="FTX")
archetype.hvac_template          # epsm.ventilation.FTX_075
catalogue.ventilation_options("mf_se02", state="existing")
```

| Code | Template | Airflow |
| --- | --- | --- |
| S | `epsm.ventilation.S` | Self-draught (natural), 0.5 ACH (BBR 0.35 L/(s m²) at 2.5 m ceiling height), no fans |
| F | `epsm.ventilation.F` | Mechanical exhaust, profile flow, no heat recovery |
| FT | `epsm.ventilation.FT` | Mechanical supply and exhaust, profile flow, no heat recovery |
| FTX | `epsm.ventilation.FTX_060` / `_075` / `_080` | Supply and exhaust with heat recovery efficiency 0.60 / 0.75 / 0.80 |

The template covers airflow only. Airflow inputs are merged in the order
operating profile → template → envelope, so the profile keeps its occupied
ventilation rates and `EnvelopePerformance` keeps infiltration.

**Self-draught exchange.** The quantity behind the S template is the BBR minimum
outdoor-air flow, 0.35 L/(s m²) Atemp. The 0.5 ACH in the template is that flow at a
2.5 m room height. A consumer that knows the building's own conditioned volume may
apply the per-area flow on that volume, and it then gets a different ACH: a building
with 4 m of conditioned volume per m² Atemp gets about 0.32 ACH, and an occupancy
timetable lowers the annual mean further. Neither is a change to the catalogue value.

**Observed system.** S, F and FT are used as observed. An observed FTX gets
recovery 0.75 before 1976 (it must be a retrofit), 0.60 in 1976–2005, 0.75 in
2006–2021 and an in-use 0.60 from 2022 (SE.07), for every building type. An exhaust-air heat pump counts as F; the heat
pump is a heating-system input.

**Era default**, used only when the system is unknown:

| Era | Single-family | Multi-family | Office | School |
| --- | --- | --- | --- | --- |
| SE.01 | S | S | S | S |
| SE.02 | S | F | FT | F |
| SE.03 | F | F | FT | FT |
| SE.04 | F | F | FTX 0.60 | FTX 0.60 |
| SE.05 | F | F | FTX 0.60 | FTX 0.60 |
| SE.06 | FTX 0.75 | FTX 0.75 | FTX 0.75 | FTX 0.75 |
| SE.07 | FTX 0.60 | FTX 0.60 | FTX 0.60 | FTX 0.60 |

SE.07 uses 0.60, the recovery measured in use, rather than the rated 0.80 of new
units; the sources are in the `se07_note` of `ventilation_templates.json`.
The Standard renovation keeps the existing system. Advanced installs FTX 0.80.
The residential era defaults up to 2005 follow BETSI, Boverket's inspection of a
representative stock sample in 2007-2008 (*Energi i bebyggelsen*, 2010): self-draught
dominates in houses built before 1976 and in just under half of multi-family buildings
built before 1961; later residential buildings almost all have mechanical exhaust, and FTX
serves about 15 % of multi-family floor area. Each era gets its most common type, so some
buildings have another system. The premises defaults and the residential FTX default
from 2006 are EPSM assumptions: BETSI published no shares for premises and its sample
ends in 2005.

Recovery values: the rated 0.80 of new units and the SE.07 in-use 0.60 have cited
sources. 0.75 matches the EU minimum rated efficiency of 73 % for non-residential heat
recovery units sold from 2018 (67 % from 2016, Regulation (EU) No 1253/2014); for
2006-2015 units it is an assumption. 0.60 for units before 2006, and the recovery given to
an observed FTX before 2022, are assumptions: no public source gives in-use recovery by
installation period. A check against the ventilation types in the energy-declaration
register needs the register data (lab machine). The rules are in
`datasets/profiles/ventilation_templates.json`.

### Fan power

`ventilation_fan_power(system, year=None)` gives the specific fan power (SFP) of a
mechanical system in W per l/s, which equals kW per m³/s, with its source.

| Fans installed | F | FT | FTX | Source |
| --- | --- | --- | --- | --- |
| Before 2021, or unknown | 0.6 | 1.5 | 2.0 | BBR 2008, section 9:6, general advice |
| From 2021 | 0.5 | 1.1 | 1.5 | BBR 29 (BFS 2011:6 as amended through BFS 2020:4), section 9:6, general advice |

Boverket's advice gives the fan power a new system should not exceed at its design
airflow. EPSM uses that ceiling as the system's fan power when no measured value is
known. This is an assumption: measured SFP can be higher or lower, and fans installed
before 2006 predate the advice. Self-draught has no fans. The ventilation renovation
measures carry the current values (FTX 1.5, F 0.5) in their payload.

## Window-to-wall ratios

`catalogue.facade_assumptions(archetype_id)` returns a default window-to-wall
ratio (window area ÷ gross facade area) and one per orientation. A facade
belongs to the sector its outward normal faces: N 315–45°, E 45–135°,
S 135–225°, W 225–315°.

| Type | Default | N | E | S | W | Basis |
| --- | --- | --- | --- | --- | --- | --- |
| Single-family | 0.18 | 0.12 | 0.17 | 0.26 | 0.17 | TABULA SE reference house; split assumed |
| Multi-family | 0.24 | 0.22 | 0.23 | 0.28 | 0.23 | TABULA SE reference block; split assumed |
| Office | 0.30 | 0.30 | 0.30 | 0.30 | 0.30 | EPSM assumption |
| School | 0.25 | 0.25 | 0.25 | 0.25 | 0.25 | EPSM assumption |

The four orientation values average to the default, so a model can use either.
Only the single- and multi-family defaults have a source. No Swedish stock study of
office or school window ratios was found, so those are EPSM assumptions, and the
split by orientation is an assumption for every type (`orientation_tier`). Use
measured openings, or the default on every side, where this matters
([#83](https://github.com/SB-Chalmers/epsm_data/issues/83)).
Ratios are the same for every era and state. The values are in
`datasets/profiles/facade_assumptions.json`.

The [operation and systems notebook](../examples/02_operation_and_systems.ipynb)
shows these selections.
