import json
import subprocess
import sys
from pathlib import Path

import geopandas as gpd
from shapely.geometry import MultiPolygon, Polygon


SCRIPT = Path(__file__).resolve().parents[1] / "ogr2cityjson.py"


def run_conversion(tmp_path, *extra_args):
    gdf = gpd.GeoDataFrame(
        {"name": ["building"]},
        geometry=[MultiPolygon([Polygon([(0, 0), (1, 0), (1, 1), (0, 1)])])],
        crs="EPSG:4326",
    )
    input_path = tmp_path / "input.geojson"
    output_path = tmp_path / "output.city.json"
    gdf.to_file(input_path, driver="GeoJSON")
    subprocess.run(
        [sys.executable, str(SCRIPT), str(input_path), str(output_path), *extra_args],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(output_path.read_text())


def test_geometry_has_default_lod(tmp_path):
    cityjson = run_conversion(tmp_path)
    geometry = cityjson["CityObjects"]["0"]["geometry"][0]
    assert geometry["lod"] == "2.0"


def test_geometry_uses_configured_lod(tmp_path):
    cityjson = run_conversion(tmp_path, "--lod", "1.2")
    geometry = cityjson["CityObjects"]["0"]["geometry"][0]
    assert geometry["lod"] == "1.2"
