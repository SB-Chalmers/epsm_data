"""Yearly climate factors and energy prices by carrier, for dated operating periods."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from importlib.resources import files
from pathlib import Path

from ..contract import Carrier
from .sources import Source, check_status, load_sources

QUANTITIES = {"climate_factor": "kgCO2e/kWh", "price": "SEK/kWh"}
METHODS = ("constant", "yearly")
EXTENSIONS = (None, "hold_last")


class IncompleteValueError(LookupError):
    """A requested value is not in the dataset yet; it is never treated as zero."""


@dataclass(frozen=True)
class CarrierTrajectory:
    """One carrier's factor or price for each year, from one source.

    Parameters
    ----------
    carrier : str
        A ``Carrier`` value, such as ``"electricity"``.
    quantity : str
        ``"climate_factor"`` (kgCO2e/kWh) or ``"price"`` (SEK/kWh, real).
    scenario : str
        Scenario name, such as ``"constant"`` or ``"lokal_miljohansyn"``.
    unit : str
        Must match the quantity.
    method : str
        ``"constant"``: one value for every year. ``"yearly"``: one value per
        year from ``first_year``, never extrapolated.
    source : Source
        Where the values come from.
    status : str
        ``"sourced"``, ``"assumed"`` or ``"missing"`` (no values yet).
    values : tuple of float
        One value for ``constant``; one per year for ``yearly``.
    first_year : int, optional
        Calendar year of the first value; required for ``yearly``.
    price_year : int, optional
        Price level of a real price.
    extend : str, optional
        ``"hold_last"`` lets a yearly trajectory repeat its last value after its last
        year; without it, years after the end raise ``ValueError``.
    note : str, optional

    Examples
    --------
    >>> from epsm_data.lifecycle import load_carrier_scenarios
    >>> grid = load_carrier_scenarios().get("electricity", "climate_factor", "constant")
    >>> grid.values_for(2030, 3)
    (0.037, 0.037, 0.037)
    """

    carrier: str
    quantity: str
    scenario: str
    unit: str
    method: str
    source: Source
    status: str
    values: tuple[float, ...] = ()
    first_year: int | None = None
    price_year: int | None = None
    extend: str | None = None
    note: str = ""

    def __post_init__(self):
        label = f"{self.carrier}/{self.quantity}/{self.scenario}"
        if self.carrier not in {c.value for c in Carrier}:
            raise ValueError(f"{label}: unknown carrier")
        if QUANTITIES.get(self.quantity) != self.unit:
            raise ValueError(f"{label}: quantity and unit must be one of {QUANTITIES}")
        if self.method not in METHODS:
            raise ValueError(f"{label}: method must be one of {METHODS}")
        if not isinstance(self.source, Source):
            raise ValueError(f"{label}: source must be a Source")
        values = tuple(self.values)
        for value in values:
            if isinstance(value, bool) or not isinstance(value, (int, float)) \
                    or not math.isfinite(value) or value < 0:
                raise ValueError(f"{label}: values must be finite and non-negative")
        check_status(self.status, bool(values), label)
        if self.method == "constant" and len(values) > 1:
            raise ValueError(f"{label}: a constant trajectory has one value")
        if self.method == "yearly" and values and not isinstance(self.first_year, int):
            raise ValueError(f"{label}: a yearly trajectory needs first_year")
        if self.extend not in EXTENSIONS:
            raise ValueError(f"{label}: extend must be one of {EXTENSIONS}")
        object.__setattr__(self, "values", tuple(float(v) for v in values))

    @property
    def complete(self):
        """True when the trajectory has values."""
        return self.status != "missing"

    @property
    def years(self):
        """Calendar years covered, or ``None`` for a constant trajectory."""
        if self.method == "constant" or not self.values:
            return None
        return range(self.first_year, self.first_year + len(self.values))

    def values_for(self, start_year, years):
        """Values for ``years`` consecutive calendar years from ``start_year``.

        Raises
        ------
        IncompleteValueError
            When the trajectory has no values yet.
        ValueError
            When a yearly trajectory does not cover the whole period.
        """
        if not self.complete:
            raise IncompleteValueError(
                f"{self.carrier} {self.quantity} ({self.scenario}) is not in the dataset yet; "
                f"source: {self.source.title}")
        if isinstance(years, bool) or not isinstance(years, int) or years < 1:
            raise ValueError("years must be a positive integer")
        if self.method == "constant":
            return (self.values[0],) * years
        offset = start_year - self.first_year
        if self.extend == "hold_last" and offset >= 0:
            held = self.values + (self.values[-1],) * max(0, offset + years - len(self.values))
            return held[offset:offset + years]
        if offset < 0 or offset + years > len(self.values):
            covered = self.years
            raise ValueError(
                f"{self.carrier} {self.quantity} ({self.scenario}) covers "
                f"{covered.start}-{covered.stop - 1}, not {start_year}-{start_year + years - 1}")
        return self.values[offset:offset + years]

    def describe(self):
        """One-line provenance text for results."""
        return f"{self.source.publisher}, {self.source.title} ({self.source.version})"

    def to_dict(self):
        """Return a JSON-compatible mapping with the source ID."""
        data = {"carrier": self.carrier, "quantity": self.quantity, "scenario": self.scenario,
                "unit": self.unit, "method": self.method, "first_year": self.first_year,
                "values": list(self.values), "source": self.source.source_id,
                "status": self.status, "note": self.note}
        if self.price_year is not None:
            data["price_year"] = self.price_year
        if self.extend is not None:
            data["extend"] = self.extend
        return data

    def __repr__(self):
        span = "constant" if self.method == "constant" else (
            f"{self.years.start}-{self.years.stop - 1}" if self.values else "no years")
        return (f"CarrierTrajectory({self.carrier!r}, {self.quantity!r}, {self.scenario!r}, "
                f"{span}, status={self.status!r})")


@dataclass(frozen=True)
class CarrierScenarios:
    """All carrier trajectories of one dataset, with their sources.

    Examples
    --------
    >>> from epsm_data.lifecycle import load_carrier_scenarios
    >>> scenarios = load_carrier_scenarios()
    >>> scenarios.names("electricity", "climate_factor")[:2]
    ('constant', 'globalt_miljoperspektiv')
    """

    trajectories: tuple[CarrierTrajectory, ...]
    sources: dict[str, Source] = field(default_factory=dict)
    basis: str = ""

    def __post_init__(self):
        keys = [(t.carrier, t.quantity, t.scenario) for t in self.trajectories]
        if len(set(keys)) != len(keys):
            raise ValueError("Each carrier, quantity and scenario may appear once")
        object.__setattr__(self, "trajectories", tuple(self.trajectories))

    def get(self, carrier, quantity, scenario):
        """Return one trajectory; the error lists what is available."""
        carrier = Carrier(carrier).value
        for t in self.trajectories:
            if (t.carrier, t.quantity, t.scenario) == (carrier, quantity, scenario):
                return t
        raise KeyError(f"No {quantity} scenario {scenario!r} for {carrier}; available: "
                       f"{', '.join(self.names(carrier, quantity)) or 'none'}")

    def names(self, carrier, quantity):
        """Scenario names for one carrier and quantity, sorted."""
        carrier = Carrier(carrier).value
        return tuple(sorted(t.scenario for t in self.trajectories
                            if t.carrier == carrier and t.quantity == quantity))

    def incomplete(self):
        """Trajectories that have no values yet."""
        return tuple(t for t in self.trajectories if not t.complete)

    def to_dict(self):
        """Return the dataset as a JSON-compatible mapping."""
        return {"schema_version": 1, "basis": self.basis,
                "sources": {k: s.to_dict() for k, s in self.sources.items()},
                "trajectories": [t.to_dict() for t in self.trajectories]}

    def __repr__(self):
        missing = len(self.incomplete())
        return (f"CarrierScenarios({len(self.trajectories)} trajectories, {missing} missing; "
                "use .get(carrier, quantity, scenario))")


def load_carrier_scenarios(path=None):
    """Read carrier scenarios; the bundled ``carrier_scenarios.json`` by default.

    Parameters
    ----------
    path : str or Path, optional
        Another file with the same schema, for example one with licensed or local values.

    Returns
    -------
    CarrierScenarios
    """
    if path is None:
        text = files("epsm_data.datasets.lifecycle").joinpath(
            "carrier_scenarios.json").read_text(encoding="utf-8")
    else:
        text = Path(path).read_text(encoding="utf-8")
    data = json.loads(text)
    if data.get("schema_version") != 1:
        raise ValueError("Unsupported carrier scenario schema")
    sources = load_sources(data.get("sources"))
    trajectories = []
    for entry in data["trajectories"]:
        entry = dict(entry)
        key = entry.pop("source")
        if key not in sources:
            raise ValueError(f"Unknown source {key!r}")
        trajectories.append(CarrierTrajectory(source=sources[key], **entry))
    return CarrierScenarios(tuple(trajectories), sources, data.get("basis", ""))
