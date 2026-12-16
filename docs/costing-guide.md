# How renovation costs are set up: an illustrated guide

Every renovation candidate in the catalogue gets a cost from public building blocks:
quantities, price factors, hours and shares that this package publishes. One rounded
factor per type of work then nudges the result towards Wikells, the Swedish industry
price book. Wikells is used only in private to fit those factors. This page explains the
setup step by step. The reference is the
[cost section of the renovation catalogue](renovation-catalogue.md#cost-attribute).

## 1. Every measure is priced the same way

![A measure's layers and work hours are multiplied by public prices, summed into cost centres, then multiplied by one calibration factor](assets/costing/pipeline.svg)

A cost is always per unit of a quantity that EPSM Core measures on the building: m² of
wall, m² of window, kW of heat pump, kWp of PV. So a cost always belongs to a building.

| Building block | What it is |
|---|---|
| Quantities | From the candidate's own layers: thickness × (1 + 5 % waste) gives m³ of material per m². Products such as windows or heat pumps count items, m² or kW per driver unit. |
| Price factors | One public table, each row with its unit and status (sourced, derived or assumed). Labour is 405 SEK/h, derived from SCB pay statistics plus employer charges. |
| Hours and plant | Each type of work has assumed hours per unit (for example 0.8 h/m² to line a wall on the inside) and plant such as scaffolding per m² of facade. |
| Shares | Transport is 5 % of material. Contractor overhead and profit is 15 % of the direct cost. VAT is excluded. Prices are 2024 SEK. |

```
cost = k_work × (1 + overhead) × (material × (1 + transport) + labour + plant)
```

All of it lives in `renovation/cost_model.json`. `k_work` is the calibration factor
from `renovation/cost_calibration.json`. It scales the price, never the hours.

## 2. Wikells never leaves the licence holder's machine

![The price-book export and the calibration run stay on the licence holder's machine; only rounded factors reach the public repository](assets/costing/boundary.svg)

Wikells prices are licensed, so the catalogue stays fully public. The Sektionsdata export
is read only on the licence holder's machine. `tools/calibrate_cost_model.py` runs there
and writes only rounded, dimensionless factors, with how many items each one rests on and
how far those items disagree. No Wikells price, hour or item text goes into the
repository, an issue or a pull request. [Licensed data](sources.md#licensed-data) states
the rule for every licensed source.

## 3. Five rules keep a factor from giving a price away

A factor fitted to a single Wikells item, multiplied by the public model price, would give
that item's price back. These rules prevent that, and they keep weak matches out.

| Rule | What it means |
|---|---|
| **At least 3 items** | An item is one candidate compared with one price-book post. Fewer than three, and the type keeps 1.0. |
| **Geometric mean** | The median of three is one item's own ratio. The geometric mean is no single item's. |
| **Pooling** | Thin types of work in one group (exterior insulation, interior insulation, windows, building services) share one factor. A type with its own factor stays out of the pool, so no two factors differ by one item. |
| **3× spread cap** | If the items disagree by more than 3× (highest over lowest), the factor stays at 1.0: they are not describing the same work. |
| **Two significant figures** | Factors are stored as 0.85 or 2.0. Minimum and maximum ratios are not stored. |

## 4. When no Wikells post matches, rebuild it from its lines

![Comparing a whole price-book post with a different build-up gives items far apart; rebuilding the candidate from resource lines compares like with like](assets/costing/line-rebuild.svg)

Comparing a whole post with a whole candidate only works when both describe the same
build-up. For the basement, no post did. The first attempt compared the floor candidate
with a floating chipboard floor, and its items were 9.6× apart. The calibration now
rebuilds the candidate's own build-up from the posts' resource lines: material scaled to
the candidate's thickness, labour kept as it is, and the posts' overhead share added.
Each line is priced per unit of its post, so lines from different posts can be added up.

The same lines check the model's own material prices. Where three or more lines price
the same material, the tool compares cost per m³. That check found the basement ceiling
board priced at the rigid facade-board rate. It is now priced at the batts rate.

## 5. The current factors

![Calibration factor per work type: window replacement 2.0, interior lining 1.4, attic loose fill 1.3, the exterior insulation pool 0.85, basement ceiling 0.6](assets/costing/factors.svg)

Below 1.0, the public model was dearer than Wikells; above 1.0, it was cheaper. Windows
needed the biggest correction.

| Work type | k_work | Basis | Items | Spread |
|---|---|---|---|---|
| Window replacement | 2.0 | own items | 3 | 1.4× |
| Interior lining | 1.4 | own items | 3 | 2.3× |
| Attic loose fill | 1.3 | own items | 5 | 2.1× |
| Facade (rendered or brick), roof boards above deck | 0.85 | exterior insulation pool | 5 | 1.9× |
| Basement ceiling | 0.6 | own items | 3 | 2.7× |
| Every other type | 1.0 | not calibrated | | |

Wikells edition: Sektionsdata ROT, 2026-10-01.

## 6. Three checks on the result

| Check | Result |
|---|---|
| **Ranking** | All 11 comparable candidates priced on one reference building (3 storeys, 20 × 12 m). The calibrated model orders them like raw Wikells (Spearman 0.98, up from 0.72 uncalibrated): no pair swapped, nothing more than one place out. The factors were fitted to the same items, so this shows the fit working, not an independent test. |
| **Material prices** | Wikells' cost per m³ over the model's: 0.99 for stone wool batts (6 lines), 0.86 for plasterboard (5 lines). The public material assumptions hold up. |
| **Public examples** | Against BeBo 2024 (also published by Boverket), insulating the facade falls between BeBo's insulation-only increment and its whole-facade job. Windows come out 1.5 to 2.2× BeBo: Wikells prices single windows including removal, BeBo a whole-building job. |

The public comparison table is in [Cost basis and the public range
check](renovation-catalogue.md#cost-basis-and-the-public-range-check).

**Why Wikells is the target.** Wikells prices a defined scope per work item, which makes
packages comparable with each other. BeBo gives one rounded example per measure, with
scope and VAT not stated, so it serves as a range check. Wikells also gives several
options of one measure the same price (for example 100 mm and 200 mm facade boards). The
model tells those apart by their quantities.

## 7. What it does not do yet

- **Installations are not calibrated.** The Wikells building database has no prices for
  ventilation units, heat pumps, PV or fittings, so those types stay at 1.0 on public
  prices alone.
- **The basement floor stays at 1.0.** Its rebuilt variants still disagree by more than 3×.
- **One factor fixes a type's average, not each candidate.** Within well-matched types,
  single candidates still differ from Wikells by up to the spread in the table above.
- **Full cost, not energy-related cost.** The share of work that would be done anyway,
  such as a facade due for new render, is not split out yet.

## 8. Use it, or swap in your own numbers

```python
from epsm_data import Catalogue
from epsm_data.renovation import RenovationCatalogue, load_cost_model

renovations = RenovationCatalogue.load(Catalogue.load())
model = load_cost_model()             # or load_cost_model(my_copy, calibration=my_factors)
wall = renovations.get("insulate_wall.stone_wool_200")
model.quantities(wall)                # what is priced
model.estimate(wall)                  # CostEstimate per m² of wall, 2024 SEK
```

To use your own figures, copy `cost_model.json` or `cost_calibration.json`, change rows
and load the copies, or pass an overlay of your own prices
([Using your own prices](renovation-catalogue.md#using-your-own-prices)). A licence holder
refits the factors with `python tools/calibrate_cost_model.py EXPORT.xlsx` (add `--write`
to store them). `python tools/check_public_costs.py --write` regenerates the public range
table.
