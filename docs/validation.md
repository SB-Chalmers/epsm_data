# Measured-data validation

*Abbreviations are explained in the [glossary](glossary.md).*

The catalogue does not try to explain every building. It succeeds when a building
that matches a cohort (type and construction era) can be simulated with that
cohort's three renovation states, and the plausible range they span contains the
building's measured heating.

This page defines the contract and says briefly how the catalogue was calibrated
against it. Study samples, runs and results are kept outside this package.

## One building, one year

1. **Inputs from the building:** footprint, height and storeys (geometry), heated
   area (Atemp), building type, construction year, heating carrier, and the measured
   space heating for one year with that year's weather.
2. **Inputs from the catalogue only:** fabric for each state, the ventilation
   template for the ventilation type in the building's energy performance
   certificate (EPC; the era default if unknown), the facade window-to-wall
   ratios, the operating profile and infiltration. Nothing is tuned per building.
3. **Simulate three times:** Existing, Standard and Advanced. SE.07 has one state.
4. **Compare like with like:** `r = modelled / measured` delivered heating for each
   state, where *modelled* is the simulated space heating plus the accounting terms
   below, divided by the heating system's efficiency or seasonal COP.

**Accounting terms.** An EPC's measured heating includes energy the building model
does not simulate. These terms describe the measurement, not the building, so they
belong to the comparison and never to the catalogue:

| Term | Value | Source | Applied to |
| --- | --- | --- | --- |
| Window airing | 4 kWh/m² Atemp per year × the municipality's Fgeo (geographic adjustment factor) | Sveby *Brukarindata bostadshus* 2.0, ch. 5; BFS 2026:9 | multifamily |
| Hot-water circulation losses | BEN normal hot water × (1/0.75 − 1), no internal gain | BEN (BFS 2016:12), 3 § | multifamily |

A term is applied to a building type only when its source defines it for that type
and the cohort test below accepts it. Single-family airing and office circulation
were tested and not accepted.
`select_epc_comparison_terms(building_type, municipality_code=...)` gives every
sourced value; the column above records which ones the comparison applies.

The building is

- **covered** when its measured heating lies between the Advanced and Existing
  results (the catalogue range brackets reality), and
- **matched** when at least one state has `|r − 1| ≤ 0.20`.

**Why ±20 %.** The band is a working choice, not a value taken from a standard or
another study. It is meant to be wide enough for the uncertainty of one year of
measured EPC heating (occupant behaviour, a single year's weather, metering and
allocation in the certificate) and narrow enough to tell the states apart. Two things
follow:

- The match rate depends strongly on the band. A narrower band gives a much lower match
  rate, and most cohorts would fall below the target. Report the band with any match
  rate, and compare match rates only at the same band.
- Matching one of three states is a looser test than predicting a single state. A
  building between two states can match either, so part of the match rate would
  happen by chance. Judge a cohort's match rate against chance (measured values
  shuffled within the cohort), not against zero.

