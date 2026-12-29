"""Own materials: search Boverket, author a material, make layers, insulate."""

import pickle

import pytest

from epsm_data import Catalogue, Material, RenovationCatalogue
from epsm_data.renovation import RenovationCandidate

HEMP = "6000000201"
CELLULOSE_LOOSE_FILL = "6000000137"


def test_search_finds_materials_in_english_and_swedish():
    english = Material.search_boverket("hemp insulation")
    assert HEMP in [entry.boverket_id for entry in english]
    assert HEMP in [entry.boverket_id for entry in Material.search_boverket("hampaisolering")]
    printed = repr(english)
    assert HEMP in printed and "0.04" in printed and "from_boverket" in printed
    assert "No material found" in repr(Material.search_boverket("no such thing"))


def test_search_leaves_out_what_is_not_a_material_by_weight():
    assert not Material.search_boverket("district heating")
    assert len(Material.search_boverket()) > 150


def test_boverket_fills_in_what_it_states():
    hemp = Material.from_boverket(HEMP)
    assert (hemp.conductivity, hemp.density) == (0.040, 36.0)
    assert hemp.specific_heat == 1600
    assert hemp.boverket_id == HEMP
    assert hemp.embodied_carbon.A1_A3_conservative == 0.805


@pytest.mark.parametrize("identifier, conductivity, density", [
    ("6000000001", 0.035, 18.7),
    ("6000000136", 0.038, 50.0),
    ("6000000222", 0.085, 450.0),
])
def test_other_records_agree_with_boverkets_text(identifier, conductivity, density):
    material = Material.from_boverket(identifier)
    assert (material.conductivity, material.density) == (conductivity, density)


@pytest.mark.parametrize("identifier", [CELLULOSE_LOOSE_FILL, "6000000227", "6000000213"])
def test_several_values_or_a_range_must_be_chosen(identifier):
    with pytest.raises(ValueError, match="no single value.*conductivity=.*Boverket's text"):
        Material.from_boverket(identifier)
    chosen = Material.from_boverket(identifier, conductivity=0.040, density=35)
    assert (chosen.conductivity, chosen.density) == (0.040, 35)


def test_unknown_materials_and_metals():
    with pytest.raises(ValueError, match="Material.search_boverket"):
        Material.from_boverket("1")
    with pytest.raises(ValueError, match="specific_heat"):
        Material.from_boverket("6000000221", conductivity=50, density=7800)


def test_a_changed_product_is_another_material():
    first = Material.from_boverket(HEMP)
    other = Material.from_boverket(HEMP, conductivity=0.038)
    assert first.uuid != other.uuid
    assert first == Material.from_boverket(HEMP)


def test_own_layers_become_a_candidate_the_catalogue_can_hold():
    hemp = Material.from_boverket(HEMP)
    layer = hemp.layer(thickness_mm=120)
    assert layer.r_value == pytest.approx(3.0)
    walls = RenovationCandidate.insulation("wall", [layer], side="inside")
    thicker = RenovationCandidate.insulation("wall", hemp.layer(thickness_mm=150), side="inside")
    softer = RenovationCandidate.insulation(
        "wall", hemp.with_changes(conductivity=0.038).layer(thickness_mm=120), side="inside")
    assert len({walls.candidate_id, thicker.candidate_id, softer.candidate_id}) == 3
    assert walls.payload.side == "interior" and walls.cost is None

    renovations = RenovationCatalogue.load(Catalogue.load())
    extended = renovations.with_candidates(walls)
    assert walls.candidate_id in extended and walls.candidate_id not in renovations
    assert [p.package_id for p in extended.packages] == [p.package_id for p in renovations.packages]
    # Sealed joints follow an insulated wall, as for the catalogue's own measures.
    companions = extended.get(walls.candidate_id).companion_candidates
    assert [c.measure_type for c in companions] == ["seal_envelope"]


@pytest.mark.parametrize("part, role, side", [
    ("attic", "TOP_FLOOR", "exterior"), ("roof", "ROOF", "exterior"),
    ("basement_wall", "BASEMENT_WALL", "interior"), ("floor", "GROUND_FLOOR", "interior"),
    ("basement_ceiling", "GROUND_FLOOR", "exterior"),
])
def test_other_parts(part, role, side):
    layer = Material.from_boverket(HEMP).layer(thickness_mm=100)
    candidate = RenovationCandidate.insulation(part, layer)
    assert (candidate.role.value, candidate.payload.side) == (role, side)


def test_mistakes_say_what_to_write():
    hemp = Material.from_boverket(HEMP)
    layer = hemp.layer(thickness_mm=100)
    with pytest.raises(ValueError, match="attic"):
        RenovationCandidate.insulation("window", layer)
    with pytest.raises(ValueError, match="'inside'"):
        RenovationCandidate.insulation("wall", layer, side="interior")
    with pytest.raises(TypeError, match="thickness_mm"):
        RenovationCandidate.insulation("wall", hemp)


def test_a_catalogue_with_own_measures_can_go_to_other_processes():
    hemp = Material.from_boverket(HEMP)
    own = RenovationCandidate.insulation("wall", hemp.layer(thickness_mm=100))
    renovations = RenovationCatalogue.load(Catalogue.load()).with_candidates(own)
    copy = pickle.loads(pickle.dumps(renovations))
    assert list(copy) == list(renovations)
