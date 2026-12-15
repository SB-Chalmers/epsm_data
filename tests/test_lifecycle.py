"""Carrier scenarios and service lives carry sources and never turn a gap into zero."""

import json

import pytest

from epsm_data.lifecycle import (
    CarrierTrajectory,
    IncompleteValueError,
    Source,
    load_carrier_scenarios,
    load_service_lives,
)


def source():
    return Source("s", "Title", "Publisher", "1", 2026, "https://example.org", "CC BY 4.0")


def test_bundled_scenarios_name_a_source_for_every_trajectory():
    scenarios = load_carrier_scenarios()
    for t in scenarios.trajectories:
        assert t.source.source_id in scenarios.sources
        assert t.source.url.startswith("https://") and t.source.licence
    grid = scenarios.get("electricity", "climate_factor", "constant")
    assert grid.values_for(2026, 2) == (0.037, 0.037)
    assert "Boverket" in grid.describe()


def test_historical_district_heating_covers_its_years_only():
    dh = load_carrier_scenarios().get("district_heating", "climate_factor", "historical")
    assert dh.years == range(2010, 2025)
    assert dh.values_for(2023, 2) == (0.0535, 0.0553)
    with pytest.raises(ValueError, match="covers 2010-2024"):
        dh.values_for(2024, 2)


def test_missing_values_raise_instead_of_returning_zero():
    scenarios = load_carrier_scenarios()
    price = scenarios.get("electricity", "climate_factor", "decarbonising")
    assert not price.complete and price in scenarios.incomplete()
    with pytest.raises(IncompleteValueError, match="not in the dataset yet"):
        price.values_for(2026, 1)
    dh = scenarios.get("district_heating", "price", "constant")
    assert dh.values_for(2030, 1) == (1.225,) and dh.price_year == 2025


def test_unknown_scenario_lists_the_available_ones():
    with pytest.raises(KeyError, match="available: constant"):
        load_carrier_scenarios().get("electricity", "climate_factor", "net_zero")


def test_trajectory_rejects_inconsistent_entries():
    base = dict(carrier="electricity", quantity="climate_factor", scenario="x",
                unit="kgCO2e/kWh", method="yearly", source=source())
    with pytest.raises(ValueError, match="status 'missing'"):
        CarrierTrajectory(status="missing", values=(0.1,), first_year=2020, **base)
    with pytest.raises(ValueError, match="first_year"):
        CarrierTrajectory(status="sourced", values=(0.1, 0.2), **base)
    with pytest.raises(ValueError, match="unit"):
        CarrierTrajectory(status="sourced", values=(0.1,), first_year=2020,
                          **{**base, "unit": "SEK/kWh"})
    with pytest.raises(ValueError, match="carrier"):
        CarrierTrajectory(status="sourced", values=(0.1,), first_year=2020,
                          **{**base, "carrier": "coal"})


def test_a_replacement_file_swaps_one_source(tmp_path):
    data = load_carrier_scenarios().to_dict()
    data["sources"]["local"] = source().to_dict()
    for t in data["trajectories"]:
        if (t["carrier"], t["quantity"]) == ("district_heating", "price"):
            t.update(values=[1.85], status="sourced", source="local", price_year=2026)
    path = tmp_path / "scenarios.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    price = load_carrier_scenarios(path).get("district_heating", "price", "constant")
    assert price.values_for(2030, 1) == (1.85,) and price.source.title == "Title"
    assert load_carrier_scenarios(path).to_dict() == data


def test_service_lives_prefer_an_era_entry_and_report_gaps(tmp_path):
    lives = load_service_lives()
    assert lives.years("heat_pump") == 20.0
    assert lives.remaining("window", installed=1970, assessment_year=2026) == 0.0
    with pytest.raises(IncompleteValueError):
        lives.years("roof_covering")
    with pytest.raises(KeyError, match="available"):
        lives.years("chimney")

    data = lives.to_dict()
    data["service_lives"].append({"component": "window", "service_life_years": 30,
                                  "eras": ["SE.01"], "source": "epsm-renovation-assumption",
                                  "status": "assumed", "note": ""})
    path = tmp_path / "lives.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    edited = load_service_lives(path)
    assert edited.years("window", era="SE.01") == 30.0
    assert edited.years("window", era="SE.05") == 40.0
    data["service_lives"].append(dict(data["service_lives"][-1]))
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="more than one entry"):
        load_service_lives(path)


def test_electricity_price_is_the_scb_household_price():
    price = load_carrier_scenarios().get("electricity", "price", "constant")
    assert price.values_for(2026, 1) == (2.0632,) and price.price_year == 2025
    assert "SCB" in price.describe()
