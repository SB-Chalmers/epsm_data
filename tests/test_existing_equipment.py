import pytest

from epsm_data import Catalogue
from epsm_data.lifecycle import load_end_of_life_factors
from epsm_data.renovation import Product, RenovationCatalogue


@pytest.fixture(scope="module")
def renovations():
    return RenovationCatalogue.load(Catalogue.load())


def test_existing_heat_generators_are_per_kw_products(renovations):
    products = renovations.existing_equipment()
    generators = [p for i, p in products.items() if i.startswith("heat_generator.")]
    assert len(generators) == 5
    for product in products.values():
        assert isinstance(product, Product)
        assert str(product.driver) == "heating_capacity_kw" and product.unit == "kW"
    for product in generators:
        assert product.mass_kg_per_unit > 0 and "assumption" in product.basis
        assert product.boverket_id in renovations.boverket_resources


def test_existing_generators_have_production_and_end_of_life_factors(renovations):
    factors = load_end_of_life_factors()
    for product in renovations.existing_equipment().values():
        if product.boverket_id:
            assert factors.get(product.boverket_id) is not None
        else:
            modules = product.carbon_reference.modules
            assert all(modules[m] is not None for m in ("A1A3", "C1", "C2", "C3", "C4"))


@pytest.mark.parametrize(("carrier", "fuel", "expected"), [
    ("district_heat", None, "heat_generator.district_heating_substation"),
    ("electric_direct", None, "heat_generator.electric_boiler"),
    ("fuel", None, "heat_generator.boiler_oil"),
    ("fuel", "gas", "heat_generator.boiler_gas"),
    ("fuel", "biomass", "heat_generator.boiler_biomass"),
    ("heat_pump", None, "heat_pump.air_water_unit"),
])
def test_carrier_maps_to_an_existing_generator(renovations, carrier, fuel, expected):
    product_id = renovations.existing_heat_generator(carrier, fuel)
    assert product_id == expected
    assert product_id in renovations.existing_equipment()


@pytest.mark.parametrize(("carrier", "fuel"), [
    ("steam", None), ("fuel", "coal"), ("district_heat", "oil"),
])
def test_unknown_carriers_and_fuels_raise(renovations, carrier, fuel):
    with pytest.raises(ValueError):
        renovations.existing_heat_generator(carrier, fuel)
