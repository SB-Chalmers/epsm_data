"""The public range check runs on public data and keeps the docs table current."""

import importlib.util
from pathlib import Path

import pytest

pytest.importorskip("epsm_core")

TOOL = Path(__file__).resolve().parents[1] / "tools" / "check_public_costs.py"


def load_tool():
    spec = importlib.util.spec_from_file_location("check_public_costs", TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_public_check_rows_and_docs_table_agree(tmp_path):
    tool = load_tool()
    rows = tool.compare()
    by_id = {row["candidate"]: row for row in rows}
    assert "insulate_wall.stone_wool_100" in by_id and "install_pv.roof_south_15" in by_id
    for row in rows:
        assert row["uncalibrated"] > 0 and row["calibrated"] > 0
    # The facade's increment is the whole job less the job without insulation.
    facade = by_id["insulate_wall.stone_wool_100"]
    assert facade["increment"] == pytest.approx(facade["calibrated"] * 3900 / 700)
    assert by_id["install_pv.roof_south_15"]["increment"] is None
    # The table in the docs is the one the tool writes now.
    assert tool.table(rows) in tool.DOC.read_text(encoding="utf-8")
    doc = tmp_path / "doc.md"
    doc.write_text("no block here\n", encoding="utf-8")
    with pytest.raises(ValueError, match="public-check"):
        tool.write("x", doc)
