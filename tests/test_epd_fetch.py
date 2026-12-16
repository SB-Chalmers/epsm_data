"""Fetching EPD values from public EPD data, with made-up datasets (no network)."""

import json

import pytest

from epsm_data.sources import epd


def _result(name, modules):
    return {"referenceToLCIAMethodDataSet": {"shortDescription": [{"lang": "en", "value": name}]},
            "other": {"anies": [{"module": m, "value": str(v)} for m, v in modules.items()]}}


DATASET = {"LCIAResults": {"LCIAResult": [
    _result("Climate change - total (GWP-total)", {"A1-A3": 9.0}),
    _result("Climate change - GWP-GHG", {"A1-A3": 1.5, "A4": 0.2, "A5": 0.1, "C3": 0.3}),
]}}


def test_parser_reads_the_named_indicator_per_module():
    assert epd.parse_ilcd_epd(DATASET) == {"A1A3": 1.5, "A4": 0.2, "A5": 0.1, "C3": 0.3}
    assert epd.parse_ilcd_epd(DATASET, "gwp-total") == {"A1A3": 9.0}
    with pytest.raises(ValueError, match="0 results"):
        epd.parse_ilcd_epd(DATASET, "ODP")
    with pytest.raises(ValueError, match="2 results"):
        epd.parse_ilcd_epd(DATASET, "Climate change")


def test_fetch_saves_the_reference_modules_per_material_unit(tmp_path, monkeypatch):
    urls = []

    def fake_get(url, timeout):
        urls.append(url)
        if "registrationNumber=EPD-IES-0000001" in url:
            return {"data": [{"uuid": "abc", "version": "01.00.000", "name": [{"value": "Wool"}]}]}
        return DATASET

    monkeypatch.setattr(epd, "_get_json", fake_get)
    record = {"identifier": "EPD-IES-0000001:003", "modules": {"A1A3": None, "A4": None},
              "per_declared_unit": 2}
    path = epd.fetch_resolved(record, directory=tmp_path)
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["modules"] == {"A1A3": 0.75, "A4": 0.1}
    assert saved["fetched_from"].startswith(f"{epd.EPD_NODE}/resource/processes/abc")
    assert epd.load_resolved("EPD-IES-0000001:003", tmp_path)[0]["A1A3"] == 0.75


def test_fetch_asks_for_a_dataset_when_the_epd_has_several(tmp_path, monkeypatch):
    monkeypatch.setattr(epd, "_get_json", lambda url, timeout: {"data": [
        {"uuid": "a", "name": "One"}, {"uuid": "b", "name": "Two"}]})
    with pytest.raises(ValueError, match="--dataset"):
        epd.fetch_resolved({"identifier": "EPD-IES-0000002"}, directory=tmp_path)


def test_cli_fetches_every_listed_epd(tmp_path, monkeypatch, capsys):
    from epsm_data.cli import main

    monkeypatch.setenv(epd.ENV_VAR, str(tmp_path))
    monkeypatch.setattr(epd, "_get_json", lambda url, timeout: (
        {"data": [{"uuid": "x", "name": "Only"}]} if "registrationNumber" in url else DATASET))
    assert main(["--epd-fetch", "all"]) == 0
    report = json.loads(capsys.readouterr().out)
    ids = {row["identifier"] for row in report["fetched"] if "saved" in row}
    assert {"EPD-IES-0013025:003", "S-P-07034", "EPD-IES-0014428"} <= ids


def _exchange(name, modules):
    return {"referenceToFlowDataSet": {"shortDescription": [{"lang": "en", "value": name}]},
            "other": {"anies": [{"module": m, "value": str(v)} for m, v in modules.items()]}}


A2_DATASET = {
    "LCIAResults": {"LCIAResult": [
        *DATASET["LCIAResults"]["LCIAResult"],
        _result("Climate change - biogenic (GWP-biogenic)", {"A1-A3": -1.2, "C3": 1.2}),
        _result("Ozone depletion (ODP)", {"A1-A3": 2e-8, "A4": 1e-9}),
        _result("Acidification (AP)", {"A1-A3": 0.004}),
        _result("Abiotic depletion, fossil fuels (ADP-fossil)", {"A1-A3": 20.0}),
        _result("Eutrophication aquatic freshwater (EP-freshwater)", {"A1-A3": 1e-4}),
        _result("Eutrophication freshwater, older method (EP-freshwater)", {"A1-A3": 3e-4}),
        _result("Photochemical ozone formation (POCP)", {}),
    ]},
    "exchanges": {"exchange": [
        _exchange("Total use of non-renewable primary energy resources (PENRT)",
                  {"A1-A3": 22.0, "A4": 0.8}),
        _exchange("Use of net fresh water (FW)", {"A1-A3": 0.01}),
        _exchange("Ozone depletion (ODP)", {"A1-A3": 9.0}),
    ]},
}


def test_indicator_parser_reads_every_code_named_once():
    found, skipped = epd.parse_ilcd_epd_indicators(A2_DATASET)
    assert found == {
        "GWP-total": {"A1A3": 9.0},
        "GWP-biogenic": {"A1A3": -1.2, "C3": 1.2},
        "GWP-GHG": {"A1A3": 1.5, "A4": 0.2, "A5": 0.1, "C3": 0.3},
        "ODP": {"A1A3": 2e-8, "A4": 1e-9},
        "AP": {"A1A3": 0.004},
        "ADPF": {"A1A3": 20.0},
        "PENRT": {"A1A3": 22.0, "A4": 0.8},
        "FW": {"A1A3": 0.01},
    }
    # Two results name EP-freshwater and POCP has no values: neither is guessed.
    assert skipped == {"EP-freshwater": "2 entries name EP-freshwater",
                       "POCP": "no module values"}


