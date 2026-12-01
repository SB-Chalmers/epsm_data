# School window U-values by era

## Source

A period profile of whole-window U-values (Uw) from an earlier school energy model made
in the EPSM project (September 2026). The model's own derivation and stock weighting are
not available, so these are representative modelling inputs, not measured averages of
Swedish schools. School SE.01 and SE.02 existing windows were later replaced by measured
STIL2 values (Energimyndigheten ER 2007:11); see
[validation](../docs/validation.md#school-existing-state-stil2).

## Values used in the catalogue

| Era | Existing / default Uw | Standard Uw | Advanced Uw |
| --- | ---: | ---: | ---: |
| SE.01 | 2.30 (STIL2) | 1.22 | 0.90 |
| SE.02 | 1.90 (STIL2) | 1.22 | 0.90 |
| SE.03 | 2.25 | 1.22 | 0.90 |
| SE.04 | 1.90 | 1.22 | 0.90 |
| SE.05 | 1.60 | 1.22 | 0.90 |
| SE.06 | 24/21 ≈ 1.143 | 1.08 | 0.90 |
| SE.07 | 0.90 | not applicable | not applicable |

Units are W/(m² K). SE.03 to SE.06 follow the profile below. The SE.06 value averages
the profile over 2006–2026, before SE.07 was split off; it was not recalculated for
2006–2021. Standard and advanced values, and SE.07, are modelling assumptions. No
window U-value was tuned to measured heating.

## Window optics

- Existing windows use TABULA glazing g by pane count (Uw ≥ 2.2: two panes, g 0.8;
  1.6–2.2: three panes, g 0.7; below 1.6: low-e, g 0.6), glass light transmittance 0.75
  and a frame fraction of 0.30.
- Standard replacements follow the Elitfönster options with Uw 1.10–1.22 (light
  transmittance 0.75, g 0.60).
- Advanced Uw 0.9 reuses the TABULA three-pane timber replacement window.
- These are whole-window values: do not apply another frame-area conversion.

See also [the non-residential recipe note](nonresidential_current_recipe_contract.md).

## Source profile

| Construction period | Existing whole-window Uw, W/(m²K) |
| --- | ---: |
| Before 1945 | 2.80 |
| 1945–1960 | 2.80 |
| 1961–1970 | 2.80 |
| 1971–1980 | 2.50 |
| 1981–1990 | 2.00 |
| 1991–2000 | 1.80 |
| 2001–2010 | 1.40 |
| 2011–2020 | 1.10 |
| 2021–2026 | 1.00 |

The source model gives Standard window Uw 1.2 and Advanced window Uw 0.9 for
older buildings. We interpret *older* as construction through
2010. The 2011–2026 window values remain unchanged in both scenarios. This
cutoff is a modelling choice because the source description did not define
"older" precisely.

### How the periods map to eras

When an EPSM era crosses source periods, each construction year receives equal
weight. This is not a claim about numbers of schools constructed in each year.
The original six-era target interpretation was:

| EPSM era | Existing | Standard | Advanced | Overlap calculation |
| --- | ---: | ---: | ---: | --- |
| SE.01 (to 1960) | 2.80 | 1.20 | 0.90 | Both source periods before 1961 have the same Uw. |
| SE.02 (1961–1975) | 2.70 | 1.20 | 0.90 | `(10×2.8 + 5×2.5)/15` |
| SE.03 (1976–1985) | 2.25 | 1.20 | 0.90 | `(5×2.5 + 5×2.0)/10` |
| SE.04 (1986–1995) | 1.90 | 1.20 | 0.90 | `(5×2.0 + 5×1.8)/10` |
| SE.05 (1996–2005) | 1.60 | 1.20 | 0.90 | `(5×1.8 + 5×1.4)/10` |
| SE.06 (2006–present) | 24/21 ≈ 1.143 | 23/21 ≈ 1.095 | 21.5/21 ≈ 1.024 | Fixed 2006–2026 snapshot: 5 years at 2001–2010 values, 10 at 2011–2020 values and 6 at 2021–2026 values. |

This mapping treated SE.06 as open ended, before SE.07 (2022 onwards) was split off.

The existing catalogue's optional generic window guardrail has a nominal
1.0 W/(m²K) lower bound. Advanced keeps the 0.9
target for SE.01–SE.05, with the exception visible in property guardrail evidence.
No other category's window curve or guardrail is changed.

Two case studies give single-building checks only. A 1960s school in Gävle (Steen
Englund et al. 2020) reports Uw 2.7, and Fridhemsskolan Hus 1 (Ahmed 2017) reports Uw 1.9.
Neither verifies the profile.
