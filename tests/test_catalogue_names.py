"""Names in the catalogue must tell records apart without their IDs."""

import re
from collections import Counter

import pytest

from epsm_data.domain import BuildingElement as Role
from epsm_data.io import read_dataset_json

SECTIONS = {
    "materials": "epsm_material_name",
    "layers": "name",
    "components": "name",
    "elements": "name",
    "construction_sets": "name",
}
# Wording that only the people who built the catalogue would understand.
INTERNAL = re.compile(r"_|TABULA|\bSE\.\d|representative|created|\b(existing|standard|advanced)$|\b(?=\w*[a-f])(?=\w*\d)[0-9a-f]{6}\b", re.I)


@pytest.fixture(scope="module")
def data():
    return read_dataset_json("lod2", "catalogue.json")


@pytest.mark.parametrize("section, field", SECTIONS.items())
def test_every_record_has_its_own_name(data, section, field):
    names = [record.get(field) for record in data[section].values()]
    assert all(names)
    assert [name for name, count in Counter(names).items() if count > 1] == []


@pytest.mark.parametrize("section, field", list(SECTIONS.items())[:4])
def test_names_use_plain_words(data, section, field):
    assert [record[field] for record in data[section].values() if INTERNAL.search(record[field])] == []


def test_a_construction_is_not_named_after_its_role_alone(data):
    roles = {role.value.replace("_", " ").lower() for role in Role}
    assert [e["name"] for e in data["elements"].values() if e["name"].lower() in roles] == []


def test_thicknesses_in_layer_names_match_the_layers(data):
    for layer in data["layers"].values():
        stated = re.search(r", ([\d.]+) mm", layer["name"])
        if stated:
            assert float(stated[1]) == pytest.approx(layer["materials"][0]["thickness"] * 1000, abs=0.05), layer["name"]
