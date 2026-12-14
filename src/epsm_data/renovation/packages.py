"""Ready-made renovation packages built from catalogue candidates.

A package is data: a name and ordered steps, each naming a measure type and the
candidates that may fill it. Choosing targets, quantities and impacts stays with
Core and LCA. For one building, ``StandardPackage.select`` picks the first
candidate of each step that applies to its construction, roof and ventilation.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from importlib.resources import files
from pathlib import Path

from .candidates import MEASURE_TYPES


@dataclass(frozen=True)
class PackageStep:
    """One step of a package: a measure type and its candidates, preferred first.

    Parameters
    ----------
    measure_type : str
        A key of ``MEASURE_TYPES``.
    candidates : tuple of str
        Candidate IDs of that measure type, in order of preference.
    """

    measure_type: str
    candidates: tuple[str, ...]

    def __post_init__(self):
        if self.measure_type not in MEASURE_TYPES:
            raise ValueError(f"Unknown measure type: {self.measure_type}")
        object.__setattr__(self, "candidates", tuple(self.candidates))
        if not self.candidates or any(not isinstance(c, str) or not c.strip()
                                      for c in self.candidates):
            raise ValueError(f"{self.measure_type}: a step needs candidate IDs")
        if len(set(self.candidates)) != len(self.candidates):
            raise ValueError(f"{self.measure_type}: repeated candidate")

    def to_dict(self):
        return {"measure_type": self.measure_type, "candidates": list(self.candidates)}


@dataclass(frozen=True)
class PackageSelection:
    """The candidates a package gives one building, and the steps that did not apply.

    Attributes
    ----------
    package_id : str
        The package selected from.
    candidate_ids : tuple of str
        One candidate per applicable step, in package order. Companion measures are
        not listed: Core adds them with their hosts.
    not_applicable : tuple of str
        Measure types of the steps with no candidate for this building.
    """

    package_id: str
    candidate_ids: tuple[str, ...]
    not_applicable: tuple[str, ...] = ()

    def __repr__(self):
        skipped = f", not applicable: {', '.join(self.not_applicable)}" if self.not_applicable else ""
        return f"PackageSelection({self.package_id!r}, {len(self.candidate_ids)} measures{skipped})"


@dataclass(frozen=True)
class StandardPackage:
    """A named, ready-made renovation package.

    Parameters
    ----------
    package_id, name : str
        Stable identity and display name.
    steps : tuple of PackageStep
        Measures in the order they are applied, one step per measure type.
    description : str, optional
        What the package does, in one sentence.
    """

    package_id: str
    name: str
    steps: tuple[PackageStep, ...]
    description: str = ""
    basis: str = field(default="", repr=False)

    def __post_init__(self):
        if not self.package_id.strip() or not self.name.strip():
            raise ValueError("Packages require an identity and a name")
        steps = tuple(s if isinstance(s, PackageStep) else PackageStep(**s) for s in self.steps)
        if not steps:
            raise ValueError(f"{self.package_id}: a package needs at least one step")
        types = [s.measure_type for s in steps]
        if len(set(types)) != len(types):
            raise ValueError(f"{self.package_id}: one step per measure type")
        object.__setattr__(self, "steps", steps)

    def __repr__(self):
        types = ", ".join(s.measure_type for s in self.steps)
        return f"StandardPackage({self.package_id!r}: {types}; try .select(...))"

    @property
    def candidate_ids(self):
        """Every candidate the package may use, in step order."""
        return tuple(c for step in self.steps for c in step.candidates)

    def select(self, renovations, construction, *, roof_topology=None, ventilation=None,
               heating=None):
        """Pick the candidates this package gives one building.

        Parameters
        ----------
        renovations : RenovationCatalogue
            Catalogue holding the candidates.
        construction : ConstructionSet
            The building's current construction, for example
            ``catalogue.get(archetype_id).construction_set``.
        roof_topology : str, optional
            ``"cold_attic"`` or ``"compact"``; roof candidates that name a topology
            need it.
        ventilation : str, optional
            The building's current system (S, F, FT or FTX).
        heating : str, optional
            The building's current space-heating carrier (``district_heat``,
            ``electric_direct``, ``fuel`` or ``heat_pump``).

        Returns
        -------
        PackageSelection
        """
        chosen, skipped = [], []
        for step in self.steps:
            for candidate_id in step.candidates:
                candidate = renovations.get(candidate_id)
                if candidate.applies_to(construction, roof_topology=roof_topology,
                                        ventilation=ventilation, heating=heating):
                    chosen.append(candidate_id)
                    break
            else:
                skipped.append(step.measure_type)
        return PackageSelection(self.package_id, tuple(chosen), tuple(skipped))

    def to_dict(self):
        return {"package_id": self.package_id, "name": self.name,
                "description": self.description,
                "steps": [s.to_dict() for s in self.steps]}


def load_packages(path=None):
    """Read package definitions; the bundled ``packages.json`` by default.

    Returns
    -------
    tuple of StandardPackage
    """
    if path is None:
        text = files("epsm_data.datasets.renovation").joinpath("packages.json").read_text(
            encoding="utf-8")
    else:
        text = Path(path).read_text(encoding="utf-8")
    data = json.loads(text)
    if data.get("schema_version") != 1:
        raise ValueError("Unsupported renovation package schema")
    packages = tuple(StandardPackage(**{**p, "basis": data.get("basis", "")})
                     for p in data["packages"])
    ids = [p.package_id for p in packages]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate package ID")
    return packages
