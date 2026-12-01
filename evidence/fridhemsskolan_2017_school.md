# Fridhemsskolan (2017) school case study

## Source

Fayad Abdalla Mohamed Ahmed (2017), *Energy Audit in Educational Buildings: Case Study of
Fridhemsskolan in Gävle*, master's thesis (one year, 15 HE, Energy Systems), University of
Gävle. No DOI. [PDF on DiVA](https://www.diva-portal.org/smash/get/diva2%3A1139939/FULLTEXT01.pdf).
Pages used: Table 3-1 (printed p. 19), p. 20, and Appendix Figures 8-11 to 8-14
(pp. 56–57).

A separate paper on another Swedish school, Steen Englund et al. (2020), *Measured and
Simulated Energy Use in a Secondary School Building in Sweden*, Energies, DOI
[10.3390/en13092325](https://doi.org/10.3390/en13092325), supplied earlier school
U-value targets. It is not the same building.

## What this note records

The published wall, roof, ground and window data of buildings Hus 1 and Hus 3, plus the
layers that had to be assumed to make a full construction set.

## Where it is used

Nowhere in the current catalogue. This was drafted as an alternative school SE.02
representative and was **not adopted**: too many of its properties are assumptions. The
current school recipes are described in
[the non-residential recipe note](nonresidential_current_recipe_contract.md). The building
is also mentioned in [validation](../docs/validation.md#reference-buildings) as a possible
reference building, which it cannot be: one district-heating meter covers nine buildings.

## Limits

- 1960 and the SE.02 assignment are a convention, not a verified construction date.
- The source gives conductivity but not density, specific heat or absorptance. Those
  values are proxies.
- Several layers (wall cladding, partition, intermediate floor, window panes) are
  assumptions and are marked as such below.

## Source corrections

- The 23 mm wood row in Table 3-1 belongs to the roof, not the Hus 1/3 external wall. The
  wall has four published layers, listed inside to outside (Figure 8-11). The IDA ICE
  screenshot reports U 0.1568, against 0.17 in Table 3-1.
- For the roof, Table 3-1 ends with gypsum then the 28 mm framing zone; Figure 8-12 shows
  framing then gypsum, and U 0.1365 against the table's 0.15. The draft keeps the table
  order and treats the wood-outside orientation as an assumption.
- The printed roof gypsum conductivity `0..22` is read as 0.22.

## Published opaque layers

Conductivity is W/(m K); depths are mm. The source supplies conductivity but
not density, specific heat or absorptances. Those added properties are
**provisional numerical proxies**, including for rows whose depths are published.

| Assembly | Table sequence | Source U, W/(m2 K) |
|---|---|---:|
| Hus 1/3 wall | Gypsum 25 (0.22); wool 190 (0.036); gypsum 9.5 (0.22); framing/insulation equivalent 34 (0.044) | 0.17 |
| Hus 1/3 roof | Wood 23 (0.14); air 45 (0.25); chipboard 3.2 (0.13); wool 220 (0.036); gypsum 12.5 (0.22); framing/insulation equivalent 28 (0.044) | 0.15 |
| Ground floor | Concrete 100 (1.7); Cellplast 80 (conductivity missing); macadam 150 (0.2) | 0.31 |

EPS identity, lambda=0.035, density=20 and cp=1700 are assumed for Cellplast.
Framing zones retain source lambda=0.044, with provisional density=80 and
cp=1000. They are homogeneous numerical equivalents; no real stud fractions,
steel/timber species or spacing are established. Density/capacity of other
materials and MediumRough surfaces with absorptances 0.9/0.7/0.7 are proxies.
Macadam remains numerical layer evidence, not a validated ground boundary.

## Provisional layers retained explicitly

- Wall: add 23 mm exterior wood cladding as **provisional** weather-side finish.
  Reverse only the four published wall rows for EPSM outside-to-inside order.
- Partition: 13 mm gypsum + 95 mm homogenized stud/wool zone + 13 mm gypsum.
  The typical range is 70-95 mm; 95 mm is an assumption, not evidence.
- Intermediate floor: 2.5 mm assumed linoleum finish + 60 mm screed/topping +
  225 mm concrete slab + 150 mm equivalent ceiling cavity + 13 mm gypsum.
  Typical topping and slab ranges are 50-70 and 200-250 mm. The exact finish
  and 150 mm cavity depth are additional assumptions; cavity physics is unvalidated.
- Detailed window: low-E 4 + argon 16 + clear glass 4 + argon 16 + low-E 4 mm,
  with wood or wood/aluminium frame. **Every detailed glazing layer and frame
  specification is provisional.** The exported window is one simple whole-window
  system; these inferred pane layers are metadata, not validated gas/coating data.
- Hus 2 basement: interior finish, 200-250 mm concrete/lightweight-concrete wall,
  waterproofing/drainage, 100-150 mm EPS/mineral wool and backfill. This remains
  an **inactive provisional hypothesis**, not a construction in Hus 1/3.

## Window evidence and one numerical system

Printed p.20 reports **Hus 1 and Hus 2: three panes, U=1.9, SHGC=0.68, solar
transmittance=0.6**. It separately reports **Hus 3: two panes, U=2.9, SHGC=0.76,
solar transmittance=0.7**. Those source observations remain here, not separate
window types in the archetype JSON.

Use one Hus 1 numerical representative with U=1.9 and SHGC=0.68. These reported
window values are adopted for the whole-window slot; a frame/glazing thermal
breakdown is unknown. **VT=0.65 is provisional. Solar transmittance=0.6 is not VT.**
Low-E coatings, argon fill and frame identity are not validated by the thesis.

## Hus 2 differences retained as inactive source evidence

Table 3-1 wall rows are wood 23, air 45, framing/insulation 45, gypsum 9.5,
wool 190, gypsum 12.5 and Protect F 15.4 mm, with U=0.14. Protect F conductivity
is reported as 0.7; its material identity remains unknown. The roof includes
both 28 and 45 mm framing zones and wool 270 mm, with U=0.102. The ground stack
is the same. Figure 8-14 differs in roof air-gap/order details; it reports
U=0.1023. The thesis identifies a basement classroom but not its wall build-up.
