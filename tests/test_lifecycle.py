"""Carrier scenarios and service lives carry sources and never turn a gap into zero."""

import json
from pathlib import Path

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
    assert scenarios.incomplete() == ()
    gap = CarrierTrajectory("fuel", "price", "constant", "SEK/kWh", "constant", source(),
                            "missing")
    assert not gap.complete
    with pytest.raises(IncompleteValueError, match="not in the dataset yet"):
        gap.values_for(2026, 1)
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
    assert lives.years("district_heating_substation") == 25.0
    assert lives.get("boiler").source.source_id == "dea-technology-data-heating-0007"
    with pytest.raises(IncompleteValueError):
        lives.years("radiators")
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


def test_service_lives_list_the_components_that_have_no_value_yet():
    lives = load_service_lives()
    gaps = {entry.component for entry in lives.incomplete()}
    for component in gaps:
        with pytest.raises(IncompleteValueError):
            lives.years(component)
    for entry in lives.entries:
        if entry.component not in gaps:
            assert lives.years(entry.component, era=(entry.eras or (None,))[0]) > 0


def test_electricity_price_is_the_scb_household_price():
    price = load_carrier_scenarios().get("electricity", "price", "constant")
    assert price.values_for(2026, 1) == (2.0632,) and price.price_year == 2025
    assert "SCB" in price.describe()


SCENARIOS = ("lokal_miljohansyn", "globalt_miljoperspektiv", "regional_forsorjning",
             "internationell_tillvaxt")


def test_scenario_factors_start_at_2023_statistics_and_fall():
    scenarios = load_carrier_scenarios()
    for name in SCENARIOS:
        el = scenarios.get("electricity", "climate_factor", name)
        dh = scenarios.get("district_heating", "climate_factor", name)
        assert el.years == range(2023, 2061) and dh.years == range(2023, 2061)
        assert dh.values_for(2023, 1) == (0.0535,)
        assert 0.03 < el.values_for(2023, 1)[0] < 0.04
        assert el.values_for(2060, 1)[0] < el.values_for(2023, 1)[0]
        assert dh.values_for(2060, 1)[0] < dh.values_for(2023, 1)[0]


def test_scenarios_hold_their_last_value_for_a_long_assessment():
    el = load_carrier_scenarios().get("electricity", "climate_factor", "lokal_miljohansyn")
    values = el.values_for(2027, 50)
    assert len(values) == 50 and values[-1] == el.values_for(2060, 1)[0]
    with pytest.raises(ValueError, match="covers 2023-2060"):
        el.values_for(2020, 5)


def test_the_generator_reproduces_the_bundled_scenarios():
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "tools" / "build_carrier_scenarios.py"
    spec = importlib.util.spec_from_file_location("build_carrier_scenarios", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    built, base_el, _ = module.build()
    bundled = [t.to_dict() for t in load_carrier_scenarios().trajectories
               if t.source.source_id == "energimyndigheten-ls-2025"]
    assert built == bundled
    # The method applied to 2015-2017 statistics gives Boverket's Swedish mix.
    rows = module._read("energimyndigheten_ls2025_electricity_generation.csv")
    mean = sum(module.electricity_factor(rows[("Statistik", y)]) for y in (2015, 2016, 2017)) / 3
    assert round(mean, 3) == 0.037


def test_every_boverket_resource_in_use_has_end_of_life_factors():
    from importlib.resources import files

    from epsm_data import Catalogue, RenovationCatalogue
    from epsm_data.lifecycle import load_end_of_life_factors

    factors = load_end_of_life_factors()
    library = Catalogue.load()
    used = set(library.boverket_resources) | set(
        RenovationCatalogue.load(library).boverket_resources)
    # The renovation catalogue's own insulation materials are removed and replaced too.
    renovation = json.loads(files("epsm_data.datasets.renovation").joinpath(
        "catalogue.json").read_text(encoding="utf-8"))
    own = {record["boverket_id"] for record in renovation["materials"].values()
           if record.get("boverket_id")}
    assert own and used | own <= set(factors.boverket_ids)
    # Own insulation and boards from Material.from_boverket() need them as well.
    insulation = {"6000000005", "6000000126", "6000000132", "6000000173", "6000000201"}
    assert insulation <= set(factors.boverket_ids)
    cellulose = factors.get("6000000137").modules["C3"]
    assert (cellulose.value_kgco2e_per_kg, cellulose.status) == (0.02, "sourced")
    assert factors.get("6000000136").modules["C3"].status == "assumed"  # proxy record
    window = factors.get("6000000103")
    assert set(window.modules) == {"C1", "C2", "C3", "C4"}
    assert window.modules["C3"].value_kgco2e_per_kg == 0.018
    assert window.modules["C3"].status == "sourced" and "7000000518" in window.modules["C3"].note
    assert window.modules["C1"].status == window.modules["C2"].status == "assumed"
    # Transport is Boverket's last-mile lorry: 40 km x 2.5 MJ/tonne-km x 0.0899 kg CO2e/MJ.
    transport = window.modules["C2"]
    assert transport.value_kgco2e_per_kg == pytest.approx(40 * 2.5 * 0.0899 / 1000, abs=5e-6)
    assert transport.source.publisher == "Boverket" and "6000000010" in transport.note
    assert window.total_kgco2e_per_kg == pytest.approx(0.018 + 0.00899)
    assert factors.get("6000000104").modules["C3"].status == "assumed"  # proxy record
    wool = factors.get("6000000125")
    assert (wool.modules["C3"].value_kgco2e_per_kg, wool.modules["C4"].value_kgco2e_per_kg) == (0.0, 0.057)
    assert "Syke" in window.modules["C3"].describe() and "Creative Commons" in window.modules["C3"].source.licence
    assert factors.get("0") is None
    # A product declaration without end-of-life modules shares its material's entry.
    assert factors.get("EPD-IES-0013025:003") is factors.get("6000000006")


def test_end_of_life_files_are_checked_on_load(tmp_path):
    import json
    from importlib.resources import files

    from epsm_data.lifecycle import load_end_of_life_factors

    data = json.loads(files("epsm_data.datasets.lifecycle").joinpath(
        "end_of_life.json").read_text(encoding="utf-8"))
    data["factors"][0]["c3_kgco2e_per_kg"] = -1
    path = tmp_path / "end_of_life.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="non-negative"):
        load_end_of_life_factors(path)
    data["factors"][0]["c3_kgco2e_per_kg"] = 0.0
    data["factors"].append(dict(data["factors"][0]))
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="More than one"):
        load_end_of_life_factors(path)


