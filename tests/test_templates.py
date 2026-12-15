"""Every archetype carries a simple ventilation template and facade WWR assumptions."""

import pytest

from epsm_data import Catalogue

TOPOLOGIES = {"S", "F", "FT", "FTX"}


@pytest.fixture(scope="module")
def catalogue():
    return Catalogue.load()


def _configurations(catalogue):
    for aid in catalogue.ids():
        for state in catalogue.renovation_states(aid) or (None,):
            yield aid, state


def test_every_configuration_has_an_airflow_only_ventilation_template(catalogue):
    seen = 0
    for aid, state in _configurations(catalogue):
        template = catalogue.get(aid, state=state).hvac_template
        assert template is not None, (aid, state)
        airflow = template.values["airflow"]
        assert set(template.values) == {"airflow"}
        assert airflow["topology"] in TOPOLOGIES
        if airflow["topology"] == "S":
            assert airflow["mechanical_vent_l_s_m2"] == 0 and airflow["natural_exchange_ach"] > 0
        if airflow["topology"] != "FTX":
            assert airflow.get("sensible_recovery_effectiveness", 0) == 0
        seen += 1
    assert seen == 76


def test_standard_keeps_the_existing_system_and_advanced_installs_ftx(catalogue):
    for aid in catalogue.ids():
        if not catalogue.renovation_states(aid):
            continue
        existing, standard, advanced = (
            catalogue.get(aid, state=state).hvac_template for state in ("existing", "standard", "advanced"))
        assert standard is existing
        assert advanced.values["airflow"]["topology"] == "FTX"
        assert advanced.values["airflow"]["sensible_recovery_effectiveness"] == 0.8


def test_ventilation_assignment_follows_the_period_rule(catalogue):
    topology = {aid: catalogue.get(aid, state="existing" if catalogue.renovation_states(aid) else None)
                .hvac_template.values["airflow"]["topology"] for aid in catalogue.ids()}
    assert topology["sf_se01"] == topology["mf_se01"] == topology["office_se01"] == "S"
    assert topology["mf_se02"] == "F" and topology["office_se02"] == "FT"
    assert all(topology[f"{kind}_se0{era}"] == "FTX" for kind in ("sf", "mf", "office", "school")
               for era in (6, 7))


def test_ventilation_templates_are_listed_with_the_catalogue(catalogue):
    ids = {aid: catalogue.get(aid).hvac_template.template_id for aid in ("sf_se07", "mf_se07")}
    assert set(ids.values()) <= set(catalogue.hvac_templates)
    assert catalogue.get("generic_se03", state="existing").hvac_template is (
        catalogue.get("mf_se03", state="existing").hvac_template)


@pytest.mark.parametrize("aid, default", [
    ("sf_se02", 0.18), ("mf_se04", 0.24), ("office_se05", 0.3), ("school_se01", 0.25),
    ("generic_se02", 0.24),
])
def test_facade_assumptions_give_a_default_and_four_orientations(catalogue, aid, default):
    facade = catalogue.facade_assumptions(aid)
    assert facade["default_wwr"] == default
    ratios = facade["wwr_by_orientation"]
    assert set(ratios) == {"N", "E", "S", "W"}
    assert all(0 < value < 0.95 for value in ratios.values())
    # The four-facade mean equals the default, so either form gives the same glazed area.
    assert sum(ratios.values()) / 4 == pytest.approx(default)
    assert ratios["S"] >= ratios["N"]
    assert facade["basis"] and facade["tier"] in {"tabula", "assumption"}
    uneven = len(set(ratios.values())) > 1
    assert facade["orientation_tier"] == ("assumption" if uneven else "uniform")


def test_unknown_archetype_has_no_facade_assumptions(catalogue):
    with pytest.raises(KeyError):
        catalogue.facade_assumptions("hospital_se01")


@pytest.mark.parametrize("aid", ["sf_se01", "mf_se03", "office_se05", "school_se02"])
def test_any_archetype_accepts_every_observed_system(catalogue, aid):
    options = catalogue.ventilation_options(aid, state="existing")
    assert {system: template.values["airflow"]["topology"] for system, template in options.items()} == {
        "S": "S", "F": "F", "FT": "FT", "FTX": "FTX"}
    assert catalogue.get(aid, state="standard", ventilation="F").hvac_template is options["F"]
    assert all(template.values["airflow"]["sensible_recovery_effectiveness"] == 0.8
               for template in catalogue.ventilation_options(aid, state="advanced").values())


@pytest.mark.parametrize("aid, recovery", [("mf_se01", 0.75), ("mf_se02", 0.75), ("mf_se03", 0.6), ("mf_se04", 0.6),
                                           ("mf_se06", 0.75)])
def test_observed_ftx_takes_a_period_recovery(catalogue, aid, recovery):
    template = catalogue.get(aid, state="existing", ventilation="FTX").hvac_template
    assert template.values["airflow"]["sensible_recovery_effectiveness"] == recovery


