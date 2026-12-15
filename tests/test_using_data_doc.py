"""docs/using-data-in-a-study.md runs as written."""

import re
from pathlib import Path

PAGE = Path(__file__).resolve().parents[1] / "docs" / "using-data-in-a-study.md"
BLOCK = re.compile(r"```python\n(.*?)```", re.DOTALL)


def test_page_runs(capsys):
    namespace = {"__name__": "page"}
    blocks = BLOCK.findall(PAGE.read_text(encoding="utf-8"))
    assert len(blocks) == 8
    for block in blocks:
        exec(compile(block, str(PAGE), "exec"), namespace)  # noqa: S102 - the page is ours
    printed = capsys.readouterr().out
    assert "not_cohort_tested" in printed
    assert "Sourced:" in printed and "EPSM assumption" in printed
    assert namespace["archetype"].archetype_id == "mf_se02"


def test_page_links_resolve():
    text = PAGE.read_text(encoding="utf-8")
    for target in re.findall(r"\]\(((?!https?:)[^)#]+)", text):
        assert (PAGE.parent / target).exists(), target
