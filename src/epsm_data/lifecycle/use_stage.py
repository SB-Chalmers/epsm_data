"""Use-stage activities of renovation candidates (B1, B2, B3, B5) and water (B7), with sources."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..contract import QuantityDriver
from ..io import read_dataset_json
from .carriers import IncompleteValueError
from .sources import Source, check_status, load_sources

MODULES = ("B1", "B2", "B3", "B5")


def _optional_number(value, label, *, nonnegative=False):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{label} must be a finite number or null")
    if nonnegative and value < 0:
        raise ValueError(f"{label} must not be negative")
    return float(value)


@dataclass(frozen=True)
class UseStageActivity:
    """One recurring activity of a candidate, per unit of a quantity driver.

    ``kgco2e`` and ``cost`` (in the dataset's currency, excluding VAT) are per
    driver unit, each year when ``interval_years`` is None, otherwise each time
    the activity is done. Either may be None when the source does not give it.
    """

    module: str
    driver: str
    kgco2e: float | None
    cost: float | None
    interval_years: float | None = None
    description: str = ""

    def __post_init__(self):
        if self.module not in MODULES:
            raise ValueError(f"Use-stage module must be one of {MODULES}")
        object.__setattr__(self, "driver", QuantityDriver(self.driver).value)
        object.__setattr__(self, "kgco2e", _optional_number(self.kgco2e, "kgco2e"))
        object.__setattr__(self, "cost", _optional_number(self.cost, "cost"))
        if self.kgco2e is None and self.cost is None:
            raise ValueError("A use-stage activity needs carbon, cost or both")
        interval = _optional_number(self.interval_years, "interval_years")
        if interval is not None and interval <= 0:
            raise ValueError("interval_years must be positive")
        object.__setattr__(self, "interval_years", interval)

    def to_dict(self):
        """Return a JSON-compatible mapping."""
        return {"module": self.module, "driver": self.driver, "kgco2e": self.kgco2e,
                "cost": self.cost, "interval_years": self.interval_years,
                "description": self.description}


@dataclass(frozen=True)
class UseStageEntry:
    """What one renovation candidate needs while it is in place.

    ``activities`` is ``()`` when the candidate has none and None when
    ``status`` is ``"missing"``.
    """

    candidate_id: str
    status: str
    source: Source
    activities: tuple[UseStageActivity, ...] | None
    note: str = ""

    def __post_init__(self):
        check_status(self.status, self.activities is not None, self.candidate_id)
        if self.activities is not None:
            object.__setattr__(self, "activities", tuple(self.activities))

    @property
    def complete(self):
        """True when the entry declares its activities (possibly none)."""
        return self.activities is not None


@dataclass(frozen=True)
class WaterFactor:
    """Price and carbon of one m³ of water supplied and treated (B7)."""

    price_per_m3: float | None
    price_status: str
    price_source: Source
    kgco2e_per_m3: float | None
    carbon_status: str
    carbon_source: Source
    price_year: int | None = None
    price_note: str = ""
    carbon_note: str = ""

    def __post_init__(self):
        object.__setattr__(self, "price_per_m3", _optional_number(
            self.price_per_m3, "water price_per_m3", nonnegative=True))
        object.__setattr__(self, "kgco2e_per_m3", _optional_number(
            self.kgco2e_per_m3, "water kgco2e_per_m3", nonnegative=True))
        check_status(self.price_status, self.price_per_m3 is not None, "water price")
        check_status(self.carbon_status, self.kgco2e_per_m3 is not None, "water carbon")


@dataclass(frozen=True)
class UseStageValues:
    """Use-stage activities by renovation candidate, and the water entry.

    Examples
    --------
    >>> from epsm_data.lifecycle import load_use_stage
    >>> values = load_use_stage()
    >>> values.activities("insulate_wall.stone_wool_200")
    ()
    >>> [a.module for a in values.activities("install_heat_pump.air_water")]
    ['B2', 'B2']
    >>> "replace_window.u_0_90" in values.missing
    True
    """

    entries: dict[str, UseStageEntry]
    water: WaterFactor
    currency: str
    price_year: int
    sources: dict[str, Source] = field(default_factory=dict)
    basis: str = ""
    not_covered: dict[str, str] = field(default_factory=dict)

    def __repr__(self):
        return (f"UseStageValues({len(self.entries)} candidates, {len(self.missing)} missing; "
                "use .activities(candidate_id))")

    @property
    def candidates(self):
        """Candidate IDs in the dataset, sorted."""
        return tuple(sorted(self.entries))

    @property
    def missing(self):
        """Candidates whose use stage has no source yet."""
        return tuple(sorted(c for c, e in self.entries.items() if not e.complete))

    def get(self, candidate_id):
        """The entry of one candidate."""
        try:
            return self.entries[candidate_id]
        except KeyError:
            raise KeyError(f"No use-stage entry for {candidate_id!r}") from None

    def activities(self, candidate_id):
        """A candidate's activities; ``()`` when it has none.

        Raises
        ------
        IncompleteValueError
            When the dataset has no source for the candidate yet.
        """
        entry = self.get(candidate_id)
        if not entry.complete:
            raise IncompleteValueError(
                f"Use stage of {candidate_id} is not in the dataset yet: {entry.note}")
        return entry.activities


def load_use_stage(path=None):
    """Read use-stage values; the bundled ``use_stage.json`` by default.

    Parameters
    ----------
    path : str or Path, optional
        Another file with the same schema, for example one with your own values.

    Returns
    -------
    UseStageValues
    """
    data = read_dataset_json("lifecycle", "use_stage.json", path)
    if data.get("schema_version") != 1:
        raise ValueError("Unsupported use-stage dataset version")
    sources = load_sources(data["sources"])

    def source(key, label):
        if key not in sources:
            raise ValueError(f"{label}: unknown source {key!r}")
        return sources[key]

    entries = {}
    for candidate_id, item in data["candidates"].items():
        activities = item.get("activities")
        entries[candidate_id] = UseStageEntry(
            candidate_id=candidate_id,
            status=item["status"],
            source=source(item["source"], candidate_id),
            activities=None if activities is None
            else tuple(UseStageActivity(**a) for a in activities),
            note=item.get("note", ""),
        )
    water = data["water"]
    return UseStageValues(
        entries=entries,
        water=WaterFactor(
            price_per_m3=water["price_per_m3"],
            price_status=water["price_status"],
            price_source=source(water["price_source"], "water price"),
            kgco2e_per_m3=water["kgco2e_per_m3"],
            carbon_status=water["carbon_status"],
            carbon_source=source(water["carbon_source"], "water carbon"),
            price_year=water.get("price_year"),
            price_note=water.get("price_note", ""),
            carbon_note=water.get("carbon_note", ""),
        ),
        currency=data["currency"],
        price_year=data["price_year"],
        sources=sources,
        basis=data.get("basis", ""),
        not_covered=dict(data.get("not_covered", {})),
    )
