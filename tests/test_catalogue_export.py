import json

import pytest

from epsm_data import Catalogue, __version__
from epsm_data.catalogue.export import (
    FORMAT,
    catalogue_export,
    export_schema,
    write_catalogue_export,
)
from epsm_data.catalogue.keys import content_hash
from epsm_data.cli import main


@pytest.fixture(scope="module")
def export():
    return catalogue_export(Catalogue.load(), source_revision="0123abc")


def test_header_identifies_the_release(export):
    assert export["format"] == FORMAT and export["format_version"] == 1
    assert export["epsm_data_version"] == __version__
    assert export["source_revision"] == "0123abc"
    assert export["content_sha256"] == content_hash(export["catalogue"])
    assert export["counts"]["archetypes"] == 28


def test_export_follows_its_schema(export):
    schema = export_schema()
    assert set(schema["required"]) <= set(export)
    catalogue = schema["properties"]["catalogue"]
    assert set(catalogue["required"]) <= set(export["catalogue"])
    for record in export["catalogue"]["materials"].values():
        assert record["kind"] in {"opaque", "window"}
        assert {"kind", "name", "properties"} <= set(record)
    for archetype in export["catalogue"]["archetypes"].values():
        for state in archetype["states"].values():
            assert state["construction_set_id"] in export["catalogue"]["construction_sets"]


def test_references_resolve_inside_the_file(export):
    c = export["catalogue"]
    for cs in c["construction_sets"].values():
        for element_id in cs["elements"].values():
            element = c["elements"][element_id]
            if element["role"] == "WINDOW":
                assert c["materials"][element["window_material_id"]]["kind"] == "window"
            for component_id in element.get("components", ()):
                for slot in c["components"][component_id]["layers"]:
                    for share in c["layers"][slot["layer_id"]]["materials"]:
                        assert share["material_id"] in c["materials"]


def test_epd_values_are_withheld(export):
    references = export["catalogue"]["carbon_references"]
    assert references
    for record in references.values():
        assert all(value is None for value in record["modules"].values())
        assert "notes" not in record
        assert record["values_withheld"]


def test_write_refuses_to_overwrite_by_default(tmp_path):
    target = tmp_path / "catalogue-export.json"
    catalogue = Catalogue.load()
    write_catalogue_export(target, catalogue)
    with pytest.raises(FileExistsError):
        write_catalogue_export(target, catalogue)
    write_catalogue_export(target, catalogue, source_revision="r2", overwrite=True)
    assert json.loads(target.read_text(encoding="utf-8"))["source_revision"] == "r2"
    assert [p.name for p in tmp_path.iterdir()] == ["catalogue-export.json"]


def test_command_writes_the_export(tmp_path, capsys):
    target = tmp_path / "export.json"
    assert main(["--export", str(target), "--revision", "abc"]) == 0
    assert json.loads(target.read_text(encoding="utf-8"))["source_revision"] == "abc"
    with pytest.raises(SystemExit):
        main(["--revision", "abc"])


def test_renovation_candidates_and_packages_are_included(export):
    renovation = export["renovation"]
    assert export["renovation_sha256"] == content_hash(renovation)
    assert "insulate_wall.stone_wool_200" in renovation["candidates"]
    assert set(renovation["packages"]) >= {"envelope", "windows_ftx", "deep"}
    for package in renovation["packages"].values():
        for step in package["steps"]:
            assert set(step["candidates"]) <= set(renovation["candidates"])
    text = json.dumps(renovation)
    for candidate in renovation["candidates"].values():
        for product in candidate.get("products", ()):
            reference = product.get("carbon_reference")
            if reference and ("S-P-" in json.dumps(reference) or "environdec" in json.dumps(reference)):
                assert all(v is None for v in reference["modules"].values())
    assert "4.96 kg CO2e" not in text


def test_reference_datasets_travel_with_their_sources(export):
    from epsm_data.catalogue.export import REFERENCE_FILES

    reference = export["reference"]
    assert export["reference_sha256"] == content_hash(reference)
    for folder, names in REFERENCE_FILES.items():
        assert sorted(reference[folder]) == sorted(names)
    costs = reference["renovation"]["cost_model"]
    assert costs["currency"] == "SEK" and isinstance(costs["price_year"], int)
    assert costs["sources"] and reference["lifecycle"]["service_lives"]["sources"]
    assert reference["profiles"]["energy_class_bfs_2026_10"]["classes"]
    assert "cost_calibration" not in reference["renovation"]
