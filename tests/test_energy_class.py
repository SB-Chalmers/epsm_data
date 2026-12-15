"""Boverket's energy performance number and A to G class (BFS 2026:9, BFS 2026:10)."""

import math

import pytest

from epsm_data.profiles import energy_class, energy_performance_number, load_standard_record


def test_weighting_factors_are_bfs_2026_9_table_1():
    weights = load_standard_record("energy_class_bfs_2026_10")["energy_performance_number"][
        "weighting_factors"
    ]
    assert weights == {
        "electricity": 1.8,
        "district_heating": 0.7,
        "district_cooling": 0.6,
        "renewable_fuel": 0.6,
        "fossil_fuel": 1.8,
    }


def test_energy_performance_number_weights_each_carrier():
    etal = energy_performance_number(
        {
            "electricity": 1000,
            "district_heating": 10000,
            "district_cooling": 500,
            "renewable_fuel": 100,
            "fossil_fuel": 50,
        },
        100,
    )
    assert etal == pytest.approx(
        (1.8 * 1000 + 0.7 * 10000 + 0.6 * 500 + 0.6 * 100 + 1.8 * 50) / 100
    )


@pytest.mark.parametrize(
    ("delivered", "area", "match"),
    [
        ({"fuel": 1}, 100, "Unknown carrier"),
        ({"electricity": -1}, 100, "nonnegative"),
        ({"electricity": math.nan}, 100, "finite"),
        ({"electricity": 1}, 0, "Atemp"),
    ],
)
def test_energy_performance_number_refuses_bad_input(delivered, area, match):
    with pytest.raises(ValueError, match=match):
        energy_performance_number(delivered, area)


# Highest Etal for classes A to F at Fgeo 1.0, from BFS 2026:10 bilaga 1 (a + b).
FGEO_ONE = {
    ("small_house", 80): [90, 119, 148, 176, 205, 239],
    ("small_house", 100): [86, 110, 134, 158, 182, 213],
    ("small_house", 150): [81, 100, 119, 138, 157, 184],
    ("multi_family", None): [68, 83, 98, 112, 127, 144],
    ("office", None): [68, 93, 118, 142, 167, 204],
    ("education", None): [74, 101, 129, 156, 183, 229],
    ("hospital", None): [111, 131, 151, 171, 191, 238],
    ("hotel_and_restaurant", None): [92, 131, 170, 209, 248, 301],
    ("sports", None): [81, 114, 146, 179, 211, 260],
    ("retail_and_culture", None): [89, 111, 133, 154, 176, 217],
    ("other", None): [40, 77, 114, 150, 187, 239],
}


@pytest.mark.parametrize(("selector", "limits"), FGEO_ONE.items())
def test_class_limits_match_the_regulation(selector, limits):
    category, atemp = selector
    result = energy_class(
        0, category, municipality_code="0180", atemp_m2=atemp
    )  # Stockholm, Fgeo 1.0
    assert result.fgeo == 1.0
    assert list(result.limits.values()) == pytest.approx(limits)
    assert result.letter == "A"


def test_class_letter_and_fgeo_scaling():
    # Kiruna has Fgeo 1.8: multi-family limits are 39 + 29·1.8 = 91.2 for A, 51 + 93·1.8 = 218.4 for F.
    kiruna = energy_class(91.2, "multi_family", municipality_code="2584")
    assert (kiruna.fgeo, kiruna.limits["A"], kiruna.limits["F"], kiruna.letter) == (
        1.8,
        91.2,
        218.4,
        "A",
    )
    assert energy_class(91.3, "multi_family", municipality_code="2584").letter == "B"
    assert energy_class(218.5, "multi_family", municipality_code="2584").letter == "G"
    assert energy_class(100, "multi_family", municipality_code="0180").letter == "D"


def test_small_house_bands_follow_atemp():
    assert (
        energy_class(0, "small_house", municipality_code="0180", atemp_m2=89.9).category
        == "small_house_under_90"
    )
    assert (
        energy_class(0, "small_house", municipality_code="0180", atemp_m2=90).category
        == "small_house_90_to_130"
    )
    assert (
        energy_class(0, "small_house", municipality_code="0180", atemp_m2=130).category
        == "small_house_from_130"
    )


@pytest.mark.parametrize(
    ("args", "kwargs", "match"),
    [
        ((100, "small_house"), {"municipality_code": "0180"}, "Atemp"),
        ((100, "small_house_from_130"), {"municipality_code": "0180"}, "Unsupported"),
        ((100, "warehouse"), {"municipality_code": "0180"}, "Unsupported"),
        ((100, "multi_family"), {"municipality_code": "9999"}, "municipality"),
        ((-1, "multi_family"), {"municipality_code": "0180"}, "nonnegative"),
    ],
)
def test_energy_class_refuses_bad_selectors(args, kwargs, match):
    with pytest.raises(ValueError, match=match):
        energy_class(*args, **kwargs)
