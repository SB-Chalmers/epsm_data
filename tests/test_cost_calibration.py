"""The calibration tool fits factors to a price book and keeps its prices out of the file."""

import importlib.util
import json
import shutil
import statistics
from pathlib import Path

import pytest

openpyxl = pytest.importorskip("openpyxl")
pytest.importorskip("epsm_core")

TOOLS = Path(__file__).resolve().parents[1] / "tools"
POSTS = ("7.039", "9.032", "11.024", "6.005", "4.022", "7.029", "9.028",
         "16.029", "16.031", "16.001", "9.029", "4.009")
# Made-up prices with unmistakable digits, so a leak into the output would show.
MATERIAL, LABOUR, OVERHEAD, HOURS = 1234.57, 2345.68, 345.79, 3.21


def load_tool(name):
    spec = importlib.util.spec_from_file_location(name, TOOLS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def export(tmp_path):
    workbook = openpyxl.Workbook()
    measures = workbook.active
    measures.title = "Measures"
    measures.append(["Code", "Measure", "Unit", "Material_SEK", "Labour_SEK", "Labour_h",
                     "Subcontractor_SEK", "Overhead_SEK"])
    for code in POSTS:
        measures.append([code, f"Made-up work item {code}", "m2", MATERIAL, LABOUR, HOURS,
                         0.0, OVERHEAD])
    prices = workbook.create_sheet("PriceList")
    prices.append(["Benämning", "Material", "Tid"])
    prices.append(["200x200 tallriksventil-al", 111.11, 0.33])
    path = tmp_path / "export.xlsx"
    workbook.save(path)
    return path


def test_calibration_fits_factors_and_stores_no_prices(export, tmp_path, capsys):
    from epsm_data import Catalogue, RenovationCatalogue
    from epsm_data.lifecycle import load_cost_indices
    from epsm_data.renovation import load_cost_model

    tool = load_tool("calibrate_cost_model")
    packaged = tool.CALIBRATION
    copy = tmp_path / "cost_calibration.json"
    shutil.copy(packaged, copy)
    before = packaged.read_text(encoding="utf-8")

    report = tool.calibrate(export, calibration=copy)
    assert copy.read_text(encoding="utf-8") == before  # a report writes nothing
    fitted = report["work_types"]
    assert {"facade_board_render", "attic_blow_loose_fill", "window_replacement"} <= set(fitted)
    assert "the price-book estimate is partial" in report["left_out"][
        "upgrade_ventilation.ftx_080"]

    # Every factor rests on at least three candidates and is no single candidate's ratio.
    library = Catalogue.load()
    model = load_cost_model()
    overlay_tool = load_tool("wikells_cost_overlay")
    found, _ = tool.ratios(library, RenovationCatalogue.load(library),
                           overlay_tool.build_overlay(export), model, load_cost_indices(),
                           overlay_tool.build_alternatives(export))
    by_work, candidates = {}, {}
    for candidate_id, values in found.items():
        work = model.measures[candidate_id]["work_type"]
        by_work.setdefault(work, []).extend(values)
        candidates[work] = candidates.get(work, 0) + 1
    assert any(len(values) < 3 for values in by_work.values())  # the case has small ones
    for work, row in fitted.items():
        assert row["items"] >= 3
        assert set(row) == {"k_work", "basis", "candidates", "items", "spread"}
        if row["basis"] == "own items":
            assert len(by_work[work]) == row["items"] and candidates[work] == row["candidates"]
            assert row["k_work"] == tool.rounded(statistics.geometric_mean(by_work[work]))
        else:
            pool = tool.POOLS[row["basis"].removeprefix("pooled: ")]
            small = [r for member in pool if len(by_work.get(member, ())) < 3
                     for r in by_work.get(member, ())]
            assert work in pool and len(by_work[work]) < 3 and len(small) == row["items"]
            assert row["k_work"] == tool.rounded(statistics.geometric_mean(small))
    # Ceiling boards and floor screed have one candidate each, compared with two posts
    # each: four items, pooled into one factor; neither is fitted alone.
    assert candidates["floor_insulation_screed"] == candidates["ceiling_boards"] == 1
    assert len(by_work["floor_insulation_screed"]) == len(by_work["ceiling_boards"]) == 2
    floor = fitted["floor_insulation_screed"]
    assert floor["basis"] == "pooled: interior_insulation" and floor["items"] == 4
    assert fitted["ceiling_boards"]["k_work"] == floor["k_work"]
    assert fitted["interior_lining"]["basis"] == "own items"  # kept out of the pool
    expected_floor = floor["k_work"]
    # A stricter minimum leaves more work types out; one item alone is refused.
    strict = tool.fit(model, found, min_items=6)
    assert set(strict) < set(fitted) or not strict
    with pytest.raises(ValueError, match="at least 2"):
        tool.fit(model, found, min_items=1)

    tool.main([str(export), "--write", "--calibration", str(copy)])
    written = copy.read_text(encoding="utf-8")
    data = json.loads(written)
    assert data["fitted_to"].startswith("Wikells Sektionsdata")
    assert data["k_work"]["floor_insulation_screed"] == expected_floor
    assert data["k_work"]["pv_install"] == 1.0  # not in the price book: stays 1.0
    assert data["min_items"] == 3 and data["max_spread"] == 3.0
    assert set(data["fit"]) == set(fitted)
    for row in data["fit"].values():
        assert set(row) == {"basis", "candidates", "items", "spread"}  # no item's ratio
    for value in data["k_work"].values():
        assert value == tool.rounded(value)  # two significant figures at most
    printed = capsys.readouterr().out
    for secret in ("1234", "2345", "345.7", "3.21", "111.1", "Made-up work item"):
        assert secret not in written and secret not in printed
    calibrated = load_cost_model(calibration=copy)
    assert calibrated.k_work["floor_insulation_screed"] == expected_floor
    # An estimate says whether its own work type was fitted.
    renovations = RenovationCatalogue.load(library)
    pv = next(c for c in renovations if calibrated.measures.get(c.candidate_id, {}).get(
        "work_type") == "pv_install")
    assert "(uncalibrated)" in calibrated.estimate(pv).notes[0]
    wall = renovations.get("insulate_wall.stone_wool_200")
    assert ("(uncalibrated)" in calibrated.estimate(wall).notes[0]) == (
        "facade_board_render" not in fitted)
    assert packaged.read_text(encoding="utf-8") == before


def test_items_of_one_candidate_count_toward_the_minimum():
    from types import SimpleNamespace

    tool = load_tool("calibrate_cost_model")
    model = SimpleNamespace(measures={"a": {"work_type": "w"}, "b": {"work_type": "x"},
                                      "c": {"work_type": "y"}})
    pools = {"p": ("x", "y")}
    fitted = tool.fit(model, {"a": [1.1, 1.3, 1.7], "b": [0.9], "c": [1.2]}, pools=pools)
    # Three posts on one candidate are enough, and the factor is their geometric mean.
    assert fitted["w"] == {"k_work": tool.rounded(statistics.geometric_mean([1.1, 1.3, 1.7])),
                           "basis": "own items", "candidates": 1, "items": 3,
                           "spread": tool.rounded(1.7 / 1.1)}
    # Two items in the pool are not.
    assert set(fitted) == {"w"}
    fitted = tool.fit(model, {"a": [1.1], "b": [0.9, 1.0], "c": [1.2]}, pools={"p": ("w", "x", "y")})
    assert {row["basis"] for row in fitted.values()} == {"pooled: p"}
    assert {row["items"] for row in fitted.values()} == {4}


def test_a_factor_whose_items_disagree_stays_at_one():
    from types import SimpleNamespace

    tool = load_tool("calibrate_cost_model")
    model = SimpleNamespace(measures={"a": {"work_type": "w"}})
    assert tool.fit(model, {"a": [0.5, 1.0, 4.9]}, pools={}) == {}
    assert set(tool.fit(model, {"a": [0.5, 1.0, 4.9]}, pools={}, max_spread=10)) == {"w"}
