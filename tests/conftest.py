"""Shared test fixtures: a small synthetic archetype built entirely offline."""

import pytest

from epsm_data import Material
from epsm_data.catalogue import build_archetype
from epsm_data.domain import EmbodiedCarbon, Roughness


def make_example():
    """Return an illustrative archetype with explicitly synthetic material data."""
    carbon = EmbodiedCarbon(
        name="Synthetic carbon example",
        resource_id="example:carbon",
        boverket_name="Synthetic example, not a Boverket resource",
        A1_A3_conservative=0.2,
        A1_A3_typical=0.15,
        A4_transport=0.01,
        A5_conservative=0.01,
        conservative_factor=1.3,
        conversion_factor=400,
        technical_service_life="50",
        biogenic_carbon=0,
    )
    board = Material(
        name="Example board",
        json_id="example:board",
        boverket_id="",
        material_type="EnergyMaterial",
        roughness=Roughness.MEDIUM_ROUGH,
        density=400,
        specific_heat=1200,
        thermal_absorptance=0.9,
        solar_absorptance=0.6,
        visible_absorptance=0.6,
        conductivity=0.1,
        embodied_carbon=carbon,
    )
    return build_archetype(
        {
            "archetype_id": "EXAMPLE_1960",
            "display_name": "Illustrative reference",
            "construction_year": 1960,
            "building_typology": "multi_family",
            "elements": {
                "EXT_WALL": {
                    "components": [
                        {
                            "shearing_layer": "Skin",
                            "layers": [
                                {"material_id": "board", "thickness": 0.2},
                            ],
                        }
                    ]
                },
                "WINDOW": {"u_value": 2.5, "shgc": 0.7},
            },
        },
        materials={"board": board},
    )


@pytest.fixture
def archetype():
    return make_example()


# Synthetic stand-ins for EPD values. EPD International's terms do not allow EPD data
# to be redistributed, so tests never use the real figures.
SYNTHETIC_EPD = {
    "EPD-IES-0005222:003": ({"A1A3": 5.0}, 1000),
    "EPD-IES-0013025:003": ({"A1A3": 3.0, "A4": 0.2, "A5": 0.1}, 2),
    "S-P-07034": ({"A1A3": 4.0}, 1),
    "EPD-IES-0014428": ({"A1A3": 6.0}, 1),
}


@pytest.fixture(autouse=True)
def _isolated_epd_folder(tmp_path_factory, monkeypatch):
    """Point resolved EPD values at an empty folder, never the user's own cache."""
    from epsm_data.sources.epd import ENV_VAR

    monkeypatch.setenv(ENV_VAR, str(tmp_path_factory.mktemp("epd")))


@pytest.fixture
def resolved_epds(tmp_path, monkeypatch):
    """Resolve the packaged EPD references with synthetic values; return the folder."""
    from epsm_data.sources.epd import ENV_VAR, save_resolved

    folder = tmp_path / "epd-resolved"
    for identifier, (modules, per_declared_unit) in SYNTHETIC_EPD.items():
        save_resolved(identifier, modules, per_declared_unit=per_declared_unit, directory=folder)
    monkeypatch.setenv(ENV_VAR, str(folder))
    return folder
