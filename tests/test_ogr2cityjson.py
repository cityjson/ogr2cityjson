import json
import subprocess
import sys
from pathlib import Path

import geopandas as gpd
from shapely.geometry import MultiPolygon, Point, Polygon


SCRIPT = Path(__file__).resolve().parents[1] / "ogr2cityjson.py"


def test_converts_polygon_and_multipolygon_and_skips_empty_or_other_geometries(tmp_path):
    polygon = Polygon(
        [(0, 0, 1), (4, 0, 1), (4, 4, 1), (0, 4, 1)],
        holes=[[(1, 1, 1), (1, 2, 1), (2, 2, 1), (2, 1, 1)]],
    )
    multipolygon = MultiPolygon(
        [
            Polygon([(10, 10, 2), (12, 10, 2), (12, 12, 2), (10, 12, 2)]),
            Polygon([(20, 20, 3), (22, 20, 3), (22, 22, 3), (20, 22, 3)]),
        ]
    )
    gdf = gpd.GeoDataFrame(
        {"name": ["polygon", "multipolygon", "empty", "point", "missing"]},
        geometry=[polygon, multipolygon, Polygon(), Point(0, 0), None],
        crs="EPSG:4326",
    )
    input_path = tmp_path / "input.geojson"
    output_path = tmp_path / "output.city.json"
    gdf.to_file(input_path, driver="GeoJSON")

    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(input_path), str(output_path)],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "CityJSON file written" in result.stdout

    cityjson = json.loads(output_path.read_text())
    assert set(cityjson["CityObjects"]) == {"0", "1"}
    assert cityjson["CityObjects"]["0"]["geometry"][0]["type"] == "MultiSurface"
    assert len(cityjson["CityObjects"]["0"]["geometry"][0]["boundaries"]) == 1
    assert len(cityjson["CityObjects"]["0"]["geometry"][0]["boundaries"][0]) == 2
    assert len(cityjson["CityObjects"]["1"]["geometry"][0]["boundaries"]) == 2
    assert all(len(vertex) == 3 for vertex in cityjson["vertices"])
    def area(ring):
        points = [cityjson["vertices"][idx] for idx in ring]
        return sum(
            x1 * y2 - x2 * y1
            for (x1, y1, _), (x2, y2, _) in zip(points, points[1:] + points[:1])
        )

    for obj in cityjson["CityObjects"].values():
        for polygon_boundary in obj["geometry"][0]["boundaries"]:
            assert len(polygon_boundary) in (1, 2)
            for ring_number, ring in enumerate(polygon_boundary):
                assert len(ring) == 4
                assert len(set(ring)) == 4
                assert all(0 <= idx < len(cityjson["vertices"]) for idx in ring)
                assert (area(ring) > 0) == (ring_number == 0)
    assert len(cityjson["vertices"]) == len({tuple(v) for v in cityjson["vertices"]})
