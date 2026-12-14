"""The catalogue hands out each configuration's weather shell as a roof element."""

from epsm_data import Catalogue
from epsm_data.domain import BuildingElement


def test_weather_shell_is_the_recorded_roof_element():
    catalogue = Catalogue.load()
    shell = catalogue.weather_shell("mf_se02", state="existing")
    assert shell.application == BuildingElement.ROOF
    metadata = catalogue.nominal_metadata("mf_se02", state="existing")["weather_shell"]
    layers = [slot.layer for component in shell.components for slot in component.layers]
    assert [layer.thickness for layer in layers] == [
        layer["thickness_m"] for layer in metadata["layers"]
    ]
    # SE.07 has one configuration and no named state.
    assert catalogue.weather_shell("mf_se07").application == BuildingElement.ROOF


def test_configuration_without_weather_shell_returns_none():
    catalogue = Catalogue.load()
    catalogue._data["archetypes"]["mf_se02"]["states"]["existing"].pop(
        "weather_shell_element_id"
    )
    assert catalogue.weather_shell("mf_se02", state="existing") is None
