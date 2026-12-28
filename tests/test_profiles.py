"""Shared physical graph, safe editing, renovation and source input boundaries."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from epsm_data import HVACTemplate, OperatingProfile
from epsm_data.profiles import load_operating_profile


def test_selection_keeps_sveby_and_ben_dhw_separate():
    from epsm_data.profiles import select_dhw_profile, select_operating_profile

    residential = select_operating_profile("multi_family")
    assert residential.values["use"]["dhw_kwh_m2_year"] == 21
    ben = select_dhw_profile("multi_family", purpose="epc_normal_use")
    assert ben.values["dhw_kwh_m2_year"] == 25
    assert ben.values["area_basis"] == "Atemp"
    assert ben.values["source_locator"]
    assert "production efficiency" in ben.values["energy_boundary"]
    assert OperatingProfile.from_dict(json.loads(json.dumps(ben.to_dict()))) == ben
    with pytest.raises(TypeError):
        select_dhw_profile("multi_family")


@pytest.mark.parametrize("era, setpoint", [("SE.01", 22.2), ("SE.02", 22.6), ("SE.05", 23.0), ("SE.07", 23.0)])
def test_measured_use_substitutes_betsi_setpoints_by_era(era, setpoint):
    from epsm_data.profiles import select_operating_profile

    sveby = select_operating_profile("multi_family")
    measured = select_operating_profile("multi_family", standard="measured", era=era)
    assert measured.values["use"]["heating_setpoint_c"] == setpoint
    assert sveby.values["use"]["heating_setpoint_c"] == 21.0
    assert measured.profile_id == f"epsm.measured_use.v1.multi_family.{era}"
    assert measured.values["measured_use"]["base_profile_id"] == sveby.profile_id
    assert measured.values["measured_use"]["ventilation"]["S"]["total_air_change_ach"] == 0.39
    unchanged = {k: v for k, v in measured.values["use"].items() if k != "heating_setpoint_c"}
    assert unchanged == {k: v for k, v in sveby.values["use"].items() if k != "heating_setpoint_c"}
    assert OperatingProfile.from_dict(json.loads(json.dumps(measured.to_dict()))) == measured


def test_measured_office_ventilation_and_explicit_selection_rules():
    from epsm_data.profiles import available_operating_profiles, select_operating_profile

    office = select_operating_profile("office", standard="measured")
    assert office.values["use"]["mechanical_vent_l_s_m2"] == 1.6
    assert (office.values["operation_inputs"]["ventilation_start_hour"],
            office.values["operation_inputs"]["ventilation_hours"]) == (6, 14)
    profile = select_operating_profile("single_family", standard="measured")
    assert profile.values == select_operating_profile("single_family").values
    assert "no value adopted" in profile.notes[-1]
    with pytest.raises(ValueError, match="requires an era"):
        select_operating_profile("multi_family", standard="measured")
    with pytest.raises(ValueError, match="does not vary with era"):
        select_operating_profile("multi_family", era="SE.01")
    assert "measured_use_v1" not in available_operating_profiles()


def test_measured_internal_gains_are_an_opt_in_office_value():
    from epsm_data.profiles import select_operating_profile

    sveby = select_operating_profile("office")
    gains = select_operating_profile("office", internal_gains="measured")
    assert sveby.values["use"]["business_electricity_kwh_m2_year"] == 50
    assert gains.values["use"]["business_electricity_kwh_m2_year"] == 57.1
    assert gains.values["use"]["available_heat_fraction"] == sveby.values["use"]["available_heat_fraction"]
    assert gains.profile_id.endswith(".measured_gains")
    assert gains.values["measured_internal_gains"]["status"] == "not_cohort_tested"
    both = select_operating_profile("office", standard="measured", internal_gains="measured")
    assert both.values["use"]["mechanical_vent_l_s_m2"] == 1.6
    assert both.values["use"]["business_electricity_kwh_m2_year"] == 57.1
    for building_type in ("single_family", "multi_family", "school", "preschool"):
        profile = select_operating_profile(building_type, internal_gains="measured")
        assert profile.values == select_operating_profile(building_type).values
        assert "none adopted" in profile.notes[-1]
    with pytest.raises(ValueError, match="internal_gains"):
        select_operating_profile("office", internal_gains="metered")


@pytest.mark.parametrize("building_type, airing, circulation", [
    ("multi_family", 3.6, 25 / 3), ("single_family", 3.6, 20 / 3), ("school", 4.0, None), ("office", 0.0, None)])
def test_epc_comparison_terms_follow_their_sources(building_type, airing, circulation):
    from epsm_data.profiles import select_epc_comparison_terms

    values = select_epc_comparison_terms(building_type, municipality_code="1485").values
    assert values["window_airing_kwh_m2_year"] == pytest.approx(airing)
    assert values["hot_water_circulation_kwh_m2_year"] == pytest.approx(circulation)
    assert values["window_airing_source_locator"] and values["hot_water_circulation_source_locator"]


def test_epc_comparison_scales_only_housing_airing_by_fgeo():
    from epsm_data.profiles import load_standard_record, select_epc_comparison_terms

    table = load_standard_record("fgeo_bfs_2026_9")["fgeo_by_municipality"]
    assert len(table) == 290 and (table["2584"], table["1280"]) == (1.8, 0.8)
    kiruna = select_epc_comparison_terms("multi_family", municipality_code="2584")
    assert kiruna.values["window_airing_kwh_m2_year"] == pytest.approx(7.2)
    assert select_epc_comparison_terms("school").values["fgeo"] is None
    for municipality_code in (None, "9999"):
        with pytest.raises(ValueError, match="municipality code"):
            select_epc_comparison_terms("multi_family", municipality_code=municipality_code)
    with pytest.raises(ValueError, match="Unsupported"):
        select_epc_comparison_terms("hospital")


@pytest.mark.parametrize(
    "building_type,name",
    [
        ("single_family", "sveby_residential_v2"),
        ("multi_family", "sveby_residential_v2"),
        ("office", "sveby_office_v1"),
        ("school", "sveby_school_v1"),
        ("preschool", "sveby_preschool_v1"),
    ],
)
def test_supported_selection_and_requirements(building_type, name):
    from epsm_data.profiles import select_operating_profile

    profile = select_operating_profile(building_type)
    assert profile.profile_id == load_operating_profile(name).profile_id
    assert building_type in profile.values["applicability"]["building_types"]
    assert "load_reference_area_m2" in profile.values["requirements"]
    if building_type in ("office", "school", "preschool"):
        assert "calendar" in profile.values["requirements"]
    if building_type == "single_family":
        assert any("fallback" in note.lower() for note in profile.notes)


def test_unsupported_selections_do_not_silently_choose_generic():
    from epsm_data.profiles import select_dhw_profile, select_operating_profile

    for kwargs in (
        {"building_type": "hotel"},
        {"building_type": "office", "version": "2"},
        {"building_type": "office", "standard": "unknown"},
    ):
        with pytest.raises(ValueError):
            select_operating_profile(**kwargs)
    for kwargs in (
        {"building_type": "hotel", "purpose": "epc_normal_use"},
        {"building_type": "office", "purpose": "actual_use"},
        {"building_type": "office", "purpose": "epc_normal_use", "version": "2"},
    ):
        with pytest.raises(ValueError):
            select_dhw_profile(**kwargs)


def test_profile_index_and_inputs_are_independent_and_immutable():
    from epsm_data.profiles import available_operating_profiles

    index = available_operating_profiles()
    assert set(index) == {
        "sveby_residential_v2",
        "sveby_office_v1",
        "sveby_school_v1",
        "sveby_preschool_v1",
        "generic_other",
    }
    with pytest.raises(TypeError):
        index["other"] = index["generic_other"]
    with pytest.raises(TypeError):
        index["sveby_office_v1"].values["operation_inputs"]["occupant_density_per_m2"] = 2
    detached = index["sveby_office_v1"].to_dict()
    detached["values"]["operation_inputs"]["occupant_density_per_m2"] = 2
    assert (
        available_operating_profiles()["sveby_office_v1"].values["operation_inputs"][
            "occupant_density_per_m2"
        ]
        == 0.05
    )
    assert "screening" in " ".join(index["generic_other"].notes)


def test_profile_inspection_is_bounded_and_has_no_io(monkeypatch):
    import epsm_data.io as data_io

    profile = OperatingProfile("\\n😀" * 1000, {"large": list(range(1000))})
    monkeypatch.setattr(
        data_io, "files", lambda *args: pytest.fail("representation read resources")
    )
    for text in (repr(profile), str(profile)):
        assert len(text) <= 160
        assert "\n" not in text
        assert "OperatingProfile" in text
    assert profile.summary()["profile_id"] == profile.profile_id


def test_profile_selection_works_without_core_epsm_or_import_time_reads():
    import epsm_data

    code = """
