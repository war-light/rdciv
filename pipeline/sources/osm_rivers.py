"""Rivers: OpenStreetMap's named rivers, via the Overpass API."""

import json
from urllib.parse import quote

from ..core.source import Source, SourceInfo

BBOX = (17.3, -72.1, 20.1, -68.2)  # south, west, north, east
QUERY = f'[out:json][timeout:240];way["waterway"="river"]["name"]{BBOX};out geom tags;'
URL = "https://overpass-api.de/api/interpreter?data=" + quote(QUERY)
FILE = "rivers.json"
MIN_KM = 25  # a river shorter than this (all its named ways together) is left out
RANKS = [(150, 3), (90, 5), (50, 7)]  # length ≥ km → rank (smaller = wider); 9 otherwise


def length_km(line):
    from math import cos, hypot, radians
    return sum(hypot((b[0] - a[0]) * 111.32 * cos(radians(a[1])), (b[1] - a[1]) * 110.57) for a, b in zip(line, line[1:]))


class OsmRivers(Source):
    info = SourceInfo(
        id="osm_rivers",
        title="OpenStreetMap rivers",
        publisher="OpenStreetMap contributors (via the Overpass API)",
        homepage="https://www.openstreetmap.org/copyright",
        license="ODbL 1.0 (© OpenStreetMap contributors)",
        description=f"Every way tagged waterway=river with a name in the map's window. Rivers whose named ways add "
        f"up to less than {MIN_KM} km are left out; the longer a river, the wider it is drawn.",
        description_es=f"Todas las vías con waterway=river y nombre dentro de la ventana del mapa. Se omiten los ríos "
        f"cuyas vías con nombre suman menos de {MIN_KM} km; cuanto más largo el río, más ancho se dibuja.",
        used_for=["Rivers"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force)

    def process(self):
        data = json.loads((self.raw_dir / FILE).read_text(encoding="utf-8"))
        by_name: dict[str, list] = {}
        for el in data["elements"]:
            if el.get("type") != "way" or not el.get("geometry"):
                continue
            line = [(round(p["lon"], 5), round(p["lat"], 5)) for p in el["geometry"]]
            by_name.setdefault(el["tags"]["name"].strip(), []).append(line)
        rivers = []
        kept = {}
        for name, lines in by_name.items():
            km = sum(length_km(l) for l in lines)
            if km < MIN_KM:
                continue
            rank = next((r for m, r in RANKS if km >= m), 9)
            kept[name] = round(km)
            rivers += [{"name": name, "rank": rank, "line": l} for l in lines]
        top = sorted(kept.items(), key=lambda kv: -kv[1])
        print(f"    {len(by_name)} named rivers, {len(kept)} kept (≥ {MIN_KM} km): "
              + ", ".join(f"{n} {k}" for n, k in top[:10]) + " …")
        return {"vintage": "OpenStreetMap (Overpass API)", "_files": [FILE], "rivers": rivers}
