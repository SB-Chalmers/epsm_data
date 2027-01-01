import json

import pytest

from epsm_data import Catalogue
from epsm_data.domain.element import surface_resistances


@pytest.fixture(scope="module")
def catalogue():
    return Catalogue.load()


def _configurations(catalogue):
    for aid in catalogue.ids():
        states = [None] if aid.endswith("se07") else ["existing", "standard", "advanced"]
        for state in states:
            yield aid, state


def test_every_configuration_gives_portable_inputs(catalogue):
    for aid, state in _configurations(catalogue):
        inputs = catalogue.reduced_order_inputs(aid, state=state)
        json.dumps(inputs, allow_nan=False)
        archetype = catalogue.get(aid, state=state)
        assert inputs["u_values_w_m2k"] == archetype.envelope_u_values
        assert inputs["window"]["u_value_w_m2k"] == archetype.window.u_value
        assert "WINDOW" not in inputs["room_side_layers"]
        for layers in inputs["room_side_layers"].values():
            assert layers
            for layer in layers:
                assert layer["thickness_m"] > 0
                assert layer["density_kg_m3"] >= 0
                assert layer["conductivity_w_mk"] > 0


def test_room_side_layers_keep_the_u_value(catalogue):
    inputs = catalogue.reduced_order_inputs("mf_se02")
    rsi, rse = surface_resistances("TOP_FLOOR")
    resistance = sum(layer["thickness_m"] / layer["conductivity_w_mk"]
                     for layer in inputs["room_side_layers"]["TOP_FLOOR"])
    assert 1 / (rsi + resistance + rse) == pytest.approx(inputs["u_values_w_m2k"]["TOP_FLOOR"])


def test_layers_start_at_the_room_side(catalogue):
    inputs = catalogue.reduced_order_inputs("sf_se02")
    assert inputs["room_side_layers"]["EXT_WALL"][0]["name"] == "Gypsum plasterboard, 13 mm"
    office = catalogue.reduced_order_inputs("office_se01")
    assert office["room_side_layers"]["INTERMEDIATE_FLOOR"][0]["name"].startswith("Lime-cement plaster")


def test_values_follow_state_and_ventilation(catalogue):
    existing = catalogue.reduced_order_inputs("sf_se02", state="existing")
    advanced = catalogue.reduced_order_inputs("sf_se02", state="advanced")
    assert existing["ventilation"]["topology"] == "S"
    assert advanced["ventilation"]["sensible_recovery_effectiveness"] == 0.8
    assert advanced["infiltration"]["infiltration_ach"] < existing["infiltration"]["infiltration_ach"]
    observed = catalogue.reduced_order_inputs("sf_se02", ventilation="F")
    assert observed["ventilation"]["topology"] == "F"
    assert existing["infiltration"]["reference_height_m"] == 2.5


def test_result_is_a_copy(catalogue):
    first = catalogue.reduced_order_inputs("sf_se02")
    first["ventilation"]["natural_exchange_ach"] = 9
    first["window_to_wall_ratio_by_orientation"]["S"] = 9
    second = catalogue.reduced_order_inputs("sf_se02")
    assert second["ventilation"]["natural_exchange_ach"] == 0.5
    assert second["window_to_wall_ratio_by_orientation"]["S"] == 0.26
