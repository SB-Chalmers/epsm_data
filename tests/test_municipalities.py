"""Offline municipality lookup: projection, point-in-polygon and the builder."""

from __future__ import annotations

import gzip
import json

import pytest

import epsm_data.municipalities as municipalities
from epsm_data.municipalities import Municipality, municipality_for_point, wgs84_to_sweref99tm

# Reference values from PROJ (pyproj 3.8, EPSG:4326 -> EPSG:3006).
PROJ_POINTS = [
    ((11.9746, 57.7089), (319758.020, 6400326.036)),  # Göteborg
    ((18.0686, 59.3293), (674571.866, 6580743.008)),  # Stockholm
    ((20.2253, 67.8558), (719583.123, 7536069.970)),  # Kiruna
    ((13.0038, 55.6050), (374243.759, 6163926.553)),  # Malmö
]


@pytest.mark.parametrize("lonlat,expected", PROJ_POINTS)
def test_projection_matches_proj(lonlat, expected):
    easting, northing = wgs84_to_sweref99tm(*lonlat)
    assert easting == pytest.approx(expected[0], abs=0.01)
    assert northing == pytest.approx(expected[1], abs=0.01)


@pytest.mark.parametrize("bad", [(True, 57.0), (float("nan"), 57.0), (12.0, 95.0), ("12", 57.0)])
def test_projection_rejects_bad_degrees(bad):
    with pytest.raises(ValueError):
        wgs84_to_sweref99tm(*bad)


def square(x1, y1, x2, y2):
    return {
        "type": "MultiPolygon",
        "coordinates": [[[[x1, y1], [x2, y1], [x2, y2], [x1, y2], [x1, y1]]]],
    }


@pytest.fixture
def boundaries(tmp_path):
    """Two neighbouring squares around Göteborg; the shared edge is at x = 320 000."""
    document = {
        "schema_version": 1,
        "crs": "EPSG:3006",
        "boundary_tolerance_m": 100.0,
        "municipalities": [
            {
                "code": "1480",
                "name": "Göteborg",
                "geometry": square(300000, 6390000, 320000, 6410000),
            },
            {
                "code": "1481",
                "name": "Mölndal",
                "geometry": square(320000, 6390000, 340000, 6410000),
            },
        ],
    }
    path = tmp_path / "boundaries.json.gz"
    path.write_bytes(gzip.compress(json.dumps(document).encode()))
    yield path
    municipalities._load.cache_clear()


def lonlat(easting, northing):
    pyproj = pytest.importorskip("pyproj")
    transformer = pyproj.Transformer.from_crs(3006, 4326, always_xy=True)
    return transformer.transform(easting, northing)


def test_point_inside_one_municipality(boundaries):
    found = municipality_for_point(*lonlat(310000, 6400000), boundaries_path=boundaries)
    assert found == Municipality("1480", "Göteborg", near_boundary=False)


def test_point_near_a_shared_boundary_is_flagged(boundaries):
    found = municipality_for_point(*lonlat(320050, 6400000), boundaries_path=boundaries)
    assert found == Municipality("1481", "Mölndal", near_boundary=True)


def test_point_just_off_the_coast_snaps_with_a_flag(boundaries):
    found = municipality_for_point(*lonlat(299500, 6400000), boundaries_path=boundaries)
    assert found == Municipality("1480", "Göteborg", near_boundary=True)


def test_point_far_outside_returns_none(boundaries):
    assert municipality_for_point(*lonlat(250000, 6400000), boundaries_path=boundaries) is None


def test_missing_data_names_the_builder(tmp_path):
    with pytest.raises(FileNotFoundError, match="build_municipality_boundaries"):
        municipality_for_point(11.97, 57.71, boundaries_path=tmp_path / "absent.json.gz")


def test_builder_reads_a_municipality_layer(tmp_path):
    gpd = pytest.importorskip("geopandas")
    shapely = pytest.importorskip("shapely.geometry")
    rows = [
        {
            "KnKod": f"{1000 + i}",
            "KnNamn": f"Kommun {i}",
            "geometry": shapely.box(300000 + i * 1000, 6400000, 301000 + i * 1000, 6401000),
        }
        for i in range(290)
    ]
    source = tmp_path / "Kommun_Sweref99TM_region.shp"
    gpd.GeoDataFrame(rows, crs="EPSG:3006").to_file(source)
    output = municipalities.build_municipality_boundaries(
        tmp_path / "out.json.gz", source_path=source
    )
    document = json.loads(gzip.decompress(output.read_bytes()))
    assert document["source"]["license"] == "CC0"
    assert len(document["municipalities"]) == 290
    found = municipality_for_point(*lonlat(300500, 6400500), boundaries_path=output)
    assert found.code == "1000" and found.name == "Kommun 0" and not found.near_boundary


def test_builder_refuses_an_incomplete_layer(tmp_path):
    gpd = pytest.importorskip("geopandas")
    shapely = pytest.importorskip("shapely.geometry")
    source = tmp_path / "Kommun.shp"
    gpd.GeoDataFrame(
        [{"KnKod": "1480", "KnNamn": "Göteborg", "geometry": shapely.box(0, 0, 1, 1)}],
        crs="EPSG:3006",
    ).to_file(source)
    with pytest.raises(ValueError, match="290"):
        municipalities.build_municipality_boundaries(tmp_path / "o.json", source_path=source)


@pytest.mark.parametrize(
    "lonlat,code",
    [
        ((11.9746, 57.7089), "1480"),  # Göteborg
        ((12.0137, 57.6555), "1481"),  # Mölndal
        ((18.0686, 59.3293), "0180"),  # Stockholm
        ((13.0038, 55.6050), "1280"),  # Malmö
        ((20.2253, 67.8558), "2584"),  # Kiruna
        ((18.29, 57.64), "0980"),  # Gotland
    ],
)
def test_bundled_boundaries_find_known_towns(lonlat, code):
    found = municipality_for_point(*lonlat)
    assert found is not None and found.code == code and not found.near_boundary


def test_bundled_boundaries_cover_every_fgeo_municipality():
    from epsm_data.io import dataset_file, read_bytes
    from epsm_data.profiles import load_standard_record

    document = json.loads(
        gzip.decompress(read_bytes(dataset_file("municipalities", "boundaries.json.gz")))
    )
    codes = {item["code"] for item in document["municipalities"]}
    assert codes == set(load_standard_record("fgeo_bfs_2026_9")["fgeo_by_municipality"])
    assert document["source"]["license"] == "CC0"
    assert municipality_for_point(10.75, 59.91) is None  # Oslo
