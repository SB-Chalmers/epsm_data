"""Carbon factors from EPDs, resolved on the user's machine instead of shipped.

EPD International's terms do not allow EPD data to be redistributed, so the package
ships only each EPD's identifier, link and the place in the EPD to read. The values
are entered once by the user, from the EPD itself, and saved in a local folder:

- ``$EPSM_DATA_EPD_DIR`` if set, otherwise
- ``~/.cache/epsm_data/epd`` (``%LOCALAPPDATA%\\epsm_data\\epd`` on Windows).

Each resolved EPD is one JSON file named after its identifier. Loading a source cache
or a renovation catalogue fills the factors from these files; without them the factors
stay unknown (``None``).
"""

import json
import math
import os
import re
import sys
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

_MODULE = re.compile(r"(?:A1A3|A[1-5]|B[1-7]|C[1-4]|D)(?:\.[1-9]\d*)?")
ENV_VAR = "EPSM_DATA_EPD_DIR"


def epd_dir():
    """The folder that holds resolved EPD values on this machine."""
    configured = os.environ.get(ENV_VAR)
    if configured:
        return Path(configured).expanduser()
    if sys.platform == "win32" and os.environ.get("LOCALAPPDATA"):
        return Path(os.environ["LOCALAPPDATA"]) / "epsm_data" / "epd"
    base = os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(base) / "epsm_data" / "epd"


def _file_for(identifier, folder=None):
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", identifier)
    return Path(folder or epd_dir()) / f"{safe}.json"


def _check_modules(modules, label):
    if not isinstance(modules, dict) or not modules:
        raise ValueError(f"{label}: modules must be a non-empty mapping")
    for module, value in modules.items():
        if not isinstance(module, str) or not _MODULE.fullmatch(module):
            raise ValueError(f"{label}: invalid lifecycle module {module!r}")
        if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float))
                                  or not math.isfinite(value)):
            raise ValueError(f"{label}: {module} must be a finite number or null")
    return dict(modules)


def load_resolved(identifier, folder=None):
    """Return ``(modules, file_bytes)`` saved for an EPD, or ``None`` when not resolved.

    Module values are kg CO2e per the reference's material unit.
    """
    path = _file_for(identifier, folder)
    if not path.is_file():
        return None
    raw = path.read_bytes()
    try:
        payload = json.loads(raw)
    except ValueError as exc:
        raise ValueError(f"Resolved EPD file is not valid JSON: {path}") from exc
    if not isinstance(payload, dict) or payload.get("identifier") != identifier:
        raise ValueError(f"Resolved EPD file does not match {identifier}: {path}")
    return _check_modules(payload.get("modules"), str(path)), raw


def save_resolved(identifier, modules, *, per_declared_unit=1, folder=None):
    """Save values read from an EPD, converted to the reference's material unit.

    ``modules`` holds values as printed in the EPD, in kg CO2e per declared unit.
    ``per_declared_unit`` is how many material units the declared unit holds (1000 for
    a declared unit of 1000 kg and a reference per kg). Returns the file written.
    """
    if isinstance(per_declared_unit, bool) or not isinstance(per_declared_unit, (int, float)) \
            or not math.isfinite(per_declared_unit) or per_declared_unit <= 0:
        raise ValueError("per_declared_unit must be a positive number")
    entered = _check_modules(modules, identifier)
    converted = {key: None if value is None else value / per_declared_unit
                 for key, value in entered.items()}
    path = _file_for(identifier, folder)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "identifier": identifier,
        "modules": converted,
        "entered": {"modules": entered, "per_declared_unit": per_declared_unit},
        "saved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path


def is_on_use(record):
    """True for a carbon-reference record whose values are resolved on the user's machine."""
    return isinstance(record, dict) and record.get("resolve") == "on_use"


def strip_on_use(record):
    """Return a copy of a record without the keys that only describe how to resolve it."""
    return {key: value for key, value in record.items()
            if key not in {"resolve", "read", "per_declared_unit", "parts"}}


def _resolve_parts(record, folder):
    """Combine part EPDs (kg CO2e per kg each) into one A1A3 factor, or ``None``."""
    total = 0.0
    for part in record["parts"]:
        found = load_resolved(part["identifier"], folder)
        if found is None or found[0].get("A1A3") is None:
            return None
        total += part["kg_per_unit"] * found[0]["A1A3"]
    return {"A1A3": total}


def resolve_reference(record, folder=None):
    """Return a copy of a carbon-reference record with locally resolved modules filled.

    Records not marked ``"resolve": "on_use"``, and on-use records not yet resolved on
    this machine, are returned unchanged with no digest. A resolved record loses its
    ``resolve``, ``read`` and ``per_declared_unit`` keys. The second value is the
    SHA-256 of the resolved file, or ``None``.
    """
    if not is_on_use(record):
        return record, None
    if "parts" in record:
        modules = _resolve_parts(record, folder)
        if modules is None:
            return record, None
        resolved = strip_on_use(record)
        resolved["modules"] = {**record["modules"], **modules}
        return resolved, sha256(json.dumps(modules, sort_keys=True).encode()).hexdigest()
    found = load_resolved(record["identifier"], folder)
    if found is None:
        return record, None
    resolved = strip_on_use(record)
    modules, raw = found
    resolved["modules"] = {**record["modules"], **modules}
    return resolved, sha256(raw).hexdigest()


def pending(records, folder=None):
    """List the on-use EPD records with where to read them and whether they are resolved."""
    rows, seen = [], set()
    flat = []
    for record in records:
        if not is_on_use(record):
            continue
        if "parts" in record:
            # A combined reference is resolved through the EPDs it is made of.
            flat.extend({**part, "modules": {"A1A3": None}} for part in record["parts"])
        else:
            flat.append(record)
    for record in flat:
        if record["identifier"] in seen:
            continue
        seen.add(record["identifier"])
        rows.append({
            "identifier": record["identifier"],
            "name": record.get("name"),
            "url": record.get("url"),
            "read": record.get("read"),
            "declared_unit": record.get("declared_unit"),
            "per_declared_unit": record.get("per_declared_unit", 1),
            "modules": sorted(record.get("modules", {})),
            "resolved": load_resolved(record["identifier"], folder) is not None,
            "file": str(_file_for(record["identifier"], folder)),
        })
    return rows
