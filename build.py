"""Build the static dashboard page (docs/index.html) from the processed data.

The page is a single self-contained HTML file: the data and county shapes are
embedded, and charts are drawn in the browser with Plotly.js. GitHub Pages serves
it straight from the docs/ folder.

Run:  python build.py   (after analysis.py)
"""
import json
import pathlib
from datetime import date

HERE = pathlib.Path(__file__).parent
DATA = json.loads((HERE / "data" / "processed" / "dashboard_data.json").read_text())
GEO = json.loads((HERE / "data" / "raw" / "kenya_counties.geojson").read_text())
DOCS = HERE / "docs"
DOCS.mkdir(exist_ok=True)


def shrink(coords):
    """Round coordinates to ~100 m so the embedded map stays small."""
    if isinstance(coords[0], (int, float)):
        return [round(coords[0], 3), round(coords[1], 3)]
    return [shrink(c) for c in coords]


def ring_area(ring):
    return sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(ring, ring[1:]))


def rewind(geom):
    """Plotly draws maps with d3-geo, which expects outer rings clockwise and holes
    anticlockwise (the reverse of the GeoJSON spec). Without this every county is
    drawn as 'the whole world except the county'."""
    polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    for poly in polys:
        for i, ring in enumerate(poly):
            clockwise = ring_area(ring) < 0
            if (i == 0 and not clockwise) or (i > 0 and clockwise):
                ring.reverse()
    return geom


for f in GEO["features"]:
    rewind(f["geometry"])

geo_small = {
    "type": "FeatureCollection",
    "features": [
        {"type": "Feature",
         "properties": {"name": f["properties"]["shapeName"]},
         "geometry": {"type": f["geometry"]["type"], "coordinates": shrink(f["geometry"]["coordinates"])}}
        for f in GEO["features"]
    ],
}

TEMPLATE = (HERE / "template.html").read_text(encoding="utf-8")
html = (TEMPLATE
        .replace("/*__DATA__*/null", json.dumps(DATA, separators=(",", ":")))
        .replace("/*__GEO__*/null", json.dumps(geo_small, separators=(",", ":")))
        .replace("__BUILT__", date.today().strftime("%d %B %Y")))
(DOCS / "index.html").write_text(html, encoding="utf-8")
print(f"Wrote docs/index.html ({len(html) // 1024} KB)")
