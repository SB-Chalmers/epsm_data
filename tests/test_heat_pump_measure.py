import pytest

from epsm_data import Catalogue
from epsm_data.contract import QuantityDriver
from epsm_data.renovation import MEASURE_TYPES, PAYLOADS, RenovationCatalogue
from epsm_data.renovation.candidates import HeatingSwap, Product
from epsm_data.renovation.operations import SystemOperation
from epsm_data.templates import heating_delivery_template


@pytest.fixture(scope="module")
def renovations():
    return RenovationCatalogue.load(Catalogue.load())


def test_heat_pump_measure_is_registered():
    assert MEASURE_TYPES["install_heat_pump"].payload is HeatingSwap
    assert PAYLOADS["heating_swap"] is HeatingSwap
    assert MEASURE_TYPES["install_heat_pump"].needs_products


def test_candidate_carries_sourced_delivery(renovations):
    candidate = renovations.get("install_heat_pump.air_water")
    expected = heating_delivery_template("heat_pump", heat_pump_type="air_water")
    assert candidate.payload.template.to_dict() == expected.to_dict()
    assert candidate.performance["seasonal_cop"] == 2.4
    assert candidate.service_life_years == 20
    assert candidate.source_references
    operation = candidate.payload.operation()
    assert isinstance(operation, SystemOperation)
    assert set(operation.template.values) == {"delivery"}


def test_capacity_product_has_proxy_carbon_per_kw(renovations):
    (product,) = renovations.get("install_heat_pump.air_water").products
    assert product.driver == QuantityDriver.HEATING_CAPACITY_KW and product.unit == "kW"
    reference = product.carbon_reference
    assert product.boverket_id is None and reference.unit == "kW"
    assert reference.modules["A1A3"] == 255.0 and reference.proxy_for
    assert {"C1", "C2", "C3", "C4"} <= set(reference.modules)
    assert reference.modules["A4"] == 3.1 and reference.modules["A5.1"] == 0.0
    assert "proxy" in product.basis.casefold()
    cost = renovations.get("install_heat_pump.air_water").cost
    assert cost.drivers == ("heating_capacity_kw",) and cost.price_year == 2013


def test_applicability_follows_current_heating(renovations):
    candidate = renovations.get("install_heat_pump.air_water")
    construction = Catalogue.load().get("mf_se02").construction_set
    for carrier in ("district_heat", "electric_direct", "fuel", "heat_pump", None):
        assert candidate.applies_to(construction, heating=carrier)
    limited = HeatingSwap("ground", from_heating=("fuel",))
    assert not limited.applies_to(construction, heating="district_heat")
    assert limited.applies_to(construction, heating=None)


def test_payload_round_trips_and_rejects_unknown_values():
    payload = HeatingSwap("air_water", from_heating=("fuel",), basis="b")
    assert HeatingSwap(**{k: v for k, v in payload.to_dict().items() if k != "kind"}) == payload
    with pytest.raises(ValueError):
        HeatingSwap("air_air")
    with pytest.raises(ValueError):
        HeatingSwap("air_water", from_heating=("gas",))
    with pytest.raises(ValueError):
        Product("p", "d", "heating_capacity_kw", "kWh")


def test_heat_pump_package_selects_it(renovations):
    package = renovations.package("heat_pump")
    construction = Catalogue.load().get("sf_se02").construction_set
    selection = package.select(renovations, construction, heating="electric_direct")
    assert selection.candidate_ids == ("install_heat_pump.air_water",)


def test_heating_swap_is_exported():
    import epsm_data
    from epsm_data import renovation
    from epsm_data.renovation.candidates import HeatingSwap

    assert renovation.HeatingSwap is HeatingSwap
    assert epsm_data.renovation.HeatingSwap is HeatingSwap
