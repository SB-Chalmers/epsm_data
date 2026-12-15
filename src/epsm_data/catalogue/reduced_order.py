"""Catalogue values for a reduced-order (RC) building model.

A reduced-order model such as epsm_rc's 5R1C zone needs a handful of values per
archetype: U-values by element, window properties and ratio, infiltration, the
ventilation system and the layers that store heat on the room side. This module
collects those values from one catalogue configuration. Geometry stays with the
caller, and turning the values into a model stays with the RC package.
"""

from __future__ import annotations

from ..domain import BuildingElement, WindowElement

#: Layer orders in ``boundary_details``, and whether the stored first layer is the one
#: that faces the room (for intermediate floors: the room below).
_ROOM_SIDE_FIRST = {
    "outside_to_inside": False,
    "upper_room_to_lower_room": False,
    "lower_room_to_upper_room": True,
}


def _room_side_layers(element, room_side_first):
    """Layers from the room-side surface inwards, with area-weighted properties."""
    layers = []
    for component in element.components:
        for slot in component.layers:
            layer = slot.layer
            density = sum(m.area_fraction * m.material.density for m in layer.materials)
            capacity = sum(
                m.area_fraction * m.material.density * m.material.specific_heat
                for m in layer.materials
            )
            layers.append({
                "name": layer.name,
                "thickness_m": layer.thickness,
                "density_kg_m3": density,
                "specific_heat_j_kgk": capacity / density if density else 0.0,
                "conductivity_w_mk": layer.thickness / layer.r_value,
            })
    return layers if room_side_first else layers[::-1]


def reduced_order_inputs(archetype, *, metadata, facade):
    """Return the catalogue values a reduced-order model needs, as a portable mapping.

    Parameters
    ----------
    archetype : BuildingArchetype
        One catalogue configuration, as ``Catalogue.get`` returns it.
    metadata : mapping
        ``Catalogue.nominal_metadata`` for the same configuration.
    facade : mapping
        ``Catalogue.facade_assumptions`` for the same archetype.

    Returns
    -------
    dict
        ``u_values_w_m2k`` by element role (exterior wall variants averaged);
        ``window`` U-value and SHGC; ``window_to_wall_ratio`` and
        ``window_to_wall_ratio_by_orientation``; ``infiltration`` (the envelope
        performance record plus ``reference_height_m``); ``ventilation`` (the
        airflow values of the configuration's ventilation template);
        ``room_side_layers`` by opaque element role, listed from the room-side
        surface inwards with thickness, density, specific heat and conductivity;
        ``boundaries`` (what each ground or roof value means) and ``notes``.
        Values are copies; changing them does not change the catalogue.

    Raises
    ------
    ValueError
        If the configuration has no construction set.
    """
    if archetype.construction_set is None:
        raise ValueError(f"{archetype.archetype_id}: no construction set")
    details = metadata.get("boundary_details", {})
    layers = {}
    for role, element in archetype.construction_set.elements.items():
        if isinstance(element, WindowElement) or role == BuildingElement.WINDOW:
            continue
        order = details.get(role.value, {}).get("layer_order", "outside_to_inside")
        if order not in _ROOM_SIDE_FIRST:
            raise ValueError(f"{archetype.archetype_id}: unknown layer order {order!r}")
        layers[role.value] = _room_side_layers(element, _ROOM_SIDE_FIRST[order])
    window = archetype.window
    envelope = archetype.envelope_performance
    infiltration = {
        "infiltration_ach": getattr(envelope, "infiltration_ach", None),
        "infiltration_l_s_m2": getattr(envelope, "infiltration_l_s_m2", None),
        "infiltration_reference_basis": getattr(envelope, "infiltration_reference_basis", None),
        "reference_height_m": metadata.get("reference_height_m"),
    }
    template = archetype.hvac_template
    ventilation = (
        dict(template.to_dict()["values"].get("airflow", {})) if template is not None else None
    )
    boundaries = {
        role: {key: value for key, value in detail.items()
               if key in ("physical_boundary", "value_meaning")}
        for role, detail in details.items()
        if "physical_boundary" in detail or "value_meaning" in detail
    }
    notes = [
        "Ground and basement U-values are the material layers only, without the soil; "
        "a ground model (for example ISO 13370) adds the soil.",
        "Internal elements (intermediate floors and internal walls) face rooms on both "
        "sides; room_side_layers lists intermediate floors from the room below (the ceiling side).",
    ]
    if infiltration["infiltration_reference_basis"] == "tabula_reference_volume":
        notes.append(
            "infiltration_ach is on the TABULA reference volume: Atemp times "
            "reference_height_m."
        )
    return {
        "archetype_id": archetype.archetype_id,
        "category": metadata.get("category"),
        "era": metadata.get("era"),
        "state": metadata.get("state"),
        "roof_topology": metadata.get("roof_topology"),
        "u_values_w_m2k": archetype.envelope_u_values,
        "window": None if window is None else {
            "u_value_w_m2k": window.u_value,
            "solar_heat_gain_coefficient": window.shgc,
        },
        "window_to_wall_ratio": facade["default_wwr"],
        "window_to_wall_ratio_by_orientation": dict(facade["wwr_by_orientation"]),
        "infiltration": infiltration,
        "ventilation": ventilation,
        "room_side_layers": layers,
        "boundaries": boundaries,
        "notes": notes,
    }