def test_cost_indices_move_each_cost_centre_with_its_own_series():
    from epsm_data.lifecycle import load_cost_indices
    from epsm_data.renovation.candidates import COST_CATEGORIES, CostEstimate, CostItem

    indices = load_cost_indices()
    # Every category a cost item can have has a series, for both building types.
    assert set(COST_CATEGORIES) <= set(indices.cost_centres)
    labour = indices.get("labour")
    assert labour.years == (1990, 2026) and labour.provisional_years == (2026,) and labour.source.publisher.startswith("Statistics Sweden")
    assert labour.factor(2015, 2025) == pytest.approx(labour.values[2025] / labour.values[2015])
    assert labour.factor(2020, 2020) == 1.0
    assert indices.get("material", "single_family").factor(2015, 2025) > labour.factor(2015, 2025)
    with pytest.raises(ValueError, match="pass growth"):
        labour.factor(2026, 2030)
    assert labour.factor(2026, 2028, growth=0.02) == pytest.approx(1.02 ** 2)
    with pytest.raises(ValueError, match="1990 to 2026"):
        labour.factor(1980, 2025)
    with pytest.raises(KeyError, match="cost centres"):
        indices.get("scaffolding")

    estimate = CostEstimate("SEK", 2015, (
        CostItem("material", 100.0, "element_area_m2"),
        CostItem("labour", 200.0, "element_area_m2", labour_hours=0.5)))
    later = estimate.at_price_year(2025, indices)
    assert later.price_year == 2025 and later.items[1].labour_hours == 0.5
    assert later.items[0].rate == pytest.approx(100 * indices.get("material").factor(2015, 2025))
    assert later.items[1].rate == pytest.approx(200 * labour.factor(2015, 2025))
    assert "2015 to 2025" in later.notes[-1] and estimate.at_price_year(2015, indices) is estimate
    projected = estimate.at_price_year(2027, indices, growth={"material": 0.0, "labour": 0.03})
    latest = estimate.at_price_year(2026, indices)
    assert projected.items[0].rate == pytest.approx(latest.items[0].rate)
    assert projected.items[1].rate == pytest.approx(latest.items[1].rate * 1.03)


def test_cost_index_generator_reproduces_the_bundled_file(tmp_path, monkeypatch):
    import importlib.util
    from importlib.resources import files

    path = Path(__file__).resolve().parents[1] / "tools" / "build_cost_indices.py"
    spec = importlib.util.spec_from_file_location("build_cost_indices", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "DATASET", tmp_path / "cost_indices.json")
    module.main()
    bundled = files("epsm_data.datasets.lifecycle").joinpath("cost_indices.json")
    assert (tmp_path / "cost_indices.json").read_text(encoding="utf-8") == bundled.read_text(
        encoding="utf-8")
