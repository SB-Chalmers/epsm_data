"""Inspect LoD2 completeness, check the catalogue against its sanity fixture, or
enter EPD values on this machine (``--epd``)."""

import argparse
import json
from importlib.resources import files
from pathlib import Path

from .catalogue.catalogue import Catalogue, _object
from .sanity.catalogue import check_catalogue
from .sources.epd import epd_dir, pending, save_resolved


def _on_use_records():
    """Packaged carbon references whose EPD values are resolved on this machine."""
    sources = files("epsm_data.datasets.sources")
    manifest = json.loads(sources.joinpath("manifest.json").read_text(encoding="utf-8"))
    records = []
    for source in manifest["sources"].values():
        if source["kind"] == "carbon_reference":
            payload = json.loads(sources.joinpath(source["records_path"]).read_text(encoding="utf-8"))
            records.extend(payload.values())
    renovation = files("epsm_data.datasets.renovation").joinpath("catalogue.json")
    for candidate in json.loads(renovation.read_text(encoding="utf-8"))["candidates"]:
        records.extend(product["carbon_reference"] for product in candidate.get("products", ())
                       if product.get("carbon_reference"))
    return records


def _module_values(items, parser):
    values = {}
    for item in items:
        module, _, number = item.partition("=")
        try:
            values[module] = None if number.lower() in {"", "null", "none"} else float(number)
        except ValueError:
            parser.error(f"--epd-set values look like A1A3=12.3, not {item!r}")
    if not values:
        parser.error("--epd-set needs at least one MODULE=VALUE, such as A1A3=12.3")
    return values


def _epd(args, parser):
    rows = pending(_on_use_records())
    if not args.epd_set:
        return {"folder": str(epd_dir()), "epds": rows}
    identifier, *items = args.epd_set
    row = next((row for row in rows if row["identifier"] == identifier), None)
    if row is None:
        parser.error(f"Unknown EPD {identifier!r}; run `epsm-catalogue --epd` to list them")
    per = args.per_declared_unit if args.per_declared_unit is not None else row["per_declared_unit"]
    path = save_resolved(identifier, _module_values(items, parser), per_declared_unit=per)
    return {"saved": str(path), "identifier": identifier, "per_declared_unit": per}


def main(argv=None):
    """Run the ``epsm-catalogue`` command; returns the process exit code."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--path", help="Explicit catalogue JSON file or directory")
    parser.add_argument("--source-cache", help="Explicit source-cache manifest file or directory")
    parser.add_argument("--check-sources", action="store_true", help="Verify the pinned local source cache")
    parser.add_argument("--online", action="store_true", help="Also check upstream releases; requires --check-sources")
    parser.add_argument("--timeout", type=float, default=3, help="Per-source network timeout in seconds")
    parser.add_argument("--sanity", action="store_true", help="Report forward sanity checks against the maintained fixture")
    parser.add_argument("--fixture", help="Explicit sanity fixture directory; requires --sanity")
    parser.add_argument("--check", action="store_true", help="Exit nonzero for errors or missing required values; review findings remain visible")
    parser.add_argument("--epd", action="store_true",
                        help="List the EPDs whose values you enter yourself, with links and where to read them")
    parser.add_argument("--epd-set", nargs="+", metavar=("ID", "MODULE=VALUE"),
                        help="Save values read from an EPD, as printed per declared unit, e.g. "
                             "--epd-set EPD-IES-0005222:003 A1A3=12.3")
    parser.add_argument("--per-declared-unit", type=float,
                        help="Material units in the EPD's declared unit; defaults to the listed value")
    args = parser.parse_args(argv)
    if args.epd_set or args.per_declared_unit is not None:
        args.epd = True
    if args.epd and (args.check_sources or args.sanity):
        parser.error("--epd cannot be combined with --check-sources or --sanity")
    if args.epd:
        try:
            report = _epd(args, parser)
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
        print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
        return 0
    if args.fixture and not args.sanity:
        parser.error("--fixture requires --sanity")
    if args.online and not args.check_sources:
        parser.error("--online requires --check-sources")
    if args.check_sources and args.sanity:
        parser.error("Choose --check-sources or --sanity")
    try:
        if args.check_sources:
            report = Catalogue.load(args.path, source_cache=args.source_cache).check_sources(
                online=args.online, timeout=args.timeout)
            failed = report["status"] not in {"local_verified", "same", "verified"}
        elif args.sanity:
            target = Path(args.path) if args.path else files("epsm_data.datasets.lod2").joinpath("catalogue.json")
            if args.path and target.is_dir():
                target = target / "catalogue.json"
            payload = json.loads(target.read_text(encoding="utf-8"), object_pairs_hook=_object)
            if payload.get("schema_version") == 2:
                payload = Catalogue(payload, source_cache=args.source_cache)
            report = check_catalogue(payload, fixture=args.fixture)
            failed = report["summary"]["blocking_count"] > 0
        else:
            report = Catalogue.load(args.path, source_cache=args.source_cache).summary()
            failed = report["incomplete_slots"] or report.get("missing_families")
    except (OSError, TypeError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
    return int(bool(args.check and failed))


if __name__ == "__main__":
    raise SystemExit(main())