def test_observed_system_flows_through_year_selection_and_rejects_unknown_codes(catalogue):
    selected = catalogue.for_year("multi_family", 1970, state="existing", ventilation="FTX")
    assert selected.hvac_template.template_id == "epsm.ventilation.FTX_075"
    assert catalogue.for_year("multi_family", 1970, state="existing").hvac_template.template_id == (
        "epsm.ventilation.F")
    with pytest.raises(ValueError, match="S', 'F', 'FT', 'FTX"):
        catalogue.get("sf_se02", state="existing", ventilation="FX")


def test_templates_without_heat_recovery_state_zero_recovery():
    """A system change from FTX must not carry its recovery into S, F or FT."""
    from epsm_data.templates import ventilation_templates

    for template in ventilation_templates().values():
        airflow = template.to_dict()["values"]["airflow"]
        if airflow["topology"] != "FTX":
            assert airflow["sensible_recovery_effectiveness"] == 0


def test_heat_pump_delivery_template_carries_the_field_average_seasonal_cop():
    from epsm_data.templates import heating_delivery_template

    template = heating_delivery_template("heat_pump")
    heating = template.values["delivery"]["heating"]
    assert template.template_id == "epsm.heating.heat_pump_field_average"
    assert heating["carrier"] == "heat_pump"
    assert set(heating["heat_pump_cop"]["values"]) == {2.75} and len(heating["heat_pump_cop"]["values"]) == 24
    assert template.source_references and any("field-average" in note for note in template.notes)
    with pytest.raises(ValueError, match="No heating delivery template"):
        heating_delivery_template("district_heating")



@pytest.mark.parametrize("pump, era, cop", [
    ("ground", "SE.04", 2.75), ("exhaust_air", "SE.03", 2.4), ("exhaust_air", "SE.06", 2.75), ("exhaust_air", "SE.07", 3.0),
    ("air_water", "SE.05", 2.4), ("air_air", "SE.02", 2.0),
])
def test_heat_pump_delivery_follows_the_epc_pump_type(pump, era, cop):
    from epsm_data.templates import heating_delivery_template

    template = heating_delivery_template("heat_pump", heat_pump_type=pump, era=era)
    assert template.template_id == f"epsm.heating.heat_pump_{pump}"
    assert set(template.values["delivery"]["heating"]["heat_pump_cop"]["values"]) == {cop}
    assert any("docs/validation.md" in note for note in template.notes)


def test_exhaust_air_without_era_falls_back_and_unknown_types_raise():
    from epsm_data.templates import heating_delivery_template

    assert heating_delivery_template("heat_pump", heat_pump_type="exhaust_air").template_id == (
        "epsm.heating.heat_pump_field_average")
    with pytest.raises(ValueError, match="Unknown heat-pump type"):
        heating_delivery_template("heat_pump", heat_pump_type="solar")



def test_se07_ftx_uses_in_use_recovery_for_every_type(catalogue):
    for aid in ("sf_se07", "mf_se07", "office_se07", "school_se07"):
        for template in (catalogue.get(aid).hvac_template, catalogue.get(aid, ventilation="FTX").hvac_template):
            assert template.template_id == "epsm.ventilation.FTX_060"
            assert template.values["airflow"]["sensible_recovery_effectiveness"] == 0.6
    assert catalogue.get("sf_se06", ventilation="FTX").hvac_template.template_id == "epsm.ventilation.FTX_075"


def test_fan_power_follows_boverkets_general_advice_by_installation_year():
    from epsm_data import RenovationCatalogue
    from epsm_data.templates import ventilation_fan_power

    assert ventilation_fan_power("S") is None
    assert [ventilation_fan_power(s).w_per_l_s for s in ("F", "FT", "FTX")] == [0.6, 1.5, 2.0]
    assert ventilation_fan_power("FTX", year=2020).w_per_l_s == 2.0
    current = [ventilation_fan_power(s, year=2021) for s in ("F", "FT", "FTX")]
    assert [value.w_per_l_s for value in current] == [0.5, 1.1, 1.5]
    assert "BFS 2020:4" in current[0].source and "9:6" in current[0].source
    assert "BBR 2008" in ventilation_fan_power("F", year=1970).source
    assert "assumption" in current[0].basis
    with pytest.raises(ValueError, match="Unknown ventilation system"):
        ventilation_fan_power("FX")

    renovations = RenovationCatalogue.load(Catalogue.load())
    ftx = renovations.get("upgrade_ventilation.ftx_080")
    assert ftx.payload.specific_fan_power_w_per_l_s == 1.5
    assert any("BFS 2020:4" in reference for reference in ftx.source_references)
    operation = ftx.payload.operation(ftx.candidate_id, ftx.source_references)
    assert operation.template.values["delivery"] == {
        "heating": {"specific_fan_power_w_per_l_s": 1.5}}
    exhaust = renovations.get("upgrade_ventilation.f")
    assert exhaust.payload.specific_fan_power_w_per_l_s == 0.5
