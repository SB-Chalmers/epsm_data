"""Test the library boundary, portable records, and meaningful construction cases."""

import json
import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import pytest

from epsm_data import Catalogue
from epsm_data.catalogue import (
    archetype_from_dict,
    archetype_to_dict,
    build_archetype,
    export_nominal_constructions,
    validate_nominal_handover,
)
from epsm_data.domain import BuildingElement, RenovationEvent

ROOT = Path(__file__).resolve().parents[1]


def test_base_import_without_optional_dependencies():
    script = """
import importlib.abc
import sys

class BlockOptional(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split(".")[0] in {
            "pandas", "openpyxl", "requests", "certifi", "matplotlib", "networkx",
            "pyvis", "sqlalchemy", "epsm_core", "pipelines", "ARCHIVE",
        }:
            raise ImportError("optional dependency blocked: " + fullname)

sys.meta_path.insert(0, BlockOptional())
import epsm_data
assert not hasattr(epsm_data, "run_build_baseline")
from epsm_data import Catalogue
assert Catalogue.load().summary()["slot_count"] == 228
"""
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            script,
        ],
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(ROOT / "src")},
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def test_roundtrip_preserves_ids_history_and_physics(archetype):
    before = archetype.construction_set
    after = replace(before, version_id=uuid4(), valid_from_year=2030)
    event = RenovationEvent(
        "example.windows",
        2030,
        "user",
        (),
        (),
        before.version_id,
        after.version_id,
        cost_sek=1000,
        embodied_carbon_delta=20,
    )
    changed = archetype.with_renovation(event, after)
    restored = archetype_from_dict(json.loads(json.dumps(archetype_to_dict(changed))))
    assert restored == changed
    assert restored.envelope_u_values == archetype.envelope_u_values
    assert archetype.renovation_log == ()
    assert restored.current_year == 2030


def composite_spec(fractions):
    layer = {"material_id": ["a", "b"], "thickness": 0.2}
    if fractions is not None:
        layer["area_fraction"] = fractions
    return {
        "archetype_id": "COMPOSITE",
        "display_name": "Composite example",
        "construction_year": 1960,
        "building_typology": "multi_family",
        "elements": {
            "EXT_WALL": {
                "components": [
                    {"shearing_layer": "Skin", "layers": [layer]},
                    {
                        "shearing_layer": "Structure",
                        "layers": [
                            {"material_id": "a", "thickness": 0.1},
                        ],
                    },
                ]
            }
        },
    }


def materials(archetype):
    a = archetype.construction_set.elements[BuildingElement.EXT_WALL].components[0].layers[0]
    a = a.layer.materials[0].material
    return {"a": a, "b": replace(a, name="Other", conductivity=0.2, density=800)}


@pytest.mark.parametrize("fractions", [None, [1.0], [0.5, 0.4], [-0.1, 1.1], [float("nan"), 1]])
def test_invalid_composites_are_rejected(archetype, fractions):
    with pytest.raises(ValueError):
        build_archetype(composite_spec(fractions), materials=materials(archetype))


def test_unknown_material_is_not_resolved_implicitly():
    with pytest.raises(KeyError):
        build_archetype(composite_spec([0.5, 0.5]), materials={})


def test_thermal_results_and_unique_layer_ids(archetype):
    arch = build_archetype(composite_spec([0.5, 0.5]), materials=materials(archetype))
    element = arch.construction_set.elements[BuildingElement.EXT_WALL]
    layers = [slot.layer for c in element.components for slot in c.layers]
    assert len({layer.layer_code for layer in layers}) == 2
    expected = 1 / (0.17 + 0.2 / 0.15 + 0.1 / 0.1)
    assert element.u_value == pytest.approx(expected)
    assert archetype_from_dict(archetype_to_dict(arch)) == arch


def test_invalid_record_version_and_role(archetype):
    payload = archetype_to_dict(archetype)
    payload["format_version"] = 999
    with pytest.raises(ValueError):
        archetype_from_dict(payload)
    payload = archetype_to_dict(archetype)
    payload["archetype"]["construction_set"]["elements"]["EXT_WALL"]["application"] = "ROOF"
    with pytest.raises(ValueError):
        archetype_from_dict(payload)


