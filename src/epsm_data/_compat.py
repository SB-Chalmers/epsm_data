"""Module paths from before the 0.7.0 package layout, kept importable until 0.10.0.

Each old path resolves to the module that replaced it and emits a ``DeprecationWarning``
that names the new import. The old paths are removed in epsm_data 0.10.0.
"""

import importlib.abc
import importlib.machinery
import sys
import warnings
from types import ModuleType

from .catalogue import catalogue, handover, keys, serialization
from .domain.element import surface_resistances
from .renovation import operations

REMOVED_IN = "0.10.0"

# old name -> (replacement module, the import to use instead)
_MOVED = {
    "classification": (keys, "epsm_data.catalogue.keys"),
    "library": (catalogue, "epsm_data.catalogue.catalogue"),
    "nominal": (handover, "epsm_data.catalogue.handover (or the epsm_data package root)"),
    "operations": (operations, "epsm_data.renovation.operations"),
    "serialization": (serialization, "epsm_data.catalogue.serialization (or the package root)"),
}
_THERMAL_REPLACEMENT = "epsm_data.domain.element.surface_resistances"


def _warn(old, new):
    warnings.warn(
        f"{old} is deprecated and will be removed in epsm_data {REMOVED_IN}; "
        f"import from {new} instead.",
        DeprecationWarning,
        stacklevel=3,
    )


def _thermal_modules(package_name):
    """``epsm_data.thermal.boundary_conditions``, as older epsm_core imported it."""
    boundary = ModuleType(f"{package_name}.thermal.boundary_conditions")
    boundary.get_boundary_resistances = surface_resistances
    boundary.get_rsi = lambda application: surface_resistances(application)[0]
    boundary.get_rse = lambda application: surface_resistances(application)[1]
    thermal = ModuleType(f"{package_name}.thermal")
    thermal.__path__ = []
    thermal.boundary_conditions = boundary
    return thermal, boundary


class _AliasLoader(importlib.abc.Loader):
    def __init__(self, module, old, new):
        self._module, self._old, self._new = module, old, new

    def create_module(self, spec):
        _warn(self._old, self._new)
        self._original = {key: getattr(self._module, key, None)
                          for key in ("__spec__", "__loader__")}
        return self._module

    def exec_module(self, module):
        # The import system stamps the alias spec on the module; keep the real one.
        for key, value in self._original.items():
            if value is not None:
                setattr(module, key, value)


class _OldPathFinder(importlib.abc.MetaPathFinder):
    """Resolve the old module paths to their replacements, with a warning."""

    def __init__(self, package_name):
        self._prefix = f"{package_name}."
        thermal, boundary = _thermal_modules(package_name)
        self._targets = {
            f"{package_name}.{name}": (module, f"{package_name}.{name}", new)
            for name, (module, new) in _MOVED.items()
        }
        self._targets[f"{package_name}.thermal"] = (thermal, f"{package_name}.thermal",
                                                    _THERMAL_REPLACEMENT)
        self._targets[f"{package_name}.thermal.boundary_conditions"] = (
            boundary, f"{package_name}.thermal.boundary_conditions", _THERMAL_REPLACEMENT)

    def find_spec(self, fullname, path=None, target=None):
        if fullname not in self._targets:
            return None
        module, old, new = self._targets[fullname]
        return importlib.machinery.ModuleSpec(fullname, _AliasLoader(module, old, new))


def register(package):
    """Let the old paths resolve to their replacements, each with a DeprecationWarning."""
    if not any(isinstance(finder, _OldPathFinder) for finder in sys.meta_path):
        sys.meta_path.insert(0, _OldPathFinder(package.__name__))
