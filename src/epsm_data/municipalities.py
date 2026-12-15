"""Find the Swedish municipality (kommun) that contains a point.

The lookup is offline and has no GIS dependencies: it projects WGS84 longitude
and latitude to SWEREF 99 TM (EPSG:3006) with Lantmäteriet's Gauss–Krüger
formulas and tests the point against bundled municipality polygons. The polygons
come from SCB's Digitala gränser (CC0), the same archive as the climate-zone
county layer. SCB describes these as simple boundaries for thematic statistics,
so a point near a boundary is flagged rather than trusted.

``build_municipality_boundaries`` refreshes the bundled file from the SCB
archive and needs ``epsm_data[geography]``.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import math
import numbers
import tempfile
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

from .climate_zones import (
    SCB_METADATA_URL,
    SCB_SOURCE_URL,
    _distance_segment,
    _extract_county_archive,
    _normalise,
    _polygon_relation,
    _polygons,
)
from .io import dataset_file, read_bytes, write_bytes

__all__ = [
    "Municipality",
    "build_municipality_boundaries",
    "municipality_for_point",
    "wgs84_to_sweref99tm",
]

DEFAULT_BOUNDARY_TOLERANCE_M = 100.0
COAST_SNAP_M = 1000.0
"""A point outside every polygon but this close to one is given that municipality.

