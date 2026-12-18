"""Cities = the 158 municipalities of the 2022 census, each drawn at its head town (cabecera).

A city's population is its whole municipality's (urban and rural), as the census counts it; the map has no
separate figure for the town itself. The head town is found in GeoNames by name (or alternate name) inside the
municipality's polygon. Each city keeps its true position (x, y) and gets one land cell for its banner: the cell
under the town, snapped to the nearest Dominican land cell when that is water or Haiti, and nudged up to 2 rings
away when a bigger city already holds it. Its footprint is that cell plus the built-up hexes of its municipality
within 2 rings.
"""

from __future__ import annotations

import math

from ..core.geo import MapProjection, Shape
from ..core.hexgrid import HexGrid
from ..core.names import norm
from ..core.store import load_interim, load_interim_payload, write_web
from .dr import polygon_key
from .states import profile

REQUIRES = ["_world", "one_boundaries", "one_census", "geonames"]
PRODUCES = ["cities.json", "nation.json"]

CAPITAL = ("01", "santo domingo de guzman")
# Census municipality → the name of its head town where the two differ.
SEAT = {
    ("01", "santo domingo de guzman"): "Santo Domingo",
    ("08", "el seibo"): "Santa Cruz de El Seibo",
    ("25", "santiago"): "Santiago de los Caballeros",
    ("22", "san juan"): "San Juan de la Maguana",
    ("23", "san pedro de macoris"): "San Pedro de Macorís",
    ("30", "hato mayor"): "Hato Mayor del Rey",
    ("15", "monte cristi"): "San Fernando de Monte Cristi",
    ("32", "santo domingo norte"): "Villa Mella",
    ("26", "villa los almacigos"): "Los Almácigos",
    ("18", "villa montellano"): "Monte Llano",
    ("06", "eugenio maria de hostos"): "Hostos",
}
# The name shown on the map where the census name is long or is the province's.
DISPLAY = {("01", "santo domingo de guzman"): "Santo Domingo"}
CODE_RANK = {"PPLC": 0, "PPLA": 1, "PPLA2": 2, "PPLA3": 3, "PPL": 4}
FOOTPRINT_DEVELOPED = 30  # % built-up for a hex to join a city's footprint
FOOTPRINT_RINGS = 2
PEERS = 5


def ring_search(grid: HexGrid, start: int, max_rings: int):
    """Yield (ring, cell) for every cell within `max_rings` steps of `start`, nearest rings first."""
    seen = {start}
    frontier = [start]
    yield 0, start
    for ring in range(1, max_rings + 1):
        nxt = []
        for c in frontier:
            for n in grid.neighbours(c):
                if n not in seen:
                    seen.add(n)
                    nxt.append(n)
                    yield ring, n
        frontier = nxt


def nearest_land(grid: HexGrid, owner: list[int], cell: int, x: float, y: float, state: int, max_rings=8):
    """Nearest Dominican land cell to (x, y), preferring province `state`: the first ring with land, plus one more."""
    found_ring = None
    best = None
    for ring, c in ring_search(grid, cell, max_rings):
        if found_ring is not None and ring > found_ring + 1:
            break
        if owner[c] < 0:
            continue
        found_ring = ring if found_ring is None else found_ring
        cx, cy = grid.center(*grid.col_row(c))
        score = (owner[c] != state, math.hypot(cx - x, cy - y))
        if best is None or score < best[0]:
            best = (score, c)
    return best[1] if best else -1


def free_cell(grid: HexGrid, owner, taken: set, cell: int, x: float, y: float, state: int, max_rings=2):
    """Nearest untaken land cell within `max_rings`, preferring `state`; None if there is none."""
    best = None
    for ring, c in ring_search(grid, cell, max_rings):
        if owner[c] < 0 or c in taken:
            continue
        cx, cy = grid.center(*grid.col_row(c))
        score = (owner[c] != state, math.hypot(cx - x, cy - y))
        if best is None or score < best[0]:
            best = (score, c)
    return best[1] if best else None


def name_index(places: list[dict]) -> dict[str, list[dict]]:
    """Normalised name or alternate name → GeoNames places."""
    out: dict[str, list[dict]] = {}
    for p in places:
        for n in {norm(p["name"]), *(norm(a) for a in p["alt"])}:
            out.setdefault(n, []).append(p)
    return out


def find_seat(by_name: dict[str, list[dict]], seat: str, poly: Shape, tol_deg: float = 0.02):
    """The GeoNames place named `seat` (or with it among its alternate names) inside `poly`, most important first;
    failing that, one within ~2 km of its outline (GeoNames points and ONE's outlines do not always agree)."""
    named = by_name.get(norm(seat), [])
    hits = [p for p in named if poly.contains(p["lon"], p["lat"])]
    if not hits:
        hits = [p for p in named
                if any(abs(p["lon"] - x) < tol_deg and abs(p["lat"] - y) < tol_deg for r in poly.rings for x, y in r)]
    hits.sort(key=lambda p: (CODE_RANK.get(p["code"], 9), -p["population"]))
    return hits[0] if hits else None


