"""A versioned, self-describing catalogue file for tools that cannot import Python.

EPSM Studio and other consumers read the catalogue from this file instead of from
the library. The file holds the resolved catalogue (materials, windows, layers,
components, elements, construction sets and archetype configurations, with their
native IDs), the renovation catalogue with its ready-made packages and the reference
datasets (operating profiles, ventilation and heating-delivery templates, the renovation
cost model, cost indices, service lives, end-of-life factors, carrier scenarios and
Boverket's energy-class rules), under a header that states the format version, the EPSM Data version,
the source revision and a content hash. Its schema ships with the package
(``epsm_data/datasets/schemas/catalogue-export-v1.schema.json``).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from .._version import __version__
from ..io import read_dataset_json, write_text_atomic
from .keys import content_hash

FORMAT = "epsm-data-catalogue-export"
FORMAT_VERSION = 1

#: EPD International's general terms do not allow its EPD data to be redistributed.
EPD_WITHHELD = (
    "EPD values are not redistributed: EPD International's general terms do not allow "
    "it. Use the identifier to read the values in the EPD itself."
)

_EPD_INTERNATIONAL = re.compile(r"environdec|EPD-IES-|S-P-\d")

_SECTIONS = ("materials", "layers", "components", "elements", "construction_sets",
             "archetypes", "aliases", "thermal", "boverket", "carbon_references")


def export_schema():
    """Return the JSON Schema of the export format, as a mapping."""
    return read_dataset_json("schemas", "catalogue-export-v1.schema.json")


def _withhold_epd_values(references):
    withheld = {}
    for identifier, record in references.items():
        withheld[identifier] = {
            key: record[key] for key in ("identifier", "name", "declared_unit", "method")
            if key in record
        }
        withheld[identifier]["modules"] = {module: None for module in record.get("modules", {})}
        withheld[identifier]["values_withheld"] = EPD_WITHHELD
    return withheld


def _renovation_section():
    """The bundled renovation catalogue and packages, with EPD-derived values withheld."""
    renovation = read_dataset_json("renovation", "catalogue.json")
    packages = read_dataset_json("renovation", "packages.json")
    for candidate in renovation["candidates"]:
        for product in candidate.get("products", ()):
            reference = product.get("carbon_reference")
            if reference and _EPD_INTERNATIONAL.search(json.dumps(reference)):
                product["carbon_reference"] = {
                    key: reference[key] for key in ("identifier", "name", "method", "unit")
                    if key in reference
                } | {"modules": {m: None for m in reference.get("modules", {})},
                     "values_withheld": EPD_WITHHELD}
    return {
        "dataset_id": renovation.get("dataset_id"),
        "schema_version": renovation.get("schema_version"),
        "measure_types": renovation.get("measure_types", []),
        "quantity_drivers": renovation.get("quantity_drivers", []),
        "candidates": {c["candidate_id"]: c for c in renovation["candidates"]},
        "windows": renovation.get("windows", {}),
        "materials": renovation.get("materials", {}),
        "layers": renovation.get("layers", {}),
        "components": renovation.get("components", {}),
        "packages": {p["package_id"]: p for p in packages["packages"]},
        "packages_basis": packages.get("basis", ""),
    }


#: Reference datasets the export carries, as ``(folder, file)`` under their section.
#: ``renovation/cost_calibration.json`` stays out: its factors are fitted to licensed prices.
REFERENCE_FILES = {
    "profiles": (
        "sveby_residential_v2", "sveby_office_v1", "sveby_school_v1", "sveby_preschool_v1",
        "generic_other",
        "dhw_epc_normal_use_v1", "heating_delivery_v1", "ventilation_templates",
        "facade_assumptions", "measured_use_v1", "school_day_v1",
        "epc_comparison_v1",
        "energy_class_bfs_2026_10", "fgeo_bfs_2026_9",
    ),
    "lifecycle": ("service_lives", "end_of_life", "cost_indices", "carrier_scenarios", "use_stage"),
    "renovation": ("cost_model", "existing_equipment"),
}


def _reference_section():
    """The bundled reference datasets, by folder and file name (without ``.json``)."""
    return {
        folder: {name: read_dataset_json(folder, f"{name}.json") for name in names}
        for folder, names in REFERENCE_FILES.items()
    }


def catalogue_export(catalogue, *, source_revision=None):
    """Return the export of a loaded catalogue as a portable mapping.

    Parameters
    ----------
    catalogue : Catalogue
        The catalogue to export, normally ``Catalogue.load()``.
    source_revision : str, optional
        The git revision the release was built from, for example ``GITHUB_SHA``.

    Returns
    -------
    dict
        ``format``, ``format_version``, ``epsm_data_version``, ``source_revision``,
        ``dataset_id``, ``content_sha256`` (of ``catalogue``), ``counts`` and the
        ``catalogue`` sections and ``renovation`` (the bundled renovation candidates,
        their renovation-only records and the ready-made packages), ``reference`` (the
        bundled profiles, templates, cost model, cost indices, service lives, end-of-life
        factors, carrier scenarios, use-stage values and energy-class rules, as in :data:`REFERENCE_FILES`)
        and ``reference_sha256``. EPD module values are withheld (set to None).
    """
    resolved = catalogue.resolved_dict()
    sections = {name: resolved.get(name, {}) for name in _SECTIONS}
    sections["carbon_references"] = _withhold_epd_values(sections["carbon_references"])
    renovation = _renovation_section()
    reference = _reference_section()
    return {
        "format": FORMAT,
        "format_version": FORMAT_VERSION,
        "epsm_data_version": __version__,
        "source_revision": source_revision,
        "dataset_id": resolved.get("dataset_id"),
        "catalogue_schema_version": resolved.get("schema_version"),
        "content_sha256": content_hash(sections),
        "counts": {name: len(value) for name, value in sections.items()
                   if isinstance(value, dict)},
        "catalogue": sections,
        "renovation": renovation,
        "renovation_sha256": content_hash(renovation),
        "reference": reference,
        "reference_sha256": content_hash(reference),
    }


def write_catalogue_export(path, catalogue, *, source_revision=None, overwrite=False):
    """Write the export to ``path`` as UTF-8 JSON and return the path.

    The file is written to a temporary file in the same directory and then moved into
    place, so a reader never sees a partial file. The parent directory must exist.

    Raises
    ------
    FileExistsError
        If ``path`` exists and ``overwrite`` is False.
    """
    path = Path(path)
    if path.exists() and not overwrite:
        raise FileExistsError(f"{path} exists; pass overwrite=True to replace it")
    text = json.dumps(catalogue_export(catalogue, source_revision=source_revision),
                      ensure_ascii=False, indent=1, sort_keys=True, allow_nan=False) + "\n"
    return write_text_atomic(path, text, overwrite=overwrite)
