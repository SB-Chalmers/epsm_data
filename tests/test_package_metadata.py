"""Package metadata a release relies on."""

import tomllib
from pathlib import Path

from epsm_data import __version__

PYPROJECT = Path(__file__).resolve().parents[1] / "pyproject.toml"


def test_version_is_static_and_matches_the_package():
    project = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["project"]
    assert "version" not in project.get("dynamic", [])
    assert project["version"] == __version__


def test_metadata_has_what_an_index_page_needs():
    project = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["project"]
    assert project["readme"] == "README.md"
    assert project["license"] == "MIT"
    assert {"Repository", "Issues"} <= set(project["urls"])


def test_package_help_has_a_first_example_that_runs():
    import epsm_data
    from epsm_data import Catalogue, RenovationCatalogue

    text = epsm_data.__doc__
    assert "First steps" in text and "docs/catalogue.md" in text
    catalogue = Catalogue.load()
    archetype = catalogue.for_year("multi_family", 1970, state="existing")
    assert archetype.envelope_u_values["EXT_WALL"] > 0
    renovations = RenovationCatalogue.load(catalogue)
    assert renovations.packages and renovations.package("envelope") is not None
    # The printout must name things that work as written.
    assert repr(renovations).endswith("try .filter() or .packages)")
