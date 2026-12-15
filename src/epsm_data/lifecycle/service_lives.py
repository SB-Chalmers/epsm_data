"""Service lives of building components, for replacing existing parts in LCA."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from importlib.resources import files
from pathlib import Path

from ..catalogue.keys import ERAS
from .carriers import IncompleteValueError
from .sources import Source, check_status, load_sources


@dataclass(frozen=True)
class ServiceLife:
    """How long one kind of component lasts, from one source.

    Parameters
    ----------
    component : str
        Component kind, such as ``"window"`` or ``"roof_covering"``.
    service_life_years : float or None
        ``None`` only when ``status`` is ``"missing"``.
    source : Source
    status : str
        ``"sourced"``, ``"assumed"`` or ``"missing"``.
    eras : tuple of str, optional
        Construction eras (``"SE.01"``-``"SE.07"``) the entry is limited to; empty
        means every era.
    note : str, optional
    """

    component: str
    service_life_years: float | None
    source: Source
    status: str
    eras: tuple[str, ...] = ()
    note: str = ""

    def __post_init__(self):
        if not isinstance(self.component, str) or not self.component.strip():
            raise ValueError("component must be non-empty text")
        years = self.service_life_years
        if years is not None and (isinstance(years, bool) or not isinstance(years, (int, float))
                                  or not math.isfinite(years) or years <= 0):
            raise ValueError(f"{self.component}: service life must be positive")
        check_status(self.status, years is not None, self.component)
        eras = tuple(self.eras or ())
        unknown = set(eras) - set(ERAS)
        if unknown:
            raise ValueError(f"{self.component}: unknown eras {sorted(unknown)}")
        if not isinstance(self.source, Source):
            raise ValueError(f"{self.component}: source must be a Source")
        object.__setattr__(self, "eras", eras)

    @property
    def complete(self):
        """True when the entry has a value."""
        return self.status != "missing"

    def to_dict(self):
        """Return a JSON-compatible mapping with the source ID."""
        return {"component": self.component, "service_life_years": self.service_life_years,
                "eras": list(self.eras) or None, "source": self.source.source_id,
                "status": self.status, "note": self.note}


@dataclass(frozen=True)
class ServiceLives:
    """Service lives by component, with era-specific entries taking precedence.

    Examples
    --------
    >>> from epsm_data.lifecycle import load_service_lives
    >>> lives = load_service_lives()
    >>> lives.years("window")
    40.0
    >>> lives.remaining("window", installed=1995, assessment_year=2026)
    9.0
    """

    entries: tuple[ServiceLife, ...]
    sources: dict[str, Source] = field(default_factory=dict)
    basis: str = ""

    def __post_init__(self):
        seen = set()
        for entry in self.entries:
            for era in entry.eras or (None,):
                key = (entry.component, era)
                if key in seen:
                    raise ValueError(f"{entry.component}: more than one entry for era {era}")
                seen.add(key)
        object.__setattr__(self, "entries", tuple(self.entries))

    @property
    def components(self):
        """Component kinds in the dataset, sorted."""
        return tuple(sorted({e.component for e in self.entries}))

    def get(self, component, *, era=None):
        """The entry for ``component``: era-specific if one exists, else the general one."""
        if era is not None and era not in ERAS:
            raise ValueError(f"Unknown era {era!r}")
        general = None
        for entry in self.entries:
            if entry.component != component:
                continue
            if era is not None and era in entry.eras:
                return entry
            if not entry.eras:
                general = entry
        if general is None:
            raise KeyError(f"No service life for {component!r}"
                           f"{'' if era is None else ' in ' + era}; available: "
                           f"{', '.join(self.components)}")
        return general

    def years(self, component, *, era=None):
        """Service life in years.

        Raises
        ------
        IncompleteValueError
            When the dataset has no value for the component yet.
        """
        entry = self.get(component, era=era)
        if not entry.complete:
            raise IncompleteValueError(
                f"Service life of {component} is not in the dataset yet; "
                f"source: {entry.source.title}")
        return float(entry.service_life_years)

    def remaining(self, component, *, installed, assessment_year, era=None):
        """Years left before the first replacement; 0 when the part is already due.

        Parameters
        ----------
        installed : int
            Install year, for example the construction year or the last renovation.
        assessment_year : int
            First year of the assessment period.
        """
        if assessment_year < installed:
            raise ValueError("assessment_year is before the install year")
        return max(0.0, self.years(component, era=era) - (assessment_year - installed))

    def incomplete(self):
        """Entries that have no value yet."""
        return tuple(e for e in self.entries if not e.complete)

    def to_dict(self):
        """Return the dataset as a JSON-compatible mapping."""
        return {"schema_version": 1, "basis": self.basis,
                "sources": {k: s.to_dict() for k, s in self.sources.items()},
                "service_lives": [e.to_dict() for e in self.entries]}

    def __repr__(self):
        return (f"ServiceLives({len(self.components)} components, "
                f"{len(self.incomplete())} missing; use .years(component, era=...))")


def load_service_lives(path=None):
    """Read service lives; the bundled ``service_lives.json`` by default.

    Parameters
    ----------
    path : str or Path, optional
        Another file with the same schema, for example one with licensed values.

    Returns
    -------
    ServiceLives
    """
    if path is None:
        text = files("epsm_data.datasets.lifecycle").joinpath(
            "service_lives.json").read_text(encoding="utf-8")
    else:
        text = Path(path).read_text(encoding="utf-8")
    data = json.loads(text)
    if data.get("schema_version") != 1:
        raise ValueError("Unsupported service life schema")
    sources = load_sources(data.get("sources"))
    entries = []
    for item in data["service_lives"]:
        item = dict(item)
        key = item.pop("source")
        if key not in sources:
            raise ValueError(f"Unknown source {key!r}")
        item["eras"] = tuple(item.get("eras") or ())
        entries.append(ServiceLife(source=sources[key], **item))
    return ServiceLives(tuple(entries), sources, data.get("basis", ""))
