"""The typical Swedish school and preschool calendars."""

from datetime import date, timedelta

import pytest

from epsm_data.swedish_calendar import (
    easter_sunday,
    school_days,
    swedish_active_dates,
    swedish_holidays,
)


def test_a_school_is_closed_in_the_breaks():
    days = school_days(2023)
    assert (len(days), days[0], days[-1]) == (179, date(2023, 1, 9), date(2023, 12, 19))
    closed = {
        "weekend": date(2023, 3, 4), "sports week": date(2023, 2, 22), "week after Easter": date(2023, 4, 12),
        "day after Ascension": date(2023, 5, 19), "summer": date(2023, 7, 5), "autumn break": date(2023, 11, 1),
    }
    assert not set(days) & set(closed.values())
    assert date(2023, 3, 1) in days


def test_the_sports_week_can_be_chosen():
    days = school_days(2023, sports_week=7)
    assert date(2023, 2, 15) not in days and date(2023, 2, 22) in days
    with pytest.raises(ValueError, match="7, 8, 9 or 10"):
        school_days(2023, sports_week=12)


@pytest.mark.parametrize("year", range(2005, 2031))
def test_day_counts_are_close_to_the_rules(year):
    assert 178 <= len(school_days(year)) <= 183
    assert 225 <= len(school_days(year, "preschool")) <= 235


def test_a_preschool_stays_open_in_the_school_breaks():
    days = school_days(2023, "preschool")
    assert date(2023, 2, 22) in days and date(2023, 8, 10) in days
    assert date(2023, 7, 19) not in days and date(2023, 12, 27) not in days
    with pytest.raises(ValueError, match="'school' or 'preschool'"):
        school_days(2023, "office")


def test_holidays():
    assert easter_sunday(2024) == date(2024, 3, 31)
    assert {date(2024, 6, 21), date(2024, 5, 9), date(2024, 6, 6)} <= swedish_holidays(2024)


@pytest.mark.parametrize("year", range(2005, 2031))
@pytest.mark.parametrize("building_type,count", [("office", 225), ("school", 220), ("preschool", 235)])
def test_normal_use_days_have_the_count_and_no_holidays(year, building_type, count):
    days = swedish_active_dates(year, count, building_type)
    assert len(set(days)) == count and list(days) == sorted(days)
    assert all(day.weekday() < 5 for day in days)
    assert not set(days) & swedish_holidays(year)
    assert date(year, 7, 14) not in days
    if building_type != "office":
        assert not any((day.month, day.day) >= (12, 24) or (day.month, day.day) <= (1, 6) for day in days)


def test_a_school_in_normal_use_has_one_summer_break():
    days = swedish_active_dates(2024, 220, "school")
    summer = [date(2024, 6, 1) + timedelta(days=n) for n in range(92)]
    closed = [day for day in summer if day.weekday() < 5 and day not in days and day not in swedish_holidays(2024)]
    assert (closed[0], closed[-1], len(closed)) == (date(2024, 6, 27), date(2024, 7, 31), 25)