def build() -> None:
    world = load_interim("_world")
    bounds = load_interim("one_boundaries")
    census_payload = load_interim_payload("one_census")
    census = census_payload["data"]
    places = load_interim("geonames")["places"]
    proj = MapProjection(**world["projection"])
    grid = HexGrid(**world["grid"])
    owner, county, pct = world["owner"], world["county"], world["pct"]
    state_index = {fips: i for i, fips in enumerate(world["states"])}
    abbr = {s["fips"]: s["abbr"] for s in bounds["states"]}
    prov_name = {s["fips"]: s["name"] for s in bounds["states"]}
    polygons = {(c["state_fips"], norm(c["name"])): c for c in bounds["counties"]}
    county_index = {g: k for k, g in enumerate(world["counties"])}

    by_name = name_index(places)
    cities, by_largest, at_pole = [], [], []
    for m in census["municipalities"]:
        key = (m["province"], norm(m["name"]))
        poly_rec = polygons[polygon_key(m)]
        poly = Shape(poly_rec["rings"])
        seat = SEAT.get(key, m["name"])
        place = find_seat(by_name, seat, poly)
        if place is None:
            inside = [p for p in places if poly.contains(p["lon"], p["lat"])]
            inside.sort(key=lambda p: (-p["population"], CODE_RANK.get(p["code"], 9)))
            place = inside[0] if inside else None
            by_largest.append(f"{m['name']} → {place['name'] if place else '?'}")
        if place is not None:
            lon, lat = place["lon"], place["lat"]
        else:  # the middle of the polygon's bounding box, snapped to land below
            x0, y0, x1, y1 = poly.bbox
            lon, lat = (x0 + x1) / 2, (y0 + y1) / 2
            at_pole.append(m["name"])
        x, y = proj(lon, lat)
        prov = m["province"]
        cities.append({
            "id": f"{prov}-{key[1].replace(' ', '-')}",
            "name": DISPLAY.get(key, m["name"]),
            "full": f"{m['name']}, {prov_name[prov]}" if m["name"] != prov_name[prov] else m["name"],
            "seat": place["name"] if place else None,
            "states": [abbr[prov]],
            "province": prov,
            "municipality": poly_rec["geoid"],
            "capital": key == CAPITAL,
            "metro": True,
            "x": round(x, 1),
            "y": round(y, 1),
            "cell": grid.cell_at(x, y),
            **profile(m, None),
        })
    # The capital first (banners are placed in this order and it is within a few people of the largest), then by size.
    cities.sort(key=lambda c: (not c.get("capital"), -c["population"]))

    taken: set[int] = set()
    snapped, moved, shared = [], [], []
    for c in cities:
        state = state_index[c["province"]]
        cell = c["cell"]
        if cell < 0 or owner[cell] < 0:
            cell = nearest_land(grid, owner, max(cell, 0), c["x"], c["y"], state)
            snapped.append(c["name"])
        if cell in taken:
            alt = free_cell(grid, owner, taken, cell, c["x"], c["y"], state)
            if alt is None:
                shared.append(c["name"])
            else:
                cell = alt
                moved.append(c["name"])
        taken.add(cell)
        c["cell"] = cell

    for c in cities:
        k = county_index[c["municipality"]]
        feet = {c["cell"]}
        for _, n in ring_search(grid, c["cell"], FOOTPRINT_RINGS):
            if county[n] == k and pct["developed"][n] >= FOOTPRINT_DEVELOPED and (n not in taken or n == c["cell"]):
                feet.add(n)
        c["footprint"] = sorted(feet)
        del c["area_km2"], c["density"]

    for c in cities:
        c["ranks"] = {}
    for key in ("population", "urban", "internet", "university", "piped_water"):
        have = sorted((c for c in cities if c.get(key) is not None), key=lambda c: -c[key])
        for r, c in enumerate(have, 1):
            c["ranks"][key] = r
    for i, c in enumerate(cities):
        lp = math.log(c["population"])
        near = sorted((abs(math.log(o["population"]) - lp), j) for j, o in enumerate(cities) if j != i)
        c["peers"] = [cities[j]["id"] for _, j in near[:PEERS]]

    print(f"    {len(cities)} cities; head town found by name for {len(cities) - len(by_largest) - len(at_pole)}")
    for label, items in (
        ("placed at the largest GeoNames place in their municipality", by_largest),
        ("placed in the middle of their municipality", at_pole),
        ("snapped off water", snapped),
        ("moved to a free neighbouring cell", moved),
        ("still sharing a cell", shared),
    ):
        if items:
            print(f"    {len(items)} {label}: {', '.join(items[:10])}{' …' if len(items) > 10 else ''}")

    area = sum(s["area_km2"] for s in bounds["states"])
    write_web("cities.json", cities)
    write_web(
        "nation.json",
        {
            "vintage": census_payload["vintage"],
            "year": census["year"],
            "nation": {**profile(census["nation"], area), "provinces": len(bounds["states"]),
                       "municipalities": len(census["municipalities"])},
            "yields": [],
            "industries": {},
        },
    )