def test_indicator_codes_match_whole_codes_only():
    assert epd._names_indicator("Acidification (AP)", ("AP",))
    assert not epd._names_indicator("Abiotic depletion (ADP-fossil)", ("AP",))
    assert not epd._names_indicator("EP-marine", ("EP-m",))
    assert not epd._names_indicator("PENRT", ("PERT",))


def test_fetch_keeps_indicators_per_material_unit(tmp_path, monkeypatch):
    monkeypatch.setattr(epd, "_get_json", lambda url, timeout: (
        {"data": [{"uuid": "x", "name": "Only"}]} if "registrationNumber" in url else A2_DATASET))
    record = {"identifier": "EPD-IES-0000003", "modules": {"A1A3": None}, "per_declared_unit": 2}
    path = epd.fetch_resolved(record, directory=tmp_path)
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["modules"] == {"A1A3": 0.75}  # the climate values are unchanged
    assert saved["indicators_skipped"]["POCP"] == "no module values"
    indicators = epd.load_resolved_indicators("EPD-IES-0000003", tmp_path)
    assert indicators["PENRT"] == {"A1A3": 11.0, "A4": 0.4}
    assert indicators["ODP"] == {"A1A3": 1e-8, "A4": 5e-10}
    assert epd.load_resolved_indicators("EPD-IES-unknown", tmp_path) is None


def test_hand_entered_indicators_are_checked_and_converted(tmp_path):
    epd.save_resolved("EPD-X", {"A1A3": 100.0}, per_declared_unit=1000, directory=tmp_path,
                      indicators={"AP": {"A1A3": 4.0}})
    assert epd.load_resolved_indicators("EPD-X", tmp_path) == {"AP": {"A1A3": 0.004}}
    epd.save_resolved("EPD-Y", {"A1A3": 1.0}, directory=tmp_path)
    assert epd.load_resolved_indicators("EPD-Y", tmp_path) == {}
    with pytest.raises(ValueError, match="unknown EN 15804 indicator"):
        epd.save_resolved("EPD-Z", {"A1A3": 1.0}, directory=tmp_path, indicators={"CO2": {"A1A3": 1}})
    with pytest.raises(ValueError, match="invalid lifecycle module"):
        epd.save_resolved("EPD-Z", {"A1A3": 1.0}, directory=tmp_path, indicators={"AP": {"X9": 1}})


def _exchange(name, modules):
    return {"referenceToFlowDataSet": {"shortDescription": [{"lang": "en", "value": name}]},
            "other": {"anies": [{"module": m, "value": str(v)} for m, v in modules.items()]}}


# Shaped like EPD-IES-0005222:003 (Tagene rock fines): the dataset writes 0 for A4 and
# C2 to C4, which the EPD does not declare, and leaves A5 out.
UNDECLARED_ZEROS = {
    "LCIAResults": {"LCIAResult": [
        _result("Climate change - GWP-GHG",
                {"A1-A3": 2.1, "A4": 0, "C1": 0.4, "C2": 0, "C3": 0, "C4": 0}),
        _result("Climate change - total (GWP-total)",
                {"A1-A3": 2.2, "A4": 0, "C1": 0.4, "C2": 0, "C3": 0, "C4": 0}),
        _result("Acidification (AP)", {"A1-A3": 0.01, "A4": 0, "C1": 0, "C2": 0, "C3": 0, "C4": 0}),
    ]},
    "exchanges": {"exchange": [
        _exchange("Use of net fresh water (FW)", {"A1-A3": 0.5, "A4": 0, "C1": 0, "C3": 0}),
    ]},
}


def test_a_zero_in_an_undeclared_module_is_unknown():
    modules = epd.parse_ilcd_epd(UNDECLARED_ZEROS)
    assert modules == {"A1A3": 2.1, "A4": None, "C1": 0.4, "C2": None, "C3": None, "C4": None}
    indicators, _ = epd.parse_ilcd_epd_indicators(UNDECLARED_ZEROS)
    # C1 is declared (other indicators give it a value), so its real zeros stay zero.
    assert indicators["AP"] == {"A1A3": 0.01, "A4": None, "C1": 0.0, "C2": None,
                                "C3": None, "C4": None}
    assert indicators["FW"] == {"A1A3": 0.5, "A4": None, "C1": 0.0, "C3": None}


def test_fetch_saves_undeclared_modules_as_unknown(tmp_path, monkeypatch):
    def fake_get(url, timeout):
        if "registrationNumber=" in url:
            return {"data": [{"uuid": "tagene", "name": [{"value": "Rock fines"}]}]}
        return UNDECLARED_ZEROS

    monkeypatch.setattr(epd, "_get_json", fake_get)
    record = {"identifier": "EPD-IES-0005222:003",
              "modules": {"A1A3": None, "A4": None, "A5": None}, "per_declared_unit": 1000}
    path = epd.fetch_resolved(record, directory=tmp_path)
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["modules"] == {"A1A3": pytest.approx(0.0021), "A4": None, "A5": None}
