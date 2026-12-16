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
         "16.029", "16.031", "16.001", "9.029", "4.009", "9.031", "9.025", "7.031", "6.004")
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
    lines = workbook.create_sheet("Resources")
    lines.append(["Code", "Row", "Resource", "Material_SEK", "Labour_h", "Subcontractor_SEK"])
    tool = load_tool("wikells_cost_overlay")
    used = {(code, row) for variants in tool.COMPOSITES.values() for parts in variants
            for code, row, _ in parts}
    used |= {(code, row) for entries in tool.MATERIAL_LINES.values()
             for code, row, _ in entries}
    for code, row in sorted(used):
        lines.append([code, row, f"Made-up line {code}/{row}", 123.45, 0.432, 0.0])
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
                           overlay_tool.build_alternatives(export),
                           overlay_tool.build_composites(export))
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
    # Ceiling boards and floor screed have one candidate each, compared with three
    # estimates rebuilt from resource lines each, so each can rest on its own items.
    assert candidates["floor_insulation_screed"] == candidates["ceiling_boards"] == 1
    assert len(by_work["floor_insulation_screed"]) == len(by_work["ceiling_boards"]) == 3
    floor = fitted.get("floor_insulation_screed")
    assert floor is None or (floor["basis"] == "own items" and floor["items"] == 3)
    assert fitted["interior_lining"]["basis"] == "own items"
    expected_floor = floor["k_work"] if floor else 1.0
    # The ranking check gives rank statistics only.
    for row in report["ranking"].values():
        assert set(row) == {"candidates", "spearman", "pairs_swapped", "largest_rank_shift"}
        assert row["candidates"] >= 10
    # The material check reports factors with three or more lines, and no line's price.
    assert set(report["materials"]) == set(overlay_tool.MATERIAL_LINES)
    for row in report["materials"].values():
        assert row["lines"] >= 3 and set(row) == {"ratio", "lines", "spread", "within_spread"}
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
    for secret in ("1234", "2345", "345.7", "3.21", "111.1", "123.4", "0.432", "Made-up"):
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


def test_a_composite_scales_material_only_and_adds_the_posts_overhead():
    tool = load_tool("wikells_cost_overlay")
    posts = {"1.001": {"Labour_h": 2.0, "Labour_SEK": 800.0, "Direct_cost_SEK": 1000.0,
                       "Overhead_SEK": 100.0}}
    lines = {("1.001", 1): {"Material_SEK": 50.0, "Labour_h": 0.5, "Subcontractor_SEK": 0.0},
             ("1.001", 2): {"Material_SEK": 20.0, "Labour_h": 0.25, "Subcontractor_SEK": 10.0}}
    result = tool.composite(posts, lines, (("1.001", 1, 2.0), ("1.001", 2, 1.0)))
    items = {item["category"]: item for item in result["items"]}
    assert items["material"]["rate"] == 120.0            # 2 x 50 + 20
    assert items["labour"]["rate"] == 300.0              # 0.75 h at 400 SEK/h
    assert items["labour"]["labour_hours"] == 0.75
    assert items["subcontractor"]["rate"] == 10.0
    assert items["overhead"]["rate"] == 43.0             # 10 % of 430
    assert result["coverage"] == "complete"


def test_rank_agreement():
    tool = load_tool("calibrate_cost_model")
    same = tool.rank_agreement([1, 2, 3, 4], [10, 20, 30, 40])
    assert same == {"candidates": 4, "spearman": 1.0, "pairs_swapped": 0.0,
                    "largest_rank_shift": 0}
    swapped = tool.rank_agreement([1, 2, 3, 4], [20, 10, 30, 40])
    assert swapped["pairs_swapped"] == round(1 / 6, 2) and swapped["largest_rank_shift"] == 1
