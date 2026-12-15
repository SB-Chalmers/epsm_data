"""Researchers copy cost_model.json or end_of_life.json, edit rows and load the copy.

These tests edit copies the way the guides suggest and check that a broken copy is
refused with a message naming the row, and that an edited value reaches the results.
"""

import copy
import json
from importlib.resources import files

import pytest

from epsm_data import Catalogue
from epsm_data.lifecycle import load_end_of_life_factors
from epsm_data.renovation import RenovationCatalogue, load_cost_model


def _packaged(package, name):
    return json.loads(files(package).joinpath(name).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def cost_rows():
    return _packaged("epsm_data.datasets.renovation", "cost_model.json")


@pytest.fixture(scope="module")
def end_of_life_rows():
    return _packaged("epsm_data.datasets.lifecycle", "end_of_life.json")


@pytest.fixture(scope="module")
def renovations():
    return RenovationCatalogue.load(Catalogue.load())


def _write(tmp_path, data, name="copy.json"):
    path = tmp_path / name
    path.write_text(json.dumps(data))
    return path


def test_an_edited_labour_price_reaches_the_estimate(tmp_path, cost_rows, renovations):
    candidate = renovations.get("insulate_roof.attic_cellulose_300")
    before = load_cost_model().estimate(candidate)
    edited = copy.deepcopy(cost_rows)
    labour = next(row for row in edited["price_factors"] if row["key"] == "labour.hour")
    labour["value"] *= 2
    after = load_cost_model(_write(tmp_path, edited)).estimate(candidate)
    rates = [{i.category: i.rate for i in e.items} for e in (before, after)]
    assert rates[0]["labour"] > 0
    assert rates[1]["labour"] == pytest.approx(2 * rates[0]["labour"])
    # materials and plant keep their price; overhead follows the larger total
    for category in ("material", "plant"):
        assert rates[1][category] == rates[0][category]
    assert rates[1]["overhead"] > rates[0]["overhead"]


@pytest.mark.parametrize(
    "edit, message",
    [
        (lambda d: d["price_factors"][0].update(source="nowhere"), "not in the sources"),
        (lambda d: d["price_factors"][0].update(centre="snacks"), "unknown cost centre"),
        (lambda d: d["price_factors"][0].update(status="guessed"), "status must be"),
        (lambda d: d["measures"][0].update(work_type="no_such_work"), "unknown work type"),
        (
            lambda d: d["existing_equipment"].update(removal_work_type="no_such_work"),
            "Unknown removal work type",
        ),
        (
            lambda d: d["existing_equipment"]["products"][0]["replacement"].update(
                source="nowhere"
            ),
            "not in the sources",
        ),
        (
            lambda d: d["existing_equipment"]["products"][0].update(unit="m2"),
            "unit must be 'kW' or 'item'",
        ),
    ],
)
def test_a_broken_cost_model_copy_is_refused(tmp_path, cost_rows, edit, message):
    edited = copy.deepcopy(cost_rows)
    edit(edited)
    with pytest.raises(ValueError, match=message):
        load_cost_model(_write(tmp_path, edited))


def test_unknown_price_factors_are_refused_by_name():
    model = load_cost_model()
    with pytest.raises(KeyError, match="No price factor 'labour.minute'"):
        model.factor("labour.minute")


def test_an_edited_end_of_life_factor_is_read_back(tmp_path, end_of_life_rows):
    edited = copy.deepcopy(end_of_life_rows)
    row = edited["factors"][0]
    row["c4_kgco2e_per_kg"] = 0.5
    factors = load_end_of_life_factors(_write(tmp_path, edited))
    entry = factors.get(row["boverket_id"])
    assert entry.modules["C4"].value_kgco2e_per_kg == 0.5
    assert set(entry.modules) == {"C1", "C2", "C3", "C4"}
    assert entry.total_kgco2e_per_kg == pytest.approx(
        sum(v.value_kgco2e_per_kg for v in entry.modules.values())
    )
    for alias in row.get("also_for", ()):
        assert factors.get(alias) is entry


@pytest.mark.parametrize(
    "edit, message",
    [
        (lambda d: d.update(schema_version=2), "Unsupported end-of-life schema"),
        (lambda d: d["factors"][0].update(source="nowhere"), "Unknown source"),
        (lambda d: d["factors"][0].update(c4_kgco2e_per_kg=-0.1), "non-negative"),
        (lambda d: d["factors"][0].update(status="guessed"), "status must be"),
        (lambda d: d["factors"].append(dict(d["factors"][0])), "More than one"),
    ],
)
def test_a_broken_end_of_life_copy_is_refused(tmp_path, end_of_life_rows, edit, message):
    edited = copy.deepcopy(end_of_life_rows)
    edit(edited)
    with pytest.raises(ValueError, match=message):
        load_end_of_life_factors(_write(tmp_path, edited))
