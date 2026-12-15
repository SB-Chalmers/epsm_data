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
            if key not in {"resolve", "read", "per_declared_unit", "parts", "fallback"}}


def _resolve_parts(record, folder):
    """Combine part EPDs (kg CO2e per kg each) into one A1A3 factor, or ``None``."""
    total = 0.0
    for part in record["parts"]:
        found = load_resolved(part["identifier"], folder)
        if found is None or found[0].get("A1A3") is None:
            return None
        total += part["kg_per_unit"] * found[0]["A1A3"]
    return {"A1A3": total}


def _with_fallback(record):
    """An unresolved record with its public fallback values in place, if it has any."""
    fallback = record.get("fallback")
    if not fallback:
        return record
    filled = {key: value for key, value in record.items() if key != "fallback"}
    filled["modules"] = {**record["modules"],
                         **_check_modules(fallback["modules"], "fallback")}
    for key in ("name", "method", "url"):
        if key in fallback:
            filled[key] = fallback[key]
    filled["notes"] = [fallback["note"], *record.get("notes", ())]
    return filled


def resolve_reference(record, folder=None):
    """Return a copy of a carbon-reference record with locally resolved modules filled.

    Records not marked ``"resolve": "on_use"``, and on-use records not yet resolved on
    this machine, are returned unchanged with no digest. A resolved record loses its
    ``resolve``, ``read`` and ``per_declared_unit`` keys. The second value is the
    SHA-256 of the resolved file, or ``None``.

    An unresolved record may carry a public ``fallback``: its ``modules`` fill the
    unknown ones, and its ``name``, ``method``, ``url`` and ``note`` say where the
    value comes from, so a result never presents the fallback as the EPD.
    """
    if not is_on_use(record):
        return record, None
    if "parts" in record:
        modules = _resolve_parts(record, folder)
        if modules is None:
            return _with_fallback(record), None
        resolved = strip_on_use(record)
        resolved["modules"] = {**record["modules"], **modules}
        return resolved, sha256(json.dumps(modules, sort_keys=True).encode()).hexdigest()
    found = load_resolved(record["identifier"], folder)
    if found is None:
        return _with_fallback(record), None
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


# Public EPD data: EPD International publishes each EPD as an ILCD+EPD dataset on its
# soda4LCA node, which is also indexed by the ECO Platform portal. The node serves
# datasets as JSON; only the values the catalogue needs are kept, on this machine.
EPD_NODE = "https://data.environdec.com"
_ILCD_MODULE = re.compile(r"^(A1-A3|A1A3|A[1-5]|B[1-7]|C[1-4]|D)$")


def registration_number(identifier):
    """The EPD registration number of a catalogue identifier, e.g. ``EPD-IES-0013025:003``."""
    return identifier.split(":", 1)[0]


def _get_json(url, timeout):
    from urllib.request import Request, urlopen

    request = Request(url, headers={"Accept": "application/json", "User-Agent": "epsm_data"})
    with urlopen(request, timeout=timeout) as response:  # noqa: S310 - fixed https host
        return json.loads(response.read().decode("utf-8"))


def _text(value):
    """First text of an ILCD multilingual field (a list of ``{"lang", "value"}``) or a string."""
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        english = [item for item in value if isinstance(item, dict) and item.get("lang") == "en"]
        for item in english or value:
            if isinstance(item, dict) and item.get("value"):
                return item["value"]
    if isinstance(value, dict):
        return value.get("value", "")
    return ""


def find_datasets(identifier, *, node=EPD_NODE, timeout=30):
    """List the public datasets of an EPD on the node, as ``{"uuid", "version", "name"}``."""
    from urllib.parse import urlencode

    query = urlencode({"search": "true", "format": "JSON",
                       "registrationNumber": registration_number(identifier)})
    payload = _get_json(f"{node}/resource/processes?{query}", timeout)
    rows = payload.get("data", payload.get("processes", [])) if isinstance(payload, dict) else payload
    return [{"uuid": row.get("uuid"), "version": row.get("version"), "name": _text(row.get("name"))}
            for row in rows if isinstance(row, dict) and row.get("uuid")]


def parse_ilcd_epd(dataset, indicator="GWP-GHG"):
    """Read per-module values of one impact indicator from an ILCD+EPD dataset (JSON).

    Parameters
    ----------
    dataset : dict
        The node's ``format=JSON&view=extended`` answer for one process dataset.
    indicator : str
        Text that names the indicator in the dataset's LCIA method reference, for
        example ``"GWP-GHG"`` or ``"GWP-total"``. Matching ignores case.

    Returns
    -------
    dict
        Module values per declared unit, such as ``{"A1A3": 1.2, "A4": 0.05}``.

    Raises
    ------
    ValueError
        No result, or more than one, names the indicator, or it has no module values.
    """
    results = (dataset.get("LCIAResults") or {}).get("LCIAResult") or []
    wanted = indicator.casefold()
    matches = [result for result in results
               if wanted in _text((result.get("referenceToLCIAMethodDataSet") or {})
                                  .get("shortDescription")).casefold()]
    if len(matches) != 1:
        names = sorted(_text((r.get("referenceToLCIAMethodDataSet") or {}).get("shortDescription"))
                       for r in results)
        raise ValueError(f"{len(matches)} results name {indicator!r}; the dataset has: {names}")
    modules = {}
    for entry in (matches[0].get("other") or {}).get("anies") or []:
        module, value = entry.get("module"), entry.get("value")
        if not module or value in (None, "") or entry.get("scenario"):
            continue
        if not _ILCD_MODULE.match(module):
            continue
        key = "A1A3" if module in {"A1-A3", "A1A3"} else module
        try:
            number = float(value)
        except (TypeError, ValueError):
            continue
        if math.isfinite(number):
            modules.setdefault(key, number)
    if not modules:
        raise ValueError(f"The {indicator!r} result has no module values")
    return modules


def fetch_resolved(record, *, dataset=None, node=EPD_NODE, timeout=30, folder=None):
    """Fetch an EPD's values from the public EPD data and save them on this machine.

    Parameters
    ----------
    record : dict
        An on-use carbon-reference record (see :func:`pending`), with its
        ``identifier``, ``modules``, ``per_declared_unit`` and optional
        ``indicator`` (``"GWP-GHG"`` by default).
    dataset : str, optional
        The dataset UUID when the EPD has more than one public dataset.

    Returns
    -------
    pathlib.Path
        The file written.

    Raises
    ------
    ValueError
        The EPD has no public dataset, or several and ``dataset`` is not given.
    """
    identifier = record["identifier"]
    if dataset is None:
        found = find_datasets(identifier, node=node, timeout=timeout)
        if len(found) != 1:
            listed = "; ".join(f"{row['uuid']} ({row['name']})" for row in found) or "none"
            raise ValueError(f"{identifier} has {len(found)} public datasets: {listed}. "
                             "Pass the one that matches with --dataset UUID.")
        dataset = found[0]["uuid"]
    url = f"{node}/resource/processes/{dataset}?format=JSON&view=extended"
    values = parse_ilcd_epd(_get_json(url, timeout), record.get("indicator", "GWP-GHG"))
    wanted = {key: values.get(key) for key in record.get("modules", {"A1A3": None})}
    if all(value is None for value in wanted.values()):
        raise ValueError(f"{identifier}: the dataset has none of {sorted(wanted)}")
    path = save_resolved(identifier, wanted, per_declared_unit=record.get("per_declared_unit", 1),
                         folder=folder)
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["fetched_from"] = url
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path
