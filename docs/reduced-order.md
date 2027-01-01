# Reduced-order models

*Abbreviations are explained in the [glossary](glossary.md).*

`Catalogue.reduced_order_inputs` gives the catalogue values that a reduced-order
building model, such as epsm_rc's 5R1C zone, needs for one configuration. Use it in
place of hard-coded era presets: the values come from the same sourced archetypes that
Core uses, and you supply the geometry.

```python
from epsm_data import Catalogue

catalogue = Catalogue.load()
inputs = catalogue.reduced_order_inputs("sf_se02", state="existing")
inputs["u_values_w_m2k"]["EXT_WALL"]     # 0.31 W/(m² K)
inputs["infiltration"]                    # 0.4 ACH on the TABULA reference volume
inputs["ventilation"]["topology"]         # "S": the era default, self-draught
inputs["room_side_layers"]["EXT_WALL"][0]["name"]   # "Gypsum plasterboard, 13 mm"
```

`state` and `ventilation` work as in `Catalogue.get`. To start from a construction
year, look up the archetype first: `catalogue.for_year("single_family", 1970).archetype_id`.

## What it returns

| Key | Meaning |
| --- | --- |
| `u_values_w_m2k` | Nominal U-value by element role, W/(m² K). Exterior wall variants are averaged under `EXT_WALL`. |
| `window` | Window U-value and solar heat gain coefficient (SHGC). |
| `window_to_wall_ratio`, `window_to_wall_ratio_by_orientation` | Default ratios for a model without measured windows (see [profiles](profiles.md#window-to-wall-ratios)). |
| `infiltration` | The configuration's envelope infiltration, its reference basis and `reference_height_m`. |
| `ventilation` | Airflow values of the configuration's [ventilation template](profiles.md#ventilation-templates): topology, natural exchange and heat recovery. |
| `room_side_layers` | Opaque layers by element role, listed from the room-side surface inwards, with thickness, density, specific heat and conductivity. Intermediate floors start from the ceiling of the room below. |
| `boundaries` | What a ground or roof value means, for example `physical_boundary: soil`. |
| `notes` | How to read the values above. |

Two values need care when you move them into a model:

- **Ground U-values** are the material layers only, without the soil. Add the soil
  with a ground model, for example ISO 13370.
- **TABULA infiltration** (`infiltration_reference_basis: tabula_reference_volume`) is
  in air changes on Atemp × `reference_height_m`. For a model with another room
  height, convert it: `ach × reference_height_m / room_height`.

## From epsm_rc's villa preset

epsm_rc's `create_swedish_villa` used fixed U-values per era band. The same house with
catalogue values looks like this:

```python
import math
from epsm_rc.iso13790 import Building5R1C, Construction, ConstructionLayer

floor_area, storeys, ceiling = 150.0, 2, 2.5
footprint = floor_area / storeys
wall_area = 4 * math.sqrt(footprint) * ceiling * storeys
window_area = inputs["window_to_wall_ratio"] * wall_area


def construction(role, area):
    layers = [
        ConstructionLayer(
            layer["thickness_m"], layer["density_kg_m3"], layer["specific_heat_j_kgk"], layer["name"]
        )
        for layer in inputs["room_side_layers"][role]
    ]
    return Construction(name=role, internal_layers=layers, area_m2=area)


u, air = inputs["u_values_w_m2k"], inputs["infiltration"]
building = Building5R1C(
    floor_area_m2=floor_area,
    wall_area_m2=wall_area - window_area,
    roof_area_m2=footprint,
    floor_area_ground_m2=footprint,
    window_area_m2=window_area,
    building_height_m=ceiling * storeys,
    ceiling_height_m=ceiling,
    constructions=[
        construction("EXT_WALL", wall_area - window_area),
        construction("TOP_FLOOR", footprint),
        construction("GROUND_FLOOR", footprint),
        construction("INTERMEDIATE_FLOOR", footprint * (storeys - 1)),
    ],
    u_walls=u["EXT_WALL"],
    u_roof=u["TOP_FLOOR"],
    u_floor=u["GROUND_FLOOR"],
    u_windows=inputs["window"]["u_value_w_m2k"],
    g_value=inputs["window"]["solar_heat_gain_coefficient"],
    ach_infiltration=air["infiltration_ach"] * air["reference_height_m"] / ceiling,
    ach_ventilation=inputs["ventilation"]["natural_exchange_ach"],
    heat_recovery_efficiency=inputs["ventilation"]["sensible_recovery_effectiveness"],
)
```

For a mechanically ventilated configuration (`F`, `FT` or `FTX`), the template has no
flow of its own: take the occupied flow from the operating profile
(`catalogue.get(...).operating_profile`) and convert it from L/(s m²) to air changes on
your room height.

The preset's era bands do not line up with the catalogue eras. Pick the archetype from
the building's construction year instead:

| Preset era | Catalogue eras |
| --- | --- |
| `pre_1960` | SE.01 (up to 1960) |
| `1960_1975` | SE.02 (1961–1975) |
| `1976_1990` | SE.03 (1976–1985), SE.04 (1986–1995) |
| `1991_2010` | SE.04, SE.05 (1996–2005), SE.06 (2006–2021) |
| `post_2010` | SE.06, SE.07 (2022 onwards) |

For `create_swedish_apartment`, use a multi-family archetype (`mf_se01` to `mf_se07`)
in the same way.

For the full model of a real building, build it in Core and let epsm_rc's platform
adapter convert it. This page covers quick single-zone models.
