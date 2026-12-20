import argparse
import json

import geopandas as gpd
from shapely.geometry import MultiPolygon, Polygon


CITYJSON_TEMPLATE = {
  "type": "CityJSON",
  "version": "2.0",
  "transform": {
    "scale": [1.0, 1.0, 1.0],
    "translate": [0.0, 0.0, 0.0]
  },
  "CityObjects": {},
  "vertices": []
}


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("input_path", type=str, help="Path to input file")
    args.add_argument("output_path", type=str, help="Path to output CityJSON file")
    args.add_argument("--name-column", type=str, default=None, help="The column to use as city object name")
    parsed_args = args.parse_args()

    gdf = gpd.read_file(parsed_args.input_path)
    if parsed_args.name_column is not None:
        gdf.set_index(parsed_args.name_column, inplace=True)

    valid_polys = gdf.geometry.notna() & ~gdf.geometry.is_empty
    valid_polys &= gdf.geometry.geom_type.isin(["Polygon", "MultiPolygon"])
    gdf_polys = gdf[valid_polys]

    cityjson = CITYJSON_TEMPLATE.copy()
    vertex_index = {}

    def add_vertex(coord):
        x, y = float(coord[0]), float(coord[1])
        z = float(coord[2]) if len(coord) > 2 else 0.0
        key = (x, y, z)
        if key not in vertex_index:
            vertex_index[key] = len(cityjson["vertices"])
            cityjson["vertices"].append([x, y, z])
        return vertex_index[key]

    def signed_area(ring_coords):
        return sum(
            x1 * y2 - x2 * y1
            for (x1, y1, _), (x2, y2, _) in zip(ring_coords, ring_coords[1:] + ring_coords[:1])
        )

    for idx, feature in gdf_polys.iterrows():
        cityobject_id = str(idx)
        geom = feature.geometry
        polygons = [geom] if isinstance(geom, Polygon) else list(geom.geoms)

        boundaries = []
        for polygon in polygons:
            ring_list = []
            for ring_number, ring in enumerate([polygon.exterior, *polygon.interiors]):
                # Shapely rings repeat the first coordinate to close them, while
                # CityJSON rings reference each vertex once. Exterior rings must
                # be CCW and interior rings CW.
                ring_coords = [
                    (float(c[0]), float(c[1]), float(c[2]) if len(c) > 2 else 0.0)
                    for c in list(ring.coords)[:-1]
                ]
                is_ccw = signed_area(ring_coords) > 0
                if (ring_number == 0 and not is_ccw) or (ring_number > 0 and is_ccw):
                    ring_coords.reverse()
                ring_list.append([add_vertex(coord) for coord in ring_coords])
            boundaries.append(ring_list)

        attributes = {
            k: str(feature[k])
            for k in feature.keys()
            if k != "geometry"
        }

        cityjson["CityObjects"][cityobject_id] = {
            "type": "Building",
            "attributes": attributes,
            "geometry": [
                {
                    "type": "MultiSurface",
                    "boundaries": boundaries
                }
            ]
        }

    with open(parsed_args.output_path, "w") as f:
        json.dump(cityjson, f)

    print(f"CityJSON file written to {parsed_args.output_path}")
