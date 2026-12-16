"""Cost-centre model: public quantities and factors give SEK per Core driver unit."""

import json

import pytest

from epsm_data import Catalogue
from epsm_data.renovation import (
    CostEstimate,
    Quantity,
    RenovationCatalogue,
    load_cost_model,
)
from epsm_data.renovation.costing import DRIVER_UNITS


@pytest.fixture(scope="module")
def renovations():
    return RenovationCatalogue.load(Catalogue.load())


@pytest.fixture(scope="module")
def model():
    return load_cost_model()


def test_every_candidate_is_priced_or_says_why_not(renovations, model):
    ids = {candidate.candidate_id for candidate in renovations}
    assert set(model.priced()) | set(model.unpriced) == ids
    assert not set(model.priced()) & set(model.unpriced)
    assert all(reason.strip() for reason in model.unpriced.values())


def test_estimates_are_cost_estimates_per_core_driver(renovations, model):
    for candidate_id in model.priced():
        estimate = model.estimate(renovations.get(candidate_id))
        assert isinstance(estimate, CostEstimate)
        assert estimate.currency == "SEK" and estimate.price_year == model.price_year
        assert {item.category for item in estimate.items} >= {"material", "labour", "overhead"}
        assert all(item.rate > 0 for item in estimate.items)
        labour = [item for item in estimate.items if item.category == "labour"]
        assert all(item.labour_hours > 0 for item in labour)
        doubled = model.estimate(renovations.get(candidate_id), k_work=2.0)
        assert [i.labour_hours for i in doubled.items if i.category == "labour"] == [
            i.labour_hours for i in labour]


def test_layer_quantities_come_from_thickness_with_waste(renovations, model):
    rows = model.quantities(renovations.get("insulate_roof.attic_cellulose_300"))
    assert len(rows) == 1
    assert rows[0].unit == "m3/m2" and rows[0].driver.value == "element_area_m2"
    assert rows[0].quantity == pytest.approx(0.3 * (1 + model.waste))


def test_cost_adds_up_from_centres(renovations, model):
    candidate = renovations.get("insulate_roof.attic_cellulose_300")
    material = 0.3 * (1 + model.waste) * model.factor("material.cellulose_loose_fill").value
    labour = 0.1 * model.factor("labour.hour").value
    plant = model.factor("plant.blowing_machine").value
    transport = material * model.shares["transport"]["value"]
    total = (material + labour + plant + transport) * (1 + model.shares["overhead"]["value"])
    estimate = model.estimate(candidate, k_work=1.0)
    assert sum(item.rate for item in estimate.items) == pytest.approx(total, abs=0.05)
    doubled = model.estimate(candidate, k_work=2.0)
    assert sum(item.rate for item in doubled.items) == pytest.approx(2 * total, abs=0.1)


def test_units_must_match(model):
    with pytest.raises(ValueError, match="not per 'm2'"):
        Quantity("element_area_m2", "material.eps", 1.0, "m3/item")
    row = Quantity("element_area_m2", "material.eps", 0.1, "m2/m2")
    with pytest.raises(ValueError, match="cannot be priced"):
        row.cost(model.factor("material.eps"))
    assert Quantity("element_area_m2", "material.eps", 0.1, "m3/m2").cost(
        model.factor("material.eps")) == pytest.approx(0.1 * model.factor("material.eps").value)


def test_every_factor_names_a_source_and_unit(model):
    for factor in model.factors.values():
        assert factor.unit.startswith("SEK/")
        assert factor.source in model.sources
        assert factor.status in {"sourced", "derived", "assumed"}
    assert set(DRIVER_UNITS) and all(isinstance(u, str) for u in DRIVER_UNITS.values())


def test_unpriced_candidate_raises_with_its_reason(renovations, model):
    with pytest.raises(ValueError, match="host"):
        model.estimate(renovations.get("seal_envelope.renovated_joints"))


def test_a_replacement_file_and_calibration_load(tmp_path, renovations):
    model = load_cost_model()
    cal = {"k_work": {"attic_blow_loose_fill": 1.5}, "fitted_to": "private check"}
    path = tmp_path / "cal.json"
    path.write_text(json.dumps(cal))
    calibrated = load_cost_model(calibration=path)
    candidate = renovations.get("insulate_roof.attic_cellulose_300")
    base = sum(item.rate for item in model.estimate(candidate, k_work=1.0).items)
    assert sum(item.rate for item in calibrated.estimate(candidate).items) == pytest.approx(
        1.5 * base, abs=0.1)
    cal["k_work"]["no_such_work"] = 1.0
    path.write_text(json.dumps(cal))
    with pytest.raises(ValueError, match="unknown work types"):
        load_cost_model(calibration=path)


def test_existing_equipment_has_a_replacement_and_a_removal_price(renovations, model):
    products = set(renovations.existing_equipment()) | {"fan.exhaust_300", "ahu.ftx_300"}
    assert set(model.existing_equipment) == products
    labour = model.factor("labour.hour").value
    overhead = 1 + model.shares["overhead"]["value"]
    for product_id, row in model.existing_equipment.items():
        assert row.source in model.sources and row.replacement_note and row.removal_note
        size = 20.0 if row.unit == "kW" else 3.0
        pieces = 1.0 if row.unit == "kW" else size
        per_item = (row.replacement_per_item, row.removal_hours_per_item)
        if row.unit == "item":
            per_item = (0.0, 0.0)
        assert model.replacement_cost(product_id, size) == pytest.approx(
            pieces * per_item[0] + size * row.replacement_per_unit)
        hours = pieces * per_item[1] + size * row.removal_hours_per_unit
        assert model.removal_hours(product_id, size) == pytest.approx(hours)
        assert model.removal_cost(product_id, size) == pytest.approx(hours * labour * overhead)
        assert model.removal_cost(product_id, size, k_work=2.0) == pytest.approx(
            2 * hours * labour * overhead)


def test_removal_reproduces_the_source_and_bad_requests_are_refused(model):
    # The Danish workbook gives 490 EUR for a single-family heat installation.
    assert model.removal_cost("heat_generator.electric_boiler", 10.0) == pytest.approx(
        490 * 11.0671, rel=0.15)
    assert model.removal_work_type in model.work_types
    assert model.removal_work_type in model.k_work
    with pytest.raises(KeyError, match="no existing equipment"):
        model.removal_cost("heat_generator.unknown", 10.0)
    with pytest.raises(ValueError, match="quantity"):
        model.replacement_cost("fan.exhaust_300", 0.0)


def test_a_measure_can_price_a_material_with_another_factor(tmp_path):
    import json

    from epsm_data import Catalogue
    from epsm_data.io import read_dataset_json
    from epsm_data.renovation import RenovationCatalogue, load_cost_model

    renovations = RenovationCatalogue.load(Catalogue.load())
    ceiling = renovations.get("insulate_basement.ceiling_stone_wool_100")
    model = load_cost_model()
    factors = [row.factor for row in model.quantities(ceiling)]
    assert factors == ["material.stone_wool_batts"]
    facade = renovations.get("insulate_wall.stone_wool_100")
    assert "material.stone_wool_board_facade" in [r.factor for r in model.quantities(facade)]
    data = read_dataset_json("renovation", "cost_model.json")
    for row in data["measures"]:
        if row["candidate_id"] == ceiling.candidate_id:
            row["material_factors"] = {"Facade stone wool board": "material.nope"}
    copy = tmp_path / "cost_model.json"
    copy.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="unknown price factor"):
        load_cost_model(copy)
