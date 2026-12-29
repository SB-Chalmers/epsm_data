import json
from dataclasses import replace

import pytest

from epsm_data import Catalogue
from epsm_data.renovation import (
    PackageStep,
    RenovationCatalogue,
    StandardPackage,
    load_packages,
)


@pytest.fixture(scope="module")
def catalogue():
    return Catalogue.load()


@pytest.fixture(scope="module")
def renovations(catalogue):
    return RenovationCatalogue.load(catalogue)


def _bases(catalogue):
    for archetype_id, record in catalogue.archetype_records.items():
        state = "existing" if "existing" in record["states"] else None
        config = record["states"][state or next(iter(record["states"]))]
        archetype = catalogue.get(archetype_id, state=state)
        topology = archetype.hvac_template.to_dict()["values"]["airflow"]["topology"]
        yield archetype_id, archetype.construction_set, config.get("roof_topology"), topology


def test_bundled_packages_load(renovations):
    assert [p.package_id for p in renovations.packages] == [
        "envelope", "windows_ftx", "deep", "heat_pump"]
    deep = renovations.package("deep")
    assert "upgrade_ventilation.ftx_080" in deep.candidate_ids
    assert "try .select" in repr(deep)
    json.dumps([p.to_dict() for p in renovations.packages])


def test_every_package_installs_on_every_archetype(catalogue, renovations):
    for archetype_id, construction, roof, ventilation in _bases(catalogue):
        for package in renovations.packages:
            selection = package.select(renovations, construction, roof_topology=roof,
                                       ventilation=ventilation)
            assert selection.not_applicable == (), (archetype_id, package.package_id)
            assert len(selection.candidate_ids) == len(package.steps)
            result = construction
            for candidate_id in selection.candidate_ids:
                candidate = renovations.get(candidate_id)
                if candidate.role is None:
                    continue
                for operation in candidate.payload.operations_for(result.elements[candidate.role]):
                    result = operation.apply(result)


def test_roof_alternative_follows_topology(catalogue, renovations):
    envelope = renovations.package("envelope")
    attic = envelope.select(renovations, catalogue.get("sf_se02").construction_set,
                            roof_topology="cold_attic", ventilation="S")
    compact = envelope.select(renovations, catalogue.get("office_se03").construction_set,
                              roof_topology="compact", ventilation="FT")
    assert "insulate_roof.attic_loose_glass_wool_200" in attic.candidate_ids
    assert "insulate_roof.roof_stone_wool_board_150" in compact.candidate_ids


def test_roof_board_fits_a_compact_roof_held_as_top_floor(catalogue, renovations):
    """Core releases a compact roof as TOP_FLOOR, so that is where the board goes (#225)."""
    archetype = catalogue.get("school_se02").construction_set
    # A flat-roofed building keeps the archetype's top floor and has no separate roof.
    school = replace(archetype, elements={
        role: element for role, element in archetype.elements.items()
        if getattr(role, "value", role) != "ROOF"})
    roles = {getattr(role, "value", role) for role in school.elements}
    assert "TOP_FLOOR" in roles and "ROOF" not in roles
    board = renovations.get("insulate_roof.roof_stone_wool_board_150")
    assert board.applies_to(school, roof_topology="compact")
    assert not board.applies_to(school, roof_topology="cold_attic")
    assert not board.applies_to(school)
    envelope = renovations.package("envelope").select(
        renovations, school, roof_topology="compact", ventilation="F")
    assert envelope.not_applicable == ()
    assert "insulate_roof.roof_stone_wool_board_150" in envelope.candidate_ids


def test_missing_step_is_reported_not_raised(catalogue, renovations):
    package = StandardPackage("f_only", "Exhaust fans", [PackageStep(
        "upgrade_ventilation", ["upgrade_ventilation.f"])])
    construction = catalogue.get("mf_se03").construction_set
    selection = package.select(renovations, construction, ventilation="F")
    assert selection.candidate_ids == ()
    assert selection.not_applicable == ("upgrade_ventilation",)
    assert "not applicable" in repr(selection)


def test_packages_must_name_known_candidates_of_the_right_type(renovations):
    wrong_type = StandardPackage("x", "X", [PackageStep("insulate_wall", ["replace_window.u_0_90"])])
    with pytest.raises(ValueError, match="not a insulate_wall candidate"):
        RenovationCatalogue(list(renovations), packages=[wrong_type])
    with pytest.raises(ValueError, match="one step per measure type"):
        StandardPackage("x", "X", [PackageStep("insulate_wall", ["a"]),
                                   PackageStep("insulate_wall", ["b"])])
    with pytest.raises(KeyError, match="available: envelope"):
        renovations.package("missing")


def test_custom_catalogue_path_has_no_bundled_packages(tmp_path, catalogue):
    from importlib.resources import files

    path = tmp_path / "catalogue.json"
    path.write_text(files("epsm_data.datasets.renovation").joinpath("catalogue.json")
                    .read_text(encoding="utf-8"), encoding="utf-8")
    assert RenovationCatalogue.load(catalogue, path).packages == ()
    assert load_packages()[0].basis
