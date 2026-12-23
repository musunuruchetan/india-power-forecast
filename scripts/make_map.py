# /// script
# requires-python = ">=3.12"
# dependencies = ["pyshp", "shapely"]
# ///
"""Draw docs/map.json, the state outlines on the web page. Needed again only if the map changes.

Source: States/Admin2 from https://github.com/datameet/maps (CC BY 4.0).
Usage: uv run scripts/make_map.py <folder with Admin2.shp>
"""

import json
import math
import sys
from pathlib import Path

import shapefile
from shapely.geometry import shape
from shapely.ops import unary_union

WIDTH = 1000  # the map is this many units wide
SQUEEZE = math.cos(math.radians(22.5))  # a degree of longitude is this much shorter than latitude
SMALLEST = 0.02  # square degrees; islets below this would be specks


def main() -> None:
    reader = shapefile.Reader(str(Path(sys.argv[1]) / "Admin2.shp"))
    states = {r.record["ST_NM"]: shape(r.shape.__geo_interface__).buffer(0) for r in reader}
    far = [name for name in states if "Andaman" in name or "Lakshadweep" in name]
    land = {name: area for name, area in states.items() if name not in far}
    west, south, east, north = unary_union(list(land.values())).bounds
    scale = WIDTH / ((east - west) * SQUEEZE)

    def path(area) -> str:
        area = area.simplify(0.025)
        parts = []
        for piece in getattr(area, "geoms", [area]):
            if piece.area < SMALLEST and piece.area < area.area / 2:
                continue
            for ring in [piece.exterior, *(r for r in piece.interiors if r.length > 0.4)]:
                points = [
                    f"{(x - west) * SQUEEZE * scale:.0f} {(north - y) * scale:.0f}"
                    for x, y in ring.coords[:-1]
                ]
                parts.append("M" + "L".join(points) + "Z")
        return "".join(parts)

    answer = {
        "width": WIDTH,
        "height": round((north - south) * scale),
        "states": {name: path(area) for name, area in sorted(states.items())},
    }
    target = Path(__file__).parent.parent / "docs" / "map.json"
    target.write_text(json.dumps(answer, separators=(",", ":")))
    print(target.stat().st_size, "bytes;", ", ".join(answer["states"]))


if __name__ == "__main__":
    main()
