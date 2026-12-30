"""Use-stage values of the renovation catalogue: sourced, assumed or missing, never zero."""

import json

import pytest

from epsm_data import Catalogue, RenovationCatalogue
from epsm_data.lifecycle import IncompleteValueError, load_use_stage
from epsm_data.lifecycle.use_stage import UseStageActivity


def test_every_catalogue_candidate_has_an_entry():
    renovations = RenovationCatalogue.load(Catalogue.load())
    ids = {candidate.candidate_id for candidate in renovations}
    values = load_use_stage()
    assert set(values.candidates) == ids


def test_heat_pump_service_is_the_dea_line():
    values = load_use_stage()
    per_unit, per_kw = values.activities("install_heat_pump.air_water")
    assert (per_unit.driver, per_kw.driver) == ("building", "heating_capacity_kw")
    eur = 11.0671
    # Fixed O&M (other): 350 EUR/y at 7 kW and 3600 EUR/y at 320 kW.
    for kw, expected in ((7, 350), (320, 3600)):
        assert per_unit.cost + per_kw.cost * kw == pytest.approx(expected * eur, rel=1e-3)
    assert per_unit.kgco2e is None  # the source gives no carbon
    entry = values.get("install_heat_pump.air_water")
    assert entry.status == "sourced" and "CC BY 4.0" in entry.source.licence


def test_missing_entries_raise_and_assumed_ones_say_so():
    values = load_use_stage()
    assert "upgrade_ventilation.ftx_080" in values.missing
    with pytest.raises(IncompleteValueError, match="not in the dataset yet"):
        values.activities("upgrade_ventilation.ftx_080")
    wall = values.get("insulate_wall.stone_wool_200")
    assert wall.activities == () and wall.status == "assumed"
    assert "EPSM assumption" in wall.note
    with pytest.raises(KeyError):
        values.get("unknown.candidate")


def test_water_price_is_sourced_and_carbon_missing():
    water = load_use_stage().water
    assert water.price_per_m3 == pytest.approx(116027 / 2000 / 1.25, abs=0.01)
    assert water.price_status == "sourced"
    assert water.kgco2e_per_m3 is None and water.carbon_status == "missing"


def test_activities_are_checked():
    with pytest.raises(ValueError, match="module"):
        UseStageActivity("B4", "building", 1.0, 1.0)
    with pytest.raises(ValueError):
        UseStageActivity("B2", "windows", 1.0, 1.0)
    with pytest.raises(ValueError, match="carbon, cost or both"):
        UseStageActivity("B2", "building", None, None)
    activity = UseStageActivity("B5", "element_area_m2", 2.0, None, interval_years=15)
    assert UseStageActivity(**json.loads(json.dumps(activity.to_dict()))) == activity


def test_loader_reads_another_file_and_values_print_one_short_line(tmp_path):
    import json

    from epsm_data.io import dataset_file
    from epsm_data.lifecycle import load_use_stage

    data = json.loads(dataset_file("lifecycle", "use_stage.json").read_text(encoding="utf-8"))
    kept = sorted(data["candidates"])[:2]
    data["candidates"] = {key: data["candidates"][key] for key in kept}
    other = tmp_path / "use_stage.json"
    other.write_text(json.dumps(data), encoding="utf-8")
    values = load_use_stage(other)
    assert values.candidates == tuple(kept)
    for shown in (repr(values), repr(load_use_stage())):
        assert "\n" not in shown and len(shown) <= 160
        assert shown.endswith("use .activities(candidate_id))")
