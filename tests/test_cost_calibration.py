"""The calibration tool fits factors to a price book and keeps its prices out of the file."""

import importlib.util
import json
import shutil
from pathlib import Path

import pytest

openpyxl = pytest.importorskip("openpyxl")
pytest.importorskip("epsm_core")

TOOLS = Path(__file__).resolve().parents[1] / "tools"
POSTS = ("7.039", "9.032", "11.024", "6.005", "4.022", "7.029", "9.028",
         "16.029", "16.031", "16.001")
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

    # One candidate priced per m2 on both sides: the factor is price book over model.
    library = Catalogue.load()
    model = load_cost_model()
    candidate = RenovationCatalogue.load(library).get("insulate_basement.floor_eps_45_screed_50")
    modelled = sum(item.rate for item in model.estimate(candidate, k_work=1.0).items)
    indices = load_cost_indices()
    book = sum(value * indices.get(centre).factor(2026, model.price_year)
               for centre, value in (("material", MATERIAL), ("labour", LABOUR),
                                     ("overhead", OVERHEAD)))
    floor = fitted["floor_insulation_screed"]
    assert floor["candidates"] == 1
    assert floor["k_work"] == tool.rounded(book / modelled)

    tool.main([str(export), "--write", "--calibration", str(copy)])
    written = copy.read_text(encoding="utf-8")
    data = json.loads(written)
    assert data["fitted_to"].startswith("Wikells Sektionsdata")
    assert data["k_work"]["floor_insulation_screed"] == floor["k_work"]
    assert data["k_work"]["pv_install"] == 1.0  # not in the price book: untouched
    for value in data["k_work"].values():
        assert value == tool.rounded(value)  # two significant figures at most
    printed = capsys.readouterr().out
    for secret in ("1234", "2345", "345.7", "3.21", "111.1", "Made-up work item"):
        assert secret not in written and secret not in printed
    assert load_cost_model(calibration=copy).k_work["floor_insulation_screed"] == floor["k_work"]
    assert packaged.read_text(encoding="utf-8") == before
