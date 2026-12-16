"""Renovation catalogue: candidates, cost estimates and readiness, independent of archetype states."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from epsm_data import Catalogue, RenovationCatalogue
from epsm_data.domain import BuildingElement
from epsm_data.renovation import (
    MEASURE_TYPES,
    CostEstimate,
    CostItem,
    LayerAddition,
    SystemSwap,
    WindowSwap,
)


@pytest.fixture(scope="module")
def library():
    return Catalogue.load()


@pytest.fixture(scope="module")
def renovations(library):
    return RenovationCatalogue.load(library)


def estimate(**changes):
    values = {"currency": "SEK", "price_year": 2026,
              "items": [{"category": "material", "rate": 10.0, "driver": "element_area_m2"}]}
    return values | changes


def test_every_measure_type_has_resolved_candidates(renovations):
    assert {c.measure_type for c in renovations} == set(MEASURE_TYPES)
    for candidate in renovations:
        payload = candidate.payload
        assert isinstance(payload, candidate.kind.payload)
        if isinstance(payload, LayerAddition):
            assert len(payload.components) == len(payload.component_ids)
            assert all(c.application == candidate.role for c in payload.components)
        elif isinstance(payload, WindowSwap):
            assert payload.window is not None
        elif isinstance(payload, SystemSwap):
            template = payload.operation(candidate.candidate_id).template
            assert template.values["airflow"]["topology"] in payload.template_id


def test_catalogue_is_independent_of_archetype_renovation_states(renovations):
    """Standard and Advanced are past renovations of the stock, not catalogue outcomes."""
    # Ready-made packages exist, but none stands for an archetype state.
    assert not {p.package_id for p in renovations.packages} & {"existing", "standard", "advanced"}
    readiness = renovations.readiness(Catalogue.load())
    assert readiness["ready"], readiness
    assert readiness["archetypes"] == 28
    assert all(not t["uncovered"] for t in readiness["measure_types"].values())


def test_placement_follows_measure_type(library, renovations):
    construction = library.get("mf_se02", state="existing").construction_set
    for candidate_id, role in (("insulate_wall.stone_wool_200", BuildingElement.EXT_WALL),
                               ("insulate_basement.floor_eps_45_screed_50",
                                BuildingElement.GROUND_FLOOR)):
        candidate = renovations.get(candidate_id)
        before = construction.elements[role]
        changed = construction
        for operation in candidate.payload.operations_for(before):
            changed = operation.apply(changed)
        after = changed.elements[role].components
        components = candidate.payload.components
        added = len(components)
        if candidate.payload.side == "exterior":
            assert after[:added] == components and after[added:] == before.components
        else:
            assert after[:-added] == before.components and after[-added:] == components
        assert changed.elements[role].u_value < before.u_value


def test_cost_overlay_prefers_the_most_specific_key(library):
    overlay = {"insulate_roof": estimate(),
               "insulate_roof/ROOF": estimate(price_year=2025),
               "insulate_roof.roof_stone_wool_board_150": estimate(price_year=2024)}
    renovations = RenovationCatalogue.load(library, costs=overlay)
    years = {c.candidate_id: c.cost.price_year for c in renovations.filter("insulate_roof")}
    assert years["insulate_roof.roof_stone_wool_board_150"] == 2024
    assert years["insulate_roof.roof_stone_wool_board_250"] == 2025
    assert years["insulate_roof.attic_loose_glass_wool_200"] == 2026
    assert renovations.readiness(library)["measure_types"]["insulate_roof"]["fully_priced"] == len(
        renovations.filter("insulate_roof"))


def test_cost_estimates_are_explicit_about_scope_and_round_trip():
    partial = CostEstimate.from_dict(estimate(coverage="partial", missing_scope=["ductwork"]))
    assert CostEstimate.from_dict(json.loads(json.dumps(partial.to_dict()))) == partial
    with pytest.raises(ValueError, match="missing scope"):
        CostEstimate.from_dict(estimate(coverage="partial"))
    with pytest.raises(ValueError, match="driver"):
        CostItem("material", 1.0, "per_apartment")
    with pytest.raises(ValueError, match="category"):
        CostItem("profit", 1.0, "building")
    with pytest.raises(ValueError, match="Currency"):
        CostEstimate.from_dict(estimate(currency="sek"))


def test_bundled_dataset_carries_only_public_prices_and_products_resolve(renovations):
    unpriced = {c.candidate_id for c in renovations if c.cost is None}
    assert unpriced == {
        "insulate_wall.stone_wool_50_brick_facing", "insulate_wall.interior_wood_fibre_70",
        "insulate_wall.interior_stone_wool_70", "insulate_roof.roof_stone_wool_board_150",
        "insulate_roof.roof_stone_wool_board_250", "insulate_basement.wall_stone_wool_40_gypsum",
        "insulate_basement.floor_eps_45_screed_50", "insulate_basement.ceiling_stone_wool_100",
        "upgrade_ventilation.f", "seal_envelope.renovated_joints"}
    for candidate in renovations:
        if candidate.cost is not None:
            assert candidate.cost.source_references and all(i.source for i in candidate.cost.items)
    ftx = renovations.get("upgrade_ventilation.ftx_080").cost
    assert ftx.coverage == "partial" and "room terminals" in ftx.missing_scope
    assert renovations.get("replace_window.u_0_90").cost.drivers == ("window_area_m2",)
    assert not any("Wikells" in ref for c in renovations if c.cost
                   for ref in c.cost.source_references)
    referenced = {p.boverket_id for c in renovations for p in c.products if p.boverket_id}
    assert referenced == set(renovations.boverket_resources)


def test_sealing_is_a_dependent_measure_named_by_its_hosts(renovations):
    sealing = renovations.get("seal_envelope.renovated_joints")
    assert not sealing.kind.standalone and sealing.kind.priced_with_host
    assert set(sealing.kind.hosts) == {"replace_window", "insulate_wall"}
    assert not sealing.products and sealing.cost is None
    for candidate in (*renovations.filter("replace_window"), *renovations.filter("insulate_wall")):
        assert candidate.companion_candidates == (sealing,)
    assert not renovations.get("upgrade_window.insulating_glass_inner_sash").companions
    assert sealing.payload.operation(0.5).fraction == pytest.approx(
        0.5 * sealing.payload.nominal_reduction)
    roof = renovations.get("insulate_roof.roof_stone_wool_board_150")
    with pytest.raises(ValueError, match="cannot host"):
        replace(roof, companions=(sealing.candidate_id,))


def test_new_envelope_options_use_their_own_side_and_boundaries(library, renovations):
    interior = renovations.get("insulate_wall.interior_wood_fibre_70")
    ceiling = renovations.get("insulate_basement.ceiling_stone_wool_100")
    attic = renovations.get("insulate_roof.attic_cellulose_300")
    assert (interior.payload.side, ceiling.payload.side) == ("interior", "exterior")
    assert ceiling.payload.target_boundaries == ("Internal",)
    assert "Internal" in attic.payload.target_boundaries
    material = attic.payload.components[0].layers[0].layer.materials[0].material
    assert material.boverket_id == "6000000137" and material.embodied_carbon is not None
    assert "renovation:material:cellulose_loose_fill" not in library.materials


def test_pv_and_dhw_candidates_and_carbon_references(renovations):
    from epsm_data.domain import CarbonReference
    from epsm_data.renovation import Product

    pv = renovations.get("install_pv.roof_south_15")
    array = pv.payload
    assert (array.tilt_deg, array.azimuth_deg, array.module_w_m2, array.system_losses_pct) == (
        15, 180, 130, 12)
    assert (array.flat_roof_share, array.pitched_roof_share) == (0.8, 0.3)
    dhw = renovations.get("reduce_dhw.low_flow_fittings")
    assert 0 < dhw.payload.fraction < 1 and dhw.cost.items[0].driver == "floor_area_m2"
    fittings = dhw.products[0].carbon_reference
    assert isinstance(fittings, CarbonReference) and fittings.unit == "m2"
    # EPD values are not shipped; until they are fetched a public fallback stands in,
    # and the reference says so.
    assert fittings.modules["A1A3"] == pytest.approx(0.0121 * 6.6 + 0.0121 * 6.4 + 0.0178 * 5.8,
                                                     abs=0.005)
    assert fittings.modules["A4"] == 0.0087
    assert "fallback" in fittings.name and "CO2data" in fittings.method
    assert fittings.notes[0].startswith("Fallback value") and "co2data.fi" in fittings.url
    reference = fittings.to_dict()
    with pytest.raises(ValueError, match="per m2, the product per m"):
        Product("x", "x", "building", "m", carbon_reference=reference)
    with pytest.raises(ValueError, match="not both"):
        Product("x", "x", "building", "m2", boverket_id="1", carbon_reference=reference)


def test_payloads_round_trip_and_the_contract_names_every_driver(renovations):
    from epsm_data.contract import QuantityDriver, boundary_name
    from epsm_data.renovation import Payload, RenovationCandidate

    for candidate in renovations:
        data = json.loads(json.dumps(candidate.to_dict()))
        restored = RenovationCandidate(**{**data, "payload": Payload.from_dict(data["payload"])})
        assert restored.payload == candidate.payload
        assert all(isinstance(p.driver, QuantityDriver) for p in candidate.products)
    with pytest.raises(ValueError, match="takes a window_swap payload"):
        RenovationCandidate("x", "replace_window", "x",
                            {"kind": "dhw_reduction", "fraction": 0.2})
    assert boundary_name(["fans", "space_heating"]) == "space_heating_and_fans"


def test_mixer_reference_combines_locally_resolved_epds(resolved_epds):
    from epsm_data import Catalogue
    from epsm_data.renovation import RenovationCatalogue

    renovations = RenovationCatalogue.load(Catalogue.load())
    fittings = renovations.get("reduce_dhw.low_flow_fittings").products[0].carbon_reference
    # Synthetic values: 0.0242 kg/m2 at 4.0 plus 0.0178 kg/m2 at 6.0 kg CO2e/kg.
    assert fittings.modules["A1A3"] == pytest.approx(0.0242 * 4.0 + 0.0178 * 6.0)
    assert fittings.modules["A4"] == 0.0087
    # The fetched EPDs replace the fallback and its label.
    assert "fallback" not in fittings.name and "EPD" in fittings.method
    assert not any(note.startswith("Fallback value") for note in fittings.notes)


def test_example_price_file_loads_as_an_overlay(library):
    example = Path(__file__).parents[1] / "examples" / "renovation_costs_example.json"
    renovations = RenovationCatalogue.load(library, costs=example)
    assert renovations.get("upgrade_ventilation.f").cost.coverage == "complete"
    assert renovations.get("insulate_roof.roof_stone_wool_board_150").cost.missing_scope
    assert all("EXAMPLE" in item.description
               for key in ("insulate_basement.ceiling_stone_wool_100", "upgrade_ventilation.f")
               for item in renovations.get(key).cost.items)


def test_a_heat_pump_names_the_delivery_template_it_installs(renovations):
    swaps = [c for c in renovations if c.payload.kind == "heating_swap"]
    assert swaps
    for candidate in swaps:
        payload = candidate.payload
        assert payload.template_id == f"epsm.heating.heat_pump_{payload.heat_pump_type}"
        assert payload.template_id == payload.template.template_id


def test_facade_insulation_is_inventoried_with_its_render(renovations):
    """Price and service life are those of a rendered facade, so the render is installed too."""
    for candidate_id, board in (
        ("insulate_wall.stone_wool_100", 0.1),
        ("insulate_wall.stone_wool_200", 0.2),
    ):
        candidate = renovations.get(candidate_id)
        (component,) = candidate.payload.components
        render, wool = (slot.layer for slot in component.layers)
        assert (render.thickness, wool.thickness) == (0.02, board)
        material = render.materials[0].material
        assert material.density == 1800
        assert str(material.embodied_carbon.resource_id) == "6000000091"
        assert candidate.performance["nominal_added_insulation_m"] == board
        assert "render finish" in candidate.cost.items[0].description
