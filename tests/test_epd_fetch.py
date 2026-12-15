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
