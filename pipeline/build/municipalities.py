"""Municipalities: the census profile of each boundary polygon, aligned with world.json's `counties`.

Three municipalities created after ONE's 2021 boundary file (San Víctor, Matanzas, Baitoa) are counted inside the
municipality they were part of; `includes` lists every census municipality a polygon holds.
"""

from __future__ import annotations

from ..core.store import load_interim, write_web
from .dr import municipal_counts
from .states import RANK_KEYS, add_ranks, land_shares, profile

REQUIRES = ["_world", "one_boundaries", "one_census"]
PRODUCES = ["municipalities.json"]


def build() -> None:
    world = load_interim("_world")
    counts = municipal_counts(load_interim("one_census"), load_interim("one_boundaries"), world["counties"])
    cells: dict[int, list[int]] = {}
    for i, k in enumerate(world["county"]):
        if k >= 0:
            cells.setdefault(k, []).append(i)
    rows = []
    for k, rec in enumerate(counts):
        rows.append({
            "geoid": rec["geoid"],
            "name": rec["name"],
            "state": rec["province"],
            "includes": rec["includes"],
            **profile(rec, rec["area_km2"]),
            "hexes": len(cells.get(k, [])),
            "land": land_shares(world, cells.get(k, [])),
        })
    add_ranks(rows)
    write_web("municipalities.json", {"rank_keys": RANK_KEYS, "municipalities": rows})
    no_hex = [r["name"] for r in rows if not r["hexes"]]
    print(f"    {len(rows)} municipalities" + (f"; without a hex of their own: {', '.join(no_hex)}" if no_hex else ""))
