"""Provinces (the data contract's "states"): census profile, ranks, land cover and a label anchor.

Ranks are among the 31 provinces and the Distrito Nacional (1 = highest). The label anchor is the province's
"pole of inaccessibility" on the hex map (the hex farthest from the border, by hex steps, or one nearly as deep
that fits a bigger name), turned along the province's long axis when that helps, and sized to fit the run of the
province's own hexes through the anchor.
"""

from __future__ import annotations

import math
from collections import deque

from ..core.hexgrid import HexGrid
from ..core.store import load_interim, write_web
from .dr import share

REQUIRES = ["_world", "one_boundaries", "one_census"]
PRODUCES = ["states.json"]

MIN_LABEL_KM, MAX_LABEL_KM = 2.5, 16.0  # suggested font height range, map km
PCT_KEYS = ["forest", "crop", "pasture", "grass", "shrub", "wetland", "developed"]
RANK_KEYS = ["population", "density", "area_km2", "urban", "internet", "university", "piped_water"]


def profile(rec: dict, area_km2: float | None) -> dict:
    """The figures every place (country, province, municipality) carries, from summed census counts."""
    pop = rec["population"]
    return {
        "population": pop,
        "men": rec["men"],
        "women": rec["women"],
        "area_km2": round(area_km2, 1) if area_km2 else None,
        "density": round(pop / area_km2, 1) if area_km2 else None,
        "urban": share(rec.get("urban") or 0, (rec.get("urban") or 0) + (rec.get("rural") or 0)),
        "internet": share(rec.get("internet_yes") or 0, (rec.get("internet_yes") or 0) + (rec.get("internet_no") or 0)),
        "university": share(rec.get("university") or 0, rec.get("pop3") or 0),
        "no_schooling": share(rec.get("no_schooling") or 0, rec.get("pop3") or 0),
        "piped_water": share(rec.get("piped_inside") or 0, rec.get("households") or 0),
        "households": rec.get("households") or None,
        "household_size": round(pop / rec["households"], 2) if rec.get("households") else None,
    }


def label_anchor(grid: HexGrid, owner: list[int], s: int, name: str) -> dict | None:
    """{x, y, angle, size} for province index `s`, or None if it owns no hex.

    angle: degrees, clockwise on screen (y down), in (-90, 90]. size: suggested font height in map km.
    """
    cells = [i for i, o in enumerate(owner) if o == s]
    if not cells:
        return None
    dist = {}
    queue = deque()
    for c in cells:
        nb = grid.neighbours(c)
        if len(nb) < 6 or any(owner[n] != s for n in nb):
            dist[c] = 0
            queue.append(c)
    while queue:
        c = queue.popleft()
        for n in grid.neighbours(c):
            if owner[n] == s and n not in dist:
                dist[n] = dist[c] + 1
                queue.append(n)
    pts = {c: grid.center(*grid.col_row(c)) for c in cells}
    mx = sum(p[0] for p in pts.values()) / len(cells)
    my = sum(p[1] for p in pts.values()) / len(cells)
    sxx = sum((p[0] - mx) ** 2 for p in pts.values())
    syy = sum((p[1] - my) ** 2 for p in pts.values())
    sxy = sum((p[0] - mx) * (p[1] - my) for p in pts.values())
    theta = 0.5 * math.atan2(2 * sxy, sxx - syy)
    angles = [0.0] + ([theta] if 1 <= abs(math.degrees(theta)) <= 45 else [])
    step = grid.radius / 4

    def reach(x: float, y: float, ux: float, uy: float) -> float:
        t = 0.0
        while True:
            c = grid.cell_at(x + (t + step) * ux, y + (t + step) * uy)
            if c < 0 or owner[c] != s:
                return t + step / 2
            t += step

    def fit(c: int, t: float) -> float:
        (x, y), ux, uy = pts[c], math.cos(t), math.sin(t)
        across = 2 * min(reach(x, y, -uy, ux), reach(x, y, uy, -ux))
        h, offsets = 0.8 * across, [0.0]
        for _ in range(3):
            along = min(
                2 * min(reach(x - o * uy, y + o * ux, ux, uy), reach(x - o * uy, y + o * ux, -ux, -uy))
                for o in offsets
            )
            h = min(h, 0.9 * along / (0.6 * max(len(name), 4)))
            offsets = [0.0, h / 2, -h / 2]
        return h

    far = max(dist.values())
    best = None
    for c in cells:
        if dist[c] < far - 1:
            continue
        for t in angles:
            size = fit(c, t) / (1.25 if t else 1.0)
            score = (round(size, 1), -math.hypot(pts[c][0] - mx, pts[c][1] - my))
            if best is None or score > best[0]:
                best = (score, c, t, size * (1.25 if t else 1.0))
    _, pole, angle, size = best
    px, py = pts[pole]
    return {
        "x": round(px, 1),
        "y": round(py, 1),
        "angle": round(math.degrees(angle), 1),
        "size": round(max(MIN_LABEL_KM, min(MAX_LABEL_KM, size)), 1),
    }


def land_shares(world: dict, cells: list[int]) -> dict | None:
    """Mean world `pct` (0..100) over the cells with land-cover samples, as 0..1 fractions."""
    pct, cover = world.get("pct"), world.get("cover")
    cells = [i for i in cells if cover[i]]
    if not pct or not cells:
        return None
    return {k: round(sum(pct[k][i] for i in cells) / len(cells) / 100, 3) for k in PCT_KEYS}


def add_ranks(rows: list[dict]) -> None:
    for r in rows:
        r["ranks"] = {}
    for key in RANK_KEYS:
        have = sorted((r for r in rows if r.get(key) is not None), key=lambda r: -r[key])
        for k, r in enumerate(have, 1):
            r["ranks"][key] = k
        for r in rows:
            r["ranks"].setdefault(key, None)


def build() -> None:
    world = load_interim("_world")
    bounds = {s["fips"]: s for s in load_interim("one_boundaries")["states"]}
    census = {p["code"]: p for p in load_interim("one_census")["provinces"]}
    grid = HexGrid(**world["grid"])
    owner = world["owner"]

    states = []
    for i, fips in enumerate(world["states"]):
        b = bounds[fips]
        cells = [c for c, o in enumerate(owner) if o == i]
        states.append({
            "fips": fips,
            "abbr": b["abbr"],
            "name": b["name"],
            **profile(census[fips], b["area_km2"]),
            "hexes": len(cells),
            "label": label_anchor(grid, owner, i, b["name"]),
            "land": land_shares(world, cells),
        })
    add_ranks(states)
    write_web("states.json", states)
    total = sum(s["population"] for s in states)
    print(f"    {len(states)} provinces, population {total:,}; smallest by hexes: "
          + ", ".join(f"{s['name']} {s['hexes']}" for s in sorted(states, key=lambda s: s["hexes"])[:3]))