def test_surface_resistances_come_from_the_element_module():
    from epsm_data.domain.element import surface_resistances

    assert surface_resistances(BuildingElement.EXT_WALL) == (0.13, 0.04)
    assert surface_resistances(BuildingElement.INTERMEDIATE_FLOOR) == (0.13, 0.13)


def test_roles_can_be_looked_up_by_name_or_enum():
    elements = Catalogue.load().get("mf_se02", state="existing").construction_set.elements
    assert elements["EXT_WALL"] is elements[BuildingElement.EXT_WALL]
    assert "WINDOW" in elements and BuildingElement.WINDOW in elements
    assert "NOT_A_ROLE" not in elements and elements.get("NOT_A_ROLE") is None
    with pytest.raises(KeyError):
        elements["NOT_A_ROLE"]


def test_envelope_u_values_use_role_names():
    values = Catalogue.load().get("mf_se02", state="existing").envelope_u_values
    assert {"EXT_WALL", "TOP_FLOOR", "WINDOW"} <= set(values)
    assert all(key == key.upper() for key in values)


def test_handover_supplies_the_catalogue_metadata():
    catalogue = Catalogue.load()
    bundle = catalogue.handover("mf_se02", state="existing")
    assert validate_nominal_handover(bundle) == {"honeybee": True, "core": True}
    assert bundle == export_nominal_constructions(
        catalogue.get("mf_se02", state="existing"),
        metadata=catalogue.nominal_metadata("mf_se02", state="existing"),
    )
    assert catalogue.handover("mf_se07")["roles"]
    with pytest.raises(ValueError, match="SE.07 has no renovation states"):
        catalogue.handover("mf_se07", state="existing")
    assert repr(catalogue).startswith("Catalogue(id='epsm-lod2', archetypes=")


@pytest.mark.parametrize("old", [
    "classification", "library", "nominal", "operations", "serialization",
    "thermal", "thermal.boundary_conditions",
])
def test_old_module_paths_are_gone(old):
    import importlib

    with pytest.raises(ModuleNotFoundError):
        importlib.import_module(f"epsm_data.{old}")


def test_current_paths_do_not_warn():
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        import epsm_data.catalogue.keys  # noqa: F401
        from epsm_data.catalogue import validate_nominal_handover  # noqa: F401


def test_docs_era_table_matches_era_boundaries():
    import re
    from pathlib import Path

    from epsm_data.catalogue.keys import ERAS

    text = (Path(__file__).resolve().parents[1] / "docs" / "catalogue.md").read_text(encoding="utf-8")
    rows = dict(re.findall(r"^\| (SE\.0\d) \| ([^|]+?) \|$", text, flags=re.MULTILINE))
    expected = {}
    for era, (start, end) in ERAS.items():
        if start == 1:
            expected[era] = f"up to {end}"
        elif end is None:
            expected[era] = f"{start} onwards"
        else:
            expected[era] = f"{start}–{end}"
    assert rows == expected


def test_top_level_is_the_short_list_and_printouts_suggest_a_next_step():
    import epsm_data
    from epsm_data import Catalogue, RenovationCatalogue

    assert set(epsm_data.__all__) == {
        "Archetype",
        "Catalogue",
        "Component",
        "ConstructionSet",
        "Element",
        "EnvironmentalFactor",
        "HVACTemplate",
        "Layer",
        "Material",
        "OperatingProfile",
        "RenovationCatalogue",
        "RenovationMeasure",
        "__version__",
    }
    assert not hasattr(epsm_data, "RenovationCandidate")
    catalogue = Catalogue.load()
    renovations = RenovationCatalogue.load(catalogue)
    for text in (repr(catalogue), repr(renovations)):
        assert "; try ." in text and len(text) <= 160 and "\n" not in text


def test_record_types_print_one_short_line_with_a_next_step():
    from epsm_data import Catalogue, EnvironmentalFactor

    catalogue = Catalogue.load()
    construction_set = catalogue.get(catalogue.ids()[0]).construction_set
    element = next(iter(construction_set.elements.values()))
    component = element.components[0]
    layer = component.layers[0].layer
    material = layer.materials[0].material
    records = [
        construction_set,
        element,
        component,
        layer,
        material,
        EnvironmentalFactor(1.5, "kg", "A1-A3", "x" * 400),
    ]
    for record in records:
        text = repr(record)
        assert "; try ." in text and len(text) <= 160 and "\n" not in text, text