The figures behind these statements are on
[#89](https://github.com/SB-Chalmers/epsm_data/issues/89), not on this page.

### Area basis and per-m² reporting

The measured side is normalised by the EPC's heated area (Atemp). The modelled side
has its own area: the load reference area of the simulated geometry, which is often
larger than Atemp when the geometry is built from footprint, height and storeys
(SB-Chalmers/epsm#57). A ratio of totals then mixes a model error with an area error.
So, for every building:

- Report the **area ratio** `a = Atemp (EPC) / A_model`, where `A_model` is the model's
  load reference area.
- Report **heating per m²** on both sides: measured kWh / Atemp and modelled kWh /
  A_model. It is a required diagnostic next to `r`.
- Compute `r` on totals only when the model is reconciled to Atemp (its load reference
  area is set to the EPC Atemp, so `a = 1`). Otherwise compute `r` from the two per-m²
  values, and say which basis was used.
- Flag a building whose `a` lies outside 0.75–1.25 (the screen used by epsm's building
  receipt). Report it, but don't drop it from the cohort without saying so.

Any reference the score is compared with, such as an oracle that picks the best state
per building or a ceiling on the achievable match rate, must be computed on the same
area basis as the model score.

## One cohort

Report per type × era, with at least 10 buildings and preferably 20. Each end of the
range is tested on its own, so a failure names the state that needs work:

| Measure | Meaning | Target |
| --- | --- | --- |
| Above Existing | Share measured above the Existing state | ≤ 15 % |
| Below Advanced | Share measured below the Advanced state (SE.01–SE.06) | ≤ 15 % |
| Match rate | Share of buildings matched, at ±20 % | ≥ 50 % (a working target, see above) |
| Coverage rate | Share of buildings covered | Reported (the two tolerances imply ≥ 70 %) |
| Existing-state median `r` | Bias of the original-construction state | Reported |
| Selected state | Which state matched, per building | Reported |
| Area ratio `a` | Median and the share outside 0.75–1.25 | Reported |
| Heating per m² | Median measured and modelled kWh/m², each on its own area | Reported |

SE.07 has a single state, which spans no range. It is judged on match, on the share
measured above that state, and on its stock placement; it has no bottom target.

**Stock placement.** Against every eligible measured EPC in the cohort (district
heating, where delivered heat is measured directly), Existing should sit near the
85th percentile of heating per m² Atemp and Advanced near the 15th. Advanced is a
deep-renovation scenario and may sit below the 15th percentile; that is reported,
not corrected.

## Changing the catalogue

A cohort result changes the catalogue only when it fails systematically and a
sourced reason explains why (for example a TABULA value, a period building rule, a
measured stock survey or a product declaration). A change is accepted only if, on
both a calibration sample and a disjoint, seeded hold-out sample:

- the summed shortfall against the three cohort targets falls for the building type;
- the share above Existing does not rise and the match rate does not fall;
- no cohort gets materially worse (its shortfall rising by more than two buildings in
  twenty);
- the value stays inside its sourced range, and is applied per building type or as a
  sourced era trend, never per cohort.

Some later changes did not go through this two-sample rule. They are sourced defaults,
and a few apply to a single cohort. The table under
[How the catalogue was calibrated](#how-the-catalogue-was-calibrated) gives the status of
each one, so the exceptions are visible.

Fabric (U-values, constructions, glazing) is not fitted to measured heating: annual
heating cannot separate transmission from infiltration, recovery, setpoint and
unmodelled losses, and a fitted U-value would overstate renovation savings.

## What validation is not

- **Not calibration.** No catalogue parameter is adjusted to fit individual
  buildings. Renovation state, hidden retrofits, airtightness and ventilation
  performance are unknown, which is why three states are compared.
- **Not a ground model check.** Ground heat transfer is computed by `epsm_core` /
  `epsm_rc` from the nominal floor assemblies.
- **Not a gate on individual buildings.**

Inside this package, the main fabric check is agreement with TABULA (walls,
thermal top and windows within ±20 %); see [sanity checks](sanity.md).

## Reference buildings

Before cohorts are run, a single well-documented building (known geometry and a
measured annual or heating-season space-heating value) should pass the same
three-state test. No such building is available: the school in
`evidence/fridhemsskolan_2017_school.md` has one district-heating meter for nine
buildings, including hot water, and its geometry gives areas only.

## How the catalogue was calibrated

The catalogue was compared with measured EPC heating on two disjoint, seeded samples of
buildings (calibration and hold-out). Only operating and accounting inputs that have a
sourced range were changed, each per building type, and each only when it passed the rule
above on both samples:

- multi-family: measured indoor temperature by era and the measured self-draught air
  change (BETSI);
- offices: ventilation flow and hours (Sveby kontor operator examples) and the TABULA
  thermal-bridge allowance;
- heat pumps: the Swedish field-average seasonal COP of 2.75;
- EPC comparison terms: window airing and hot-water circulation for multi-family.

Single-family houses and schools keep Sveby normal use, because no measured input passed
for them. What remains between the catalogue and measured heating is mostly
building-specific (use, renovation history, operation) and cannot be closed by archetype
values. The `measured` operating standard selects the measured values; Sveby normal use
stays the default.

### Status of each adopted value

| Value | Applies to | Source | Status |
| --- | --- | --- | --- |
| Indoor temperature by era; self-draught air change | Multi-family, `measured` standard | BETSI | Passed the two-sample rule |
| Ventilation flow and hours; thermal-bridge allowance | Offices, `measured` standard | Sveby kontor operator examples; TABULA | Passed the two-sample rule |
| Heat-pump seasonal COP 2.75 | Heat pumps of unknown type | Swedish field measurements | Passed the two-sample rule |
| Window airing; hot-water circulation | Multi-family EPC comparison | Sveby; BEN | Passed the two-sample rule |
| Seasonal COP by pump type | Heat pumps with a known EPC pump type | Energimyndigheten 2013; TemaNord 2019:502 and 2019:504 | Sourced values. Did not pass the two-sample rule; supported by a later test on unseen single-family houses |
| Exhaust-air COP 3.0 | SE.07 only | Top of the Energimyndigheten 2013 floor-heating range | Sourced default for one era |
| FTX in-use recovery 0.60 | SE.07, every building type | Field studies of heat recovery in use | Sourced default. Checked on the available SE.07 buildings only, with none held out |
| STIL2 "as found" wall and window U-values | School SE.01 and SE.02, existing state | ER 2007:11 inspections | Measured survey values, not fitted |
| STIL2 school values as a proxy | Office SE.02, existing state | ER 2007:11 inspections of schools | Sourced default; no office survey with U-values for this era |
| BETSI office wall, window and attic floor U-values | Office SE.01, existing state | Boverket BETSI inspections of offices (2010) | Calibrated: chosen after seeing this cohort's result, not tested on unused buildings |

The sections below explain each value that did not pass the two-sample rule.

### Heat-pump COP by pump type

The seasonal COP follows the EPC's pump type: ground 2.75, exhaust air 2.4 before 2006
(radiators) and 2.75 from 2006 (floor heating), air–water 2.4, air–air 2.0. Exhaust-air
pumps in SE.07 use 3.0, the top of the Energimyndigheten 2013 floor-heating range
(2.4–3.0); current inverter units are rated well above that generation. Without a pump
type, the field average of 2.75 applies. See [profiles](profiles.md#heat-pump-delivery).

### SE.07 heat recovery in use

SE.07 (2022 onwards) uses an in-use FTX heat recovery of 0.60 for every building type, as
the era default and for an observed FTX. New units are rated at about 0.80, but field
studies find lower recovery in use because of leakage, defrost and imbalance. The sources
are in the `se07_note` of `ventilation_templates.json`. Advanced renovation still installs
FTX 0.80. SE.07 is recent, so no buildings could be held out to confirm the value; it is a
sourced default, not a validated one.

### School existing state (STIL2)

School SE.01 (to 1960) and SE.02 (1961–1975) use a measured "as found" existing state for
the external wall and the windows. The values are the medians of Energimyndigheten's STIL2
inspections of schools in 2006 (ER 2007:11, Bilaga 4). For each school, the inspectors gave
wall, roof and window U-values with the build year and the envelope measures carried out:

| Era | Schools | Wall U | Window U | Roof U | Original existing |
| --- | ---: | ---: | ---: | ---: | --- |
| SE.01 | 43 | 0.70 (IQR 0.65–0.82) | 2.3 | 0.45 | wall 1.19, window 2.8, roof 0.46 |
| SE.02 | 29 | 0.40 | 1.9 | 0.30 | wall 0.48, window 2.7, roof 0.30 |

- Few of these schools had been renovated: added wall insulation in 3 of the 43 older
  schools, and replaced windows in 6. The original 380 mm brick recipe therefore understates
  real school walls; the difference is not a renovation.
- The roof agrees with STIL2 and is unchanged. STIL2 has no airtightness or ground data, so
  those stay as they were.
- Each wall keeps its layers, mass and heat capacity. One layer carries an equivalent
  conductivity that gives the STIL2 U: the masonry in SE.01, and the wool share of the stud
  layer in SE.02. The SE.01 window reuses the TABULA original timber window (U 2.30). Both
  windows keep period two-pane optics. Standard and advanced are unchanged.
- These are values from a measured stock survey. They were not fitted to measured heating.

### Office SE.01 existing state (BETSI, calibrated)

Office SE.01 (to 1960) uses the envelope that Boverket's BETSI survey found in the
inspected office stock (*Energi i bebyggelsen – tekniska egenskaper och beräkningar*,
Boverket 2010, sections 2.3.3 to 2.3.5). It replaces the STIL2 school proxy used before.

- External wall 0.52 W/(m² K) (was 0.70): the 510 mm brick layer gets an equivalent
  conductivity of 0.297, with mass and heat capacity unchanged.
- Window 2.2 W/(m² K) (was 2.3). The office existing optics are kept (SHGC 0.486, VT 0.510).
- Attic floor 0.26 W/(m² K) (was 0.48): 73 mm of loose stone wool on the joists stands for
  insulation added since construction. The standard and advanced renovations add their
  insulation on top of it, so their attic floor is 0.135 and 0.091 (were 0.176 and 0.108).
  The original wood shavings stay unchanged in every state, as the retained-stock carbon
  rule requires.
- Roof, ground, airtightness and the standard and advanced walls and windows are unchanged.

**This state is calibrated, not validated.** The values were adopted after seeing this
cohort's result against measured EPC heating, and no unused office SE.01 buildings exist
to test them on. With them the cohort moves from weak to passing at ±20 %, and two random
halves of the cohort agree. The figures are on
[#89](https://github.com/SB-Chalmers/epsm_data/issues/89). BETSI values cover offices of
all ages, not one era.

### Office SE.02 existing state (STIL2, school proxy)

Office SE.02 (1961–1975) uses the same STIL2 "as found" wall and window U-values as school
SE.02. No office survey with inspected U-values for this era was found: STIL2's office
report (ER 2007:34) and STIL3 (ER 2025:25) give energy use and systems but no envelope
values, so schools of the same era serve as the proxy.

- External wall 0.40 W/(m² K) (the original recipe gave 0.60): the 150 mm concrete layer
  gets an equivalent conductivity of 0.167, with mass and heat capacity unchanged. The other
  layers are unchanged.
- Window 1.9 W/(m² K) (was 2.8). The office existing optics are kept (SHGC 0.486, VT 0.510).
- Roof, ground, airtightness, standard and advanced are unchanged.
