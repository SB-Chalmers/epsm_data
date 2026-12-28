"""Days on which Swedish offices, schools and preschools are in use.

``swedish_active_dates`` gives a fixed number of days, as Sveby's normal use needs.
``school_days`` gives a typical school year, whatever its number of days. Employers and
municipalities set their own holidays, so both are EPSM assumptions. They need no
network access.
"""

from datetime import date, timedelta

__all__ = ["easter_sunday", "school_days", "swedish_active_dates", "swedish_holidays"]


def easter_sunday(year):
    """Easter Sunday in ``year``, Gregorian calendar."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7  # noqa: E741
    m = (a + 11 * h + 19 * l) // 433
    month = (h + l - 7 * m + 90) // 25
    return date(year, month, (h + l - 7 * m + 33 * month + 19) % 32)


def swedish_holidays(year):
    """Swedish public holidays and the de facto days off (eves) in ``year``."""
    easter = easter_sunday(year)
    midsummer_eve = next(date(year, 6, d) for d in range(19, 26) if date(year, 6, d).weekday() == 4)
    return {
        date(year, 1, 1), date(year, 1, 6), easter - timedelta(days=2), easter + timedelta(days=1),
        date(year, 5, 1), easter + timedelta(days=39), date(year, 6, 6), midsummer_eve,
        date(year, 12, 24), date(year, 12, 25), date(year, 12, 26), date(year, 12, 31),
    }


def swedish_active_dates(year, n_days, building_type="office"):
    """``n_days`` working days in ``year``: an EPSM calendar assumption, not a Sveby rule.

    Starts from weekdays that are not Swedish holidays, then removes days until
    ``n_days`` remain. For an office, in order: July, the Christmas and New Year break,
    the February sports week (week 8), the autumn week (week 44) and the week after
    Easter. For a school or preschool: the days between Christmas and Epiphany, then
    the summer, outwards from the middle of July.

    Parameters
    ----------
    year : int
        Calendar year.
    n_days : int
        Number of days in use: Sveby's 225 for an office, 220 for a school and 235 for
        a preschool.
    building_type : {'office', 'school', 'preschool'}, optional
        The kind of building.

    Returns
    -------
    tuple of datetime.date
        The days in use, in order.
    """
    days = [date(year, 1, 1) + timedelta(days=i) for i in range((date(year + 1, 1, 1) - date(year, 1, 1)).days)]
    holidays = swedish_holidays(year)
    active = [d for d in days if d.weekday() < 5 and d not in holidays]
    if len(active) < n_days:
        raise ValueError(f"{year} has only {len(active)} working days, fewer than {n_days}")
    if building_type in ("school", "preschool"):
        middle = date(year, 7, 14)
        order = [d for d in active if (d.month, d.day) >= (12, 27) or (d.month, d.day) <= (1, 5)]
        order += sorted((d for d in active if 6 <= d.month <= 8), key=lambda d: (abs(d - middle), d))
    elif building_type == "office":
        easter = easter_sunday(year)
        order = (
            [d for d in active if d.month == 7]
            + [d for d in active if (d.month == 12 and d.day >= 20) or (d.month == 1 and d.day <= 6)]
            + [d for d in active if d.isocalendar()[1] == 8]
            + [d for d in active if d.isocalendar()[1] == 44]
            + [d for d in active if easter + timedelta(days=1) < d <= easter + timedelta(days=7)]
        )
    else:
        raise ValueError(f"building_type is 'office', 'school' or 'preschool', not {building_type!r}")
    to_close = list(dict.fromkeys(order))[: len(active) - n_days]
    result = [d for d in active if d not in set(to_close)]
    if len(result) != n_days:
        raise ValueError(f"Cannot reach {n_days} active days in {year}")
    return tuple(result)


def school_days(year, building_type="school", *, sports_week=8):
    """Typical days in use of a Swedish school or preschool in a calendar year.

    A school is closed on weekends, public holidays and the days between a holiday
    and a weekend at Ascension, and during the breaks: 20 December to 8 January,
    the sports week, the week after Easter, week 44 and 13 June to 17 August. A
    school year has at least 178 days of teaching (Skolförordningen 2011:185,
    chapter 3, section 2), and up to five more for staff.

    A preschool is open all year except weekends, public holidays, 24 December to
    1 January and four weeks in July (weeks 28 to 31), close to the 47 weeks Sveby gives.

    Parameters
    ----------
    year : int
        Calendar year.
    building_type : {'school', 'preschool'}, optional
        The kind of building.
    sports_week : int, optional
        ISO week of the school's sports break, 7 to 10. It differs across Sweden:
        week 7 in Gothenburg and week 9 in Stockholm, for example.

    Returns
    -------
    tuple of datetime.date
        Every day in use, in order.

    Examples
    --------
    >>> days = school_days(2023)
    >>> len(days), days[0].isoformat(), days[-1].isoformat()
    (179, '2023-01-09', '2023-12-19')
    """
    if building_type not in ("school", "preschool"):
        raise ValueError(f"building_type is 'school' or 'preschool', not {building_type!r}")
    if sports_week not in (7, 8, 9, 10):
        raise ValueError(f"sports_week is 7, 8, 9 or 10, not {sports_week!r}")
    easter = easter_sunday(year)
    closed = set(swedish_holidays(year))
    if building_type == "school":
        closed.add(easter + timedelta(days=40))
        closed.update(easter + timedelta(days=n) for n in range(1, 7))

    def in_break(day):
        week, month_day = day.isocalendar()[1], (day.month, day.day)
        if building_type == "preschool":
            return 28 <= week <= 31 or month_day >= (12, 24) or month_day == (1, 1)
        return (
            month_day <= (1, 8)
            or week in (sports_week, 44)
            or (6, 13) <= month_day <= (8, 17)
            or month_day >= (12, 20)
        )

    day, days = date(year, 1, 1), []
    while day.year == year:
        if day.weekday() < 5 and day not in closed and not in_break(day):
            days.append(day)
        day += timedelta(days=1)
    return tuple(days)