SCB's generalised coastline can leave waterfront buildings just outside land.
"""

# GRS 80 and the SWEREF 99 TM projection parameters (Lantmäteriet).
_A = 6378137.0
_F = 1 / 298.257222101
_LON0 = math.radians(15.0)
_K0 = 0.9996
_FALSE_EASTING = 500000.0


@dataclass(frozen=True)
class Municipality:
    """A municipality found for a point.

    ``code`` is the four-digit kommunkod (as in the Fgeo table), ``name`` the
    municipality's name. ``near_boundary`` is true when the point lies within the
    dataset's boundary guard of another municipality, or was snapped from just
    outside the coastline: show the result as a suggestion the user can change.
    """

    code: str
    name: str
    near_boundary: bool = False


def _real(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        raise ValueError(f"{label} must be a finite number in degrees.")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{label} must be a finite number in degrees.")
    return value


def wgs84_to_sweref99tm(lon: float, lat: float) -> tuple[float, float]:
    """Project WGS84 (or SWEREF 99 geographic) degrees to SWEREF 99 TM metres.

    Returns ``(easting, northing)``. Uses Lantmäteriet's Gauss–Krüger series,
    which agree with PROJ to well under a millimetre across Sweden.
    """
    lon, lat = _real(lon, "Longitude"), _real(lat, "Latitude")
    if not (-180 <= lon <= 180 and -90 < lat < 90):
        raise ValueError("Expected longitude and latitude in degrees, in that order.")
    e2 = _F * (2 - _F)
    n = _F / (2 - _F)
    a_hat = _A / (1 + n) * (1 + n**2 / 4 + n**4 / 64)
    a_ = e2
    b_ = (5 * e2**2 - e2**3) / 6
    c_ = (104 * e2**3 - 45 * e2**4) / 120
    d_ = 1237 * e2**4 / 1260
    phi = math.radians(lat)
    s = math.sin(phi)
    phi_star = phi - s * math.cos(phi) * (a_ + b_ * s**2 + c_ * s**4 + d_ * s**6)
    d_lon = math.radians(lon) - _LON0
    xi = math.atan2(math.tan(phi_star), math.cos(d_lon))
    eta = math.atanh(math.cos(phi_star) * math.sin(d_lon))
    betas = (
        n / 2 - 2 * n**2 / 3 + 5 * n**3 / 16 + 41 * n**4 / 180,
        13 * n**2 / 48 - 3 * n**3 / 5 + 557 * n**4 / 1440,
        61 * n**3 / 240 - 103 * n**4 / 140,
        49561 * n**4 / 161280,
    )
    northing = xi + sum(
        b * math.sin(2 * i * xi) * math.cosh(2 * i * eta) for i, b in enumerate(betas, 1)
    )
    easting = eta + sum(
        b * math.cos(2 * i * xi) * math.sinh(2 * i * eta) for i, b in enumerate(betas, 1)
    )
    return _K0 * a_hat * easting + _FALSE_EASTING, _K0 * a_hat * northing


def _ring_distance(point: Any, ring: Any) -> float:
    return min(_distance_segment(point, a, b) for a, b in zip(ring, ring[1:]))


@lru_cache(maxsize=8)
def _load(path: str | None) -> tuple[Any, float]:
    try:
        raw = read_bytes(path or dataset_file("municipalities", "boundaries.json.gz"))
    except FileNotFoundError as exc:
        raise FileNotFoundError(
            "Municipality boundary data is unavailable. Build it with "
            "build_municipality_boundaries(source_path=<SCB Digitala gränser ZIP>) "
            "and pass boundaries_path."
        ) from exc
    document = json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)
    if document.get("schema_version") != 1 or document.get("crs") != "EPSG:3006":
        raise ValueError("Municipality boundaries must use schema_version 1 and EPSG:3006.")
    municipalities = []
    for feature in document["municipalities"]:
        code = str(feature["code"])
        if len(code) != 4 or not code.isdigit():
            raise ValueError(f"Unrecognised municipality code {code!r} in boundary data.")
        polygons = _polygons(feature["geometry"])
        for polygon in polygons:
            for ring in polygon:
                if len(ring) < 4 or ring[0] != ring[-1]:
                    raise ValueError("Boundary polygon rings must have four points and be closed.")
        boxes = [
            (
                min(p[0] for p in polygon[0]),
                min(p[1] for p in polygon[0]),
                max(p[0] for p in polygon[0]),
                max(p[1] for p in polygon[0]),
            )
            for polygon in polygons
        ]
        municipalities.append((code, str(feature["name"]), polygons, boxes))
    tolerance = float(document.get("boundary_tolerance_m", DEFAULT_BOUNDARY_TOLERANCE_M))
    if not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError("Boundary tolerance must be finite and non-negative.")
    return tuple(municipalities), tolerance


def _near(point: Any, box: Any, padding: float) -> bool:
    return (
        box[0] - padding <= point[0] <= box[2] + padding
        and box[1] - padding <= point[1] <= box[3] + padding
    )


def municipality_for_point(
    lon: float, lat: float, *, boundaries_path: str | Path | None = None
) -> Municipality | None:
    """Return the municipality containing a WGS84 point, or None outside Sweden.

    Uses point-in-polygon on the bundled SCB boundaries, never centroids. A point
    within the boundary guard of a neighbour, or up to ``COAST_SNAP_M`` outside
    the generalised coastline, still gets the best match with
    ``near_boundary=True``. Treat every result as a default the user can change.
    """
    point = wgs84_to_sweref99tm(lon, lat)
    municipalities, tolerance = _load(
        str(Path(boundaries_path).resolve()) if boundaries_path else None
    )
    inside, nearby = [], []
    reach = max(tolerance, COAST_SNAP_M)
    for code, name, polygons, boxes in municipalities:
        best = math.inf
        for polygon, box in zip(polygons, boxes):
            if not _near(point, box, reach):
                continue
            if _polygon_relation(point, polygon, 0.001) >= 1:
                best = -1
                break
            best = min(best, min(_ring_distance(point, ring) for ring in polygon))
        if best < 0:
            inside.append((code, name))
        elif best <= reach:
            nearby.append((best, code, name))
    nearby.sort()
    if inside:
        code, name = inside[0]
        neighbour = len(inside) > 1 or any(distance <= tolerance for distance, *_ in nearby)
        return Municipality(code, name, near_boundary=neighbour)
    if nearby:
        _, code, name = nearby[0]
        return Municipality(code, name, near_boundary=True)
    return None


def _field(row: Any, columns: Any, keys: tuple[str, ...], label: str) -> str:
    normalized = {_normalise(column): column for column in columns}
    for key in keys:
        if key in normalized:
            raw = str(row[normalized[key]]).strip()
            return raw[:-2] if raw.endswith(".0") else raw
    raise ValueError(f"Municipality layer needs a recognised {label} field.")


def build_municipality_boundaries(
    output_path: str | Path,
    *,
    source_path: str | Path,
    url: str = SCB_SOURCE_URL,
    simplify_tolerance_m: float = 0.0,
    boundary_tolerance_m: float = DEFAULT_BOUNDARY_TOLERANCE_M,
) -> Path:
    """Prepare offline municipality boundaries from SCB's Digitala gränser ZIP.

    ``source_path`` is the downloaded archive (or a municipality GeoPackage or
    Shapefile); ``url`` records where it came from. All 290 municipalities must
    be present. Coordinates are rounded to whole metres; output is gzip JSON when
    the file name ends in .gz.
    """
    tolerance = float(simplify_tolerance_m)
    guard = float(boundary_tolerance_m)
    if tolerance < 0 or guard < 0:
        raise ValueError("Simplification and boundary tolerances cannot be negative.")
    try:
        import geopandas as gpd
    except ImportError as exc:
        raise ImportError(
            "Install epsm_data[geography] for boundary refresh; lookup needs no GIS packages."
        ) from exc
    source = Path(source_path)
    source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    with tempfile.TemporaryDirectory(prefix="epsm-municipalities-") as folder:
        archive_member = None
        if zipfile.is_zipfile(source):
            data_file, archive_member = _extract_county_archive(
                source, Path(folder), layer="kommun", name="municipalities"
            )
        elif source.suffix.lower() in {".gpkg", ".shp"}:
            data_file = source
        else:
            raise ValueError("source_path must be a municipality GeoPackage, Shapefile or ZIP.")
        layer = Path(archive_member or data_file.name).stem
        frame = gpd.read_file(data_file)
    if frame.crs is None:
        raise ValueError("Municipality source is missing its coordinate reference system.")
    source_crs = str(frame.crs)
    frame = frame.to_crs(epsg=3006)
    columns = list(frame.columns)
    frame["_code"] = [
        _field(row, columns, ("knkod", "kommunkod", "kommunkd", "kod"), "code").zfill(4)
        for _, row in frame.iterrows()
    ]
    frame["_name"] = [
        _field(row, columns, ("knnamn", "kommunnamn", "kommun", "namn"), "name")
        for _, row in frame.iterrows()
    ]
    if frame["_code"].nunique() != 290:
        raise ValueError(
            f"Municipality source must contain all 290 municipalities, found {frame['_code'].nunique()}."
        )
    if frame.geometry.isna().any() or frame.geometry.is_empty.any():
        raise ValueError("Municipality source contains missing or empty geometry.")
    frame = frame.dissolve(by="_code", aggfunc="first")
    if tolerance:
        frame.geometry = frame.geometry.simplify(tolerance, preserve_topology=True)

    def rounded(geometry: Any) -> dict[str, Any]:
        def ring(coords: Any) -> list[list[int]]:
            points: list[list[int]] = []
            for x, y, *_ in coords:
                p = [round(x), round(y)]
                if not points or points[-1] != p:
                    points.append(p)
            if points[0] != points[-1]:
                points.append(points[0])
            return points

        shape = geometry.__geo_interface__
        polygons = [shape["coordinates"]] if shape["type"] == "Polygon" else shape["coordinates"]
        out = []
        for polygon in polygons:
            rings = [ring(r) for r in polygon]
            if len(rings[0]) >= 4:
                out.append([r for r in rings if len(r) >= 4])
        return {"type": "MultiPolygon", "coordinates": out}

    document = {
        "schema_version": 1,
        "crs": "EPSG:3006",
        "simplify_tolerance_m": tolerance,
        "boundary_tolerance_m": max(tolerance, guard),
        "purpose": "Default a project's municipality from its location; users confirm or change it",
        "source": {
            "url": url,
            "sha256": source_hash,
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "layer": layer,
            "archive_member": archive_member,
            "source_crs": source_crs,
            "provider": "Statistics Sweden (SCB)",
            "description": "Digitala gränser, municipality Shapefile",
            "metadata_url": SCB_METADATA_URL,
            "license": "CC0",
            "generalised": True,
            "accuracy_note": "SCB generalises these boundaries for thematic statistics. "
            "Points within the boundary guard of a neighbour, or snapped from outside the "
            "coastline, are flagged near_boundary; treat every result as a default to confirm.",
        },
        "municipalities": [
            {"code": code, "name": row["_name"], "geometry": rounded(row.geometry)}
            for code, row in frame.sort_index().iterrows()
        ],
    }
    raw = json.dumps(document, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
    output = write_bytes(output_path, raw)
    _load.cache_clear()
    return output
