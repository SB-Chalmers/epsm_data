"""Price index series per cost centre, for moving a cost between price years."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from importlib.resources import files
from pathlib import Path
from types import MappingProxyType

from .sources import Source, load_sources

BUILDINGS = ("multi_family", "single_family")


@dataclass(frozen=True)
class CostIndex:
    """The yearly price index of one cost centre.

    Parameters
    ----------
    cost_centre : str
        For example ``"material"``, ``"labour"`` or ``"overhead"``.
    building : str
        ``"multi_family"`` or ``"single_family"``.
    values : mapping of int to float
        Index value by year. Only the ratio of two years means anything.
    source : Source
    covers : str, optional
        What the series measures.
    status : str, optional
        ``"sourced"`` or ``"assumed"``.
    provisional_years : tuple of int, optional
        Years whose value is not final, such as a year still being published.
    """

    cost_centre: str
    building: str
    values: dict
    source: Source
    covers: str = ""
    status: str = "sourced"
    provisional_years: tuple = ()

    def __post_init__(self):
        object.__setattr__(self, "provisional_years",
                           tuple(int(y) for y in self.provisional_years))
        if self.building not in BUILDINGS:
            raise ValueError(f"building must be one of {BUILDINGS}")
        if self.status not in {"sourced", "assumed"}:
            raise ValueError("status must be 'sourced' or 'assumed'")
        values = {}
        for year, value in dict(self.values).items():
            if (isinstance(value, bool) or not isinstance(value, (int, float))
                    or not math.isfinite(value) or value <= 0):
                raise ValueError(f"{self.cost_centre} {year}: the index must be a positive number")
            values[int(year)] = float(value)
        if not values:
            raise ValueError(f"{self.cost_centre}: the series has no values")
        object.__setattr__(self, "values", MappingProxyType(dict(sorted(values.items()))))

    @property
    def years(self):
        """First and last year of the series."""
        years = tuple(self.values)
        return years[0], years[-1]

    def factor(self, from_year, to_year, *, growth=None):
        """Return what one unit of ``from_year`` money costs in ``to_year`` prices.

        Parameters
        ----------
        from_year, to_year : int
        growth : float, optional
            Yearly price change assumed after the last year of the series, as a
            fraction such as 0.02. Without it a year after the series raises.

        Raises
        ------
        ValueError
            If a year is before the series, or after it and ``growth`` is not given.
        """
        return self._at(to_year, growth) / self._at(from_year, growth)

    def _at(self, year, growth):
        if isinstance(year, bool) or not isinstance(year, int):
            raise ValueError("A price year must be an integer")
        first, last = self.years
        if first <= year <= last:
            return self.values[year]
        if year > last and growth is not None:
            if isinstance(growth, bool) or not isinstance(growth, (int, float)) or growth <= -1:
                raise ValueError("growth must be a number above -1")
            return self.values[last] * (1.0 + growth) ** (year - last)
        raise ValueError(
            f"The {self.cost_centre} index covers {first} to {last}, not {year}"
            + ("; pass growth= to project it" if year > last else ""))


@dataclass(frozen=True)
class CostIndices:
    """Price index series by cost centre and building type.

    Examples
    --------
    >>> from epsm_data.lifecycle import load_cost_indices
    >>> indices = load_cost_indices()
    >>> round(indices.get("labour").factor(2015, 2025), 2)
    1.26
    >>> round(indices.get("material").factor(2015, 2025), 2)
    1.66
    """

    series: tuple[CostIndex, ...]
    sources: dict[str, Source] = field(default_factory=dict)
    basis: str = ""

    def __post_init__(self):
        keys = [(s.cost_centre, s.building) for s in self.series]
        if len(keys) != len(set(keys)):
            raise ValueError("More than one index for a cost centre and building type")
        object.__setattr__(self, "series", tuple(self.series))

    @property
    def cost_centres(self):
        """Cost centres that have a series, in file order."""
        return tuple(dict.fromkeys(s.cost_centre for s in self.series))

    def get(self, cost_centre, building="multi_family"):
        """Return the series of one cost centre.

        Raises
        ------
        KeyError
            If there is no such series; the message lists the cost centres.
        """
        for item in self.series:
            if (item.cost_centre, item.building) == (cost_centre, building):
                return item
        raise KeyError(f"No {building} index for {cost_centre!r}; "
                       f"cost centres: {', '.join(self.cost_centres)}")

    def __repr__(self):
        return (f"CostIndices({', '.join(self.cost_centres)}; "
                "use .get(cost_centre).factor(from_year, to_year))")


def load_cost_indices(path=None):
    """Read price indices per cost centre; the bundled ``cost_indices.json`` by default.

    Parameters
    ----------
    path : str or Path, optional
        Another file with the same schema, for example with your own price trend.

    Returns
    -------
    CostIndices
    """
    if path is None:
        text = files("epsm_data.datasets.lifecycle").joinpath(
            "cost_indices.json").read_text(encoding="utf-8")
    else:
        text = Path(path).read_text(encoding="utf-8")
    data = json.loads(text)
    if data.get("schema_version") != 1:
        raise ValueError("Unsupported cost index schema")
    sources = load_sources(data.get("sources"))
    series = []
    for item in data["series"]:
        if item["source"] not in sources:
            raise ValueError(f"Unknown source {item['source']!r}")
        series.append(CostIndex(item["cost_centre"], item["building"], item["values"],
                                sources[item["source"]], item.get("covers", ""),
                                item.get("status", "sourced"),
                                tuple(item.get("provisional_years", ()))))
    return CostIndices(tuple(series), sources, data.get("basis", ""))
