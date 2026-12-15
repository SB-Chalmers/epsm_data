"""End-of-life climate factors (modules C1 to C4) for removed materials."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from importlib.resources import files
from pathlib import Path
from types import MappingProxyType

from .sources import STATUSES, Source, load_sources

MODULES = ("C1", "C2", "C3", "C4")


@dataclass(frozen=True)
class EndOfLifeValue:
    """One module's factor in kg CO2e per kg of removed material.

    Parameters
    ----------
    module : str
        ``"C1"``, ``"C2"``, ``"C3"`` or ``"C4"``.
    value_kgco2e_per_kg : float
    source : Source
    status : str
        ``"sourced"`` or ``"assumed"``. An assumed value is a proxy or rests on an
        EPSM assumption that ``note`` states.
    note : str, optional
    """

    module: str
    value_kgco2e_per_kg: float
    source: Source
    status: str
    note: str = ""

    def __post_init__(self):
        if self.module not in MODULES:
            raise ValueError(f"module must be one of {MODULES}")
        value = self.value_kgco2e_per_kg
        if (isinstance(value, bool) or not isinstance(value, (int, float))
                or not math.isfinite(value) or value < 0):
            raise ValueError(f"{self.module}: the factor must be a non-negative number")
        if self.status not in STATUSES[:2]:
            raise ValueError(f"{self.module}: status must be 'sourced' or 'assumed'")
        if not isinstance(self.source, Source):
            raise ValueError(f"{self.module}: source must be a Source")

    def describe(self):
        """Source, edition and any note in one line, for a result's provenance."""
        text = f"{self.source.publisher}, {self.source.title} ({self.source.version}); {self.status}"
        return f"{text}; {self.note}" if self.note else text


@dataclass(frozen=True)
class EndOfLifeFactor:
    """The four end-of-life modules of one material.

    Parameters
    ----------
    boverket_id : str
        Boverket climate database resource whose production factors the material uses.
    record_id, record_name : str
        The source record that the waste-processing and disposal values come from.
    modules : mapping of str to EndOfLifeValue
        One value for each of C1 to C4.
    also_for : tuple of str, optional
        Identifiers of other carbon references for the same kind of material, such as
        a product declaration that has no end-of-life modules of its own.
    """

    boverket_id: str
    record_id: str
    record_name: str
    modules: dict = field(default_factory=dict)
    also_for: tuple = ()

    def __post_init__(self):
        if set(self.modules) != set(MODULES):
            raise ValueError(f"{self.boverket_id}: needs a value for each of {MODULES}")
        object.__setattr__(self, "modules", MappingProxyType(dict(self.modules)))
        object.__setattr__(self, "also_for", tuple(str(i) for i in self.also_for))

    @property
    def total_kgco2e_per_kg(self):
        """Sum of C1 to C4."""
        return math.fsum(v.value_kgco2e_per_kg for v in self.modules.values())


@dataclass(frozen=True)
class EndOfLifeFactors:
    """End-of-life factors by Boverket resource.

    Examples
    --------
    >>> from epsm_data.lifecycle import load_end_of_life_factors
    >>> factors = load_end_of_life_factors()
    >>> window = factors.get("6000000103")
    >>> window.modules["C3"].value_kgco2e_per_kg
    0.018
    >>> factors.get("no such resource") is None
    True
    """

    entries: tuple[EndOfLifeFactor, ...]
    sources: dict[str, Source] = field(default_factory=dict)
    basis: str = ""

    def __post_init__(self):
        ids = [i for e in self.entries for i in (e.boverket_id, *e.also_for)]
        if len(ids) != len(set(ids)):
            raise ValueError("More than one end-of-life entry for a carbon record")
        object.__setattr__(self, "entries", tuple(self.entries))

    @property
    def boverket_ids(self):
        """Boverket resources that have end-of-life factors, sorted."""
        return tuple(sorted(e.boverket_id for e in self.entries))

    def get(self, identifier):
        """The factors for a Boverket resource or another carbon reference, or None."""
        for entry in self.entries:
            if str(identifier) in (entry.boverket_id, *entry.also_for):
                return entry
        return None

    def __repr__(self):
        return (f"EndOfLifeFactors({len(self.entries)} Boverket resources; "
                "use .get(boverket_id).modules)")


def load_end_of_life_factors(path=None):
    """Read end-of-life factors; the bundled ``end_of_life.json`` by default.

    Parameters
    ----------
    path : str or Path, optional
        Another file with the same schema, for example with project values.

    Returns
    -------
    EndOfLifeFactors
    """
    if path is None:
        text = files("epsm_data.datasets.lifecycle").joinpath(
            "end_of_life.json").read_text(encoding="utf-8")
    else:
        text = Path(path).read_text(encoding="utf-8")
    data = json.loads(text)
    if data.get("schema_version") != 1:
        raise ValueError("Unsupported end-of-life schema")
    sources = load_sources(data.get("sources"))

    def source(key):
        if key not in sources:
            raise ValueError(f"Unknown source {key!r}")
        return sources[key]

    common = {
        module: EndOfLifeValue(module, item["value_kgco2e_per_kg"], source(item["source"]),
                               item["status"], item.get("note", ""))
        for module, item in data["common"].items()}
    entries = []
    for item in data["factors"]:
        own = {
            module: EndOfLifeValue(
                module, item[f"{module.lower()}_kgco2e_per_kg"], source(item["source"]),
                item["status"],
                f"CO2data resource {item['record_id']} ({item['record_name']})"
                + (f". {item['note']}" if item.get("note") else ""))
            for module in ("C3", "C4")}
        entries.append(EndOfLifeFactor(str(item["boverket_id"]), str(item["record_id"]),
                                       item["record_name"], {**common, **own},
                                       tuple(item.get("also_for", ()))))
    return EndOfLifeFactors(tuple(entries), sources, data.get("basis", ""))
