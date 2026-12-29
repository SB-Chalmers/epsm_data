"""Materials from Boverket's climate database: search by name, then author one.

Boverket states climate impact for every material, a density for most of them and a
conductivity for most insulation. The conductivity stands in a sentence of the record,
and is used only when that record names one value. Nothing else is filled in silently:
a missing density or conductivity must be given, and the assumed heat capacity is
documented on :meth:`epsm_data.Material.from_boverket`.
"""

import re
from dataclasses import dataclass
from functools import lru_cache
from uuid import NAMESPACE_URL, uuid5

from ..domain.material import OpaqueMaterial
from ..io import read_dataset_json
from .records import boverket_carbon_modules, carbon_record

#: Typical design values, rounded, for mineral and for plant-based materials, J/(kg K).
#: EPSM assumptions: Boverket gives no heat capacity.
HEAT_CAPACITY = {"mineral": 1000.0, "plant-based": 1600.0}
#: Metals are far from both assumptions, so their heat capacity has to be given.
_DENSEST_ASSUMED = 3000.0

_NUMBER = r"\d+(?:\.\d+)?"
_CONDUCTIVITY = re.compile(
    rf"lambda(?:\s+value)?\s*(?:λ\s*)?({_NUMBER})(\s*[-–]\s*{_NUMBER})?\s*W/\(mK\)", re.I
)


@dataclass(frozen=True)
class BoverketEntry:
    """One material in Boverket's climate database; None means Boverket gives no value."""

    boverket_id: str
    name: str
    swedish_name: str
    conductivity: float | None
    density: float | None
    carbon_kgco2e_per_kg: float | None


class BoverketEntries(tuple):
    """Search results: a tuple of :class:`BoverketEntry` that prints as a table."""

    def __repr__(self):
        if not self:
            return "No material found; try one word, such as Material.search_boverket('insulation')"
        shown = [("boverket_id", "W/(m K)", "kg/m3", "kg CO2e/kg", "name")]
        for entry in self:
            numbers = (entry.conductivity, entry.density, entry.carbon_kgco2e_per_kg)
            shown.append((entry.boverket_id, *("-" if n is None else f"{n:g}" for n in numbers),
                          entry.name))
        widths = [max(len(row[i]) for row in shown) for i in range(4)]
        lines = ["  ".join([*(cell.ljust(width) for cell, width in zip(row, widths)), row[4]])
                 for row in shown]
        return "\n".join([*lines, "", "- means Boverket gives no single value. "
                          "Next: Material.from_boverket(boverket_id)"])


@lru_cache(maxsize=1)
def _resources():
    """Boverket's materials by ID; energy and products not counted in kg are left out."""
    found = {}
    for resource in read_dataset_json("sources", "boverket.json")["Resources"]:
        groups = {c["Text"] for c in resource.get("Categories") or ()
                  if c["ClassificationType"] == "Boverket"}
        if resource["InventoryUnit"] == "kg" and "Energy and fuel" not in groups:
            found[str(resource["ResourceId"])] = resource
    return found


def _conductivity(resource):
    """The record's conductivity when it names exactly one value, else None."""
    values = _CONDUCTIVITY.findall(resource.get("ComparativeProperty") or "")
    if len(values) != 1 or values[0][1]:
        return None
    return float(values[0][0])


def _density(resource):
    return next((float(c["Value"]) for c in resource.get("Conversions") or ()
                 if c["Field"] == "Volume" and c["Unit"] == "kg/m³"), None)


def _entry(identifier, resource):
    names = resource.get("Names") or {}
    return BoverketEntry(
        identifier, resource["Name"].strip(), (names.get("SV") or "").strip(),
        _conductivity(resource), _density(resource),
        boverket_carbon_modules(resource).get("A1-A3 Conservative"))


def search_materials(text=""):
    """Entries whose name, group or description of use holds every word of ``text``."""
    words = text.casefold().split()
    found = []
    for identifier, resource in _resources().items():
        entry = _entry(identifier, resource)
        groups = " ".join(c["Text"] for c in resource.get("Categories") or ())
        searched = f"{entry.name} {entry.swedish_name} {groups}".casefold()
        if all(word in searched for word in words):
            found.append(entry)
    return BoverketEntries(found)


def material_from_boverket(boverket_id, *, conductivity=None, density=None,
                           specific_heat=None, name=None):
    identifier = str(boverket_id)
    resource = _resources().get(identifier)
    if resource is None:
        raise ValueError(f"Boverket has no material {identifier!r}; "
                         "find one with Material.search_boverket('hemp')")
    entry = _entry(identifier, resource)
    conductivity = entry.conductivity if conductivity is None else conductivity
    density = entry.density if density is None else density
    missing = [f"{label}=..." for label, value in
               (("conductivity", conductivity), ("density", density)) if value is None]
    if missing:
        stated = " ".join((resource.get("ComparativeProperty") or "").split())
        raise ValueError(
            f"Boverket gives no single value for {entry.name}. Add {' and '.join(missing)}"
            " (W/(m K), kg/m3) from the product's data sheet."
            + (f" Boverket's text: {stated}" if stated else ""))
    if specific_heat is None:
        if density > _DENSEST_ASSUMED:
            raise ValueError(f"Add specific_heat=... (J/(kg K)) for {entry.name}")
        plant = (resource.get("CalculatedBiogenicCarbon") or 0) > 0
        specific_heat = HEAT_CAPACITY["plant-based" if plant else "mineral"]
    label = name or entry.name
    code = f"boverket:{identifier}"
    return OpaqueMaterial(
        name=label, json_id=code, boverket_id=identifier, material_type="boverket",
        roughness="MediumRough", density=density, specific_heat=specific_heat,
        thermal_absorptance=0.9, solar_absorptance=0.7, visible_absorptance=0.7,
        conductivity=conductivity, embodied_carbon=carbon_record(resource, label),
        uuid=uuid5(NAMESPACE_URL,
                   f"epsm:{code}:{label}:{conductivity}:{density}:{specific_heat}"))