import importlib.abc
import importlib.resources
import sys
class BlockConsumers(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in ('epsm_core', 'epsm'):
            raise AssertionError('Consumer import: ' + fullname)
sys.meta_path.insert(0, BlockConsumers())
original = importlib.resources.files
def denied(*args, **kwargs):
    raise AssertionError('Import-time resource read')
importlib.resources.files = denied
import epsm_data
importlib.resources.files = original
import epsm_data.io
import epsm_data.profiles
epsm_data.io.files = original
assert epsm_data.profiles.select_operating_profile('school').values['reference_active_days'] == 220
assert epsm_data.profiles.select_dhw_profile('single_family', purpose='epc_normal_use').values['dhw_kwh_m2_year'] == 20
"""
    environment = {**os.environ, "PYTHONPATH": str(Path(epsm_data.__file__).parent.parent)}
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, env=environment
    )
    assert result.returncode == 0, result.stderr


def test_source_loader_rejects_wrong_identity(monkeypatch):
    import epsm_data.io as data_io
    import epsm_data.profiles as profiles

    class Resource:
        def joinpath(self, *args):
            return self

        def read_text(self, **kwargs):
            return json.dumps({"profile_id": "wrong", "source_uri": "test:source"})

    monkeypatch.setattr(data_io, "files", lambda *args: Resource())
    with pytest.raises(ValueError, match="source identity"):
        profiles.load_standard_record("sveby_office_v1")


def test_existing_clock_and_zone_definitions_are_preserved():
    from epsm_data.profiles import select_operating_profile

    office = select_operating_profile("office").values
    assert office["operation_inputs"]["occupancy_start_hour"] == 8
    assert office["operation_inputs"]["occupancy_hours"] == 9
    assert office["operation_inputs"]["ventilation_start_hour"] == 7
    assert office["operation_inputs"]["ventilation_hours"] == 12
    school = select_operating_profile("school").values
    assert school["operation_inputs"]["mechanical_vent_l_s_m2"] == 3
    assert school["operation_inputs"]["service_mechanical_vent_l_s_m2"] == 0.35
    assert school["completion_inputs"]["operating_start_hour"] == 7
    assert school["completion_inputs"]["occupancy_start_hour"] == 9


@pytest.mark.parametrize(
    "name",
    [
        "sveby_residential_v2",
        "sveby_office_v1",
        "sveby_school_v1",
        "sveby_preschool_v1",
        "dhw_epc_normal_use_v1",
        "generic_other",
    ],
)
def test_named_operating_profiles_are_independent_plain_data(name):
    profile = load_operating_profile(name)
    assert OperatingProfile.from_dict(json.loads(json.dumps(profile.to_dict()))) == profile
    assert profile.source_references
    with pytest.raises(TypeError):
        profile.values["profile_id"] = "bad"


def test_hvac_template_rejects_nonportable_values():
    with pytest.raises(ValueError):
        HVACTemplate("bad", {"recovery": float("nan")})


def test_preschool_follows_sveby_table_2_1():
    from epsm_data.profiles import select_operating_profile

    values = select_operating_profile("preschool").values
    inputs, hours = values["operation_inputs"], values["completion_inputs"]
    assert values["reference_active_days"] == 47 * 5
    assert values["use"]["heating_setpoint_c"] == 22
    assert (inputs["mechanical_vent_l_s_m2"], hours["ventilation_hours"]) == (2.5, 12)
    # The source prints the yearly electricity these gains add up to: 14.1 and 23.5 kWh/m2.
    days = values["reference_active_days"] * hours["operating_hours"] / 1000
    assert (inputs["lighting_gain_w_m2"] + inputs["equipment_gain_w_m2"]) * days == pytest.approx(14.1)
    kitchen = inputs["kitchen_lighting_gain_w_m2"] + inputs["kitchen_equipment_gain_w_m2"]
    assert kitchen * days == pytest.approx(23.5)
    assert hours["base_hours"] + hours["boost_hours"] == hours["ventilation_hours"]
    assert "10 h/day" in values["source_conflicts"]["ventilation_hours"]


@pytest.mark.parametrize("building_type", ["school", "preschool"])
def test_measured_use_describes_the_school_day(building_type):
    from epsm_data.profiles import load_standard_record, select_operating_profile

    normal = select_operating_profile(building_type)
    measured = select_operating_profile(building_type, standard="measured")
    assert measured.values["use"] == normal.values["use"]
    assert measured.values["operation_inputs"] == normal.values["operation_inputs"]
    shapes = measured.values["completion_inputs"]["day_shapes"]
    assert set(shapes) == {"people", "lighting", "equipment"}
    for shape in shapes.values():
        assert len(shape["in_use"]) == 24 and max(shape["in_use"]) == 1
    assert "no value adopted" in measured.notes[-2]
    assert "EPSM assumptions" in measured.notes[-1]
    assert OperatingProfile.from_dict(json.loads(json.dumps(measured.to_dict()))) == measured
    assert load_standard_record("school_day_v1")["lower_setpoint"]["applied_by_default"] is False


@pytest.mark.parametrize("standard", ["sveby", "measured"])
def test_night_and_closed_day_setpoints_are_separate_choices(standard):
    from epsm_data.profiles import select_operating_profile

    night = select_operating_profile("school", standard=standard, night_setpoint_c=18)
    assert night.values["use"]["night_setpoint_c"] == 18
    assert "closed_setpoint_c" not in night.values["use"]
    both = select_operating_profile(
        "school", standard=standard, night_setpoint_c=18, closed_setpoint_c=16
    )
    assert both.values["use"]["closed_setpoint_c"] == 16
    assert both.profile_id.endswith(".night_18c.closed_16c")
    assert "18 °C at night" in both.notes[-1] and "given by the user" in both.notes[-1]
    hours = both.values["completion_inputs"]
    end = 17 if standard == "sveby" else 18
    assert (hours["setpoint_start_hour"], hours["setpoint_hours"]) == (5, end - 5)
    for wrong in (23, 4, True, "18", float("nan")):
        with pytest.raises(ValueError, match="from 5 to 22"):
            select_operating_profile("school", standard=standard, closed_setpoint_c=wrong)


def test_lower_setpoints_are_only_for_schools_and_the_examples_have_sources():
    from epsm_data.profiles import load_standard_record, select_operating_profile

    with pytest.raises(ValueError, match="school and preschool"):
        select_operating_profile("office", night_setpoint_c=18)
    record = load_standard_record("school_day_v1")["lower_setpoint"]
    for item in record["examples"] + record["context"]:
        assert item["source_uri"].startswith("https://") and item["locator"]
    assert {item["setpoint_c"] for item in record["examples"]} == {14, 18, 19}
