"""Swedish LoD2 building archetypes and the construction, operation and source data behind them.

First steps::

    from epsm_data import Catalogue, RenovationCatalogue

    catalogue = Catalogue.load()
    archetype = catalogue.for_year("multi_family", 1970, state="existing")
    archetype.envelope_u_values["EXT_WALL"]          # W/(m² K)

    renovations = RenovationCatalogue.load(catalogue)
    renovations.packages                             # the ready-made packages
    renovations.package("envelope")                  # what one of them installs

Printing a catalogue names the next step. Most researchers reach these through
``epsm``, which applies an archetype to a building and a package to a portfolio. The
catalogue guide is at https://github.com/SB-Chalmers/epsm_data/blob/main/docs/catalogue.md.

Subpackages, by job:

- ``domain``: the shared construction classes (materials to archetypes) that Core builds on;
- ``catalogue``: the archetype catalogue, authoring, exchange and Core handover;
- ``profiles`` and ``templates``: operating profiles; ventilation and facade templates;
- ``renovation``: the renovation catalogue, executable measures and the changes they make;
- ``contract``: names shared with Core and LCA (quantity drivers, carriers, end uses);
- ``sanity``: read-only screens of the catalogue;
- ``sources``: pinned material and carbon source records;
- ``climate_zones``, ``carbon`` and ``plotting``: single-purpose modules.

The top level holds the catalogue, the renovation catalogue and the record types most
work touches. Every other name is imported from its subpackage, for example
``from epsm_data.renovation import RenovationCandidate``.

Imports perform no dataset loading, network calls or database operations.
"""

import logging as _stdlib_logging

from ._version import __version__
from .catalogue import Catalogue
from .domain import (
    Archetype,
    Component,
    ConstructionSet,
    Element,
    EnvironmentalFactor,
    Layer,
    Material,
)
from .profiles import HVACTemplate, OperatingProfile
from .renovation import RenovationCatalogue, RenovationMeasure

__all__ = [
    "Archetype",
    "Catalogue",
    "Component",
    "ConstructionSet",
    "Element",
    "EnvironmentalFactor",
    "HVACTemplate",
    "Layer",
    "Material",
    "OperatingProfile",
    "RenovationCatalogue",
    "RenovationMeasure",
    "__version__",
]

# A library emits no output until its host selects handlers.
_stdlib_logging.getLogger("epsm_data").addHandler(_stdlib_logging.NullHandler())
