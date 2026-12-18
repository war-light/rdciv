"""Helpers shared by the builders (not a builder: no build()): census municipalities on the boundary polygons."""

from __future__ import annotations

from ..core.names import norm

# Census 2022 municipalities that are not in ONE's 2021 boundary file, and the polygon whose figures include them:
# all three were distritos municipales of these municipalities before they were raised to municipalities.
MERGED_INTO = {("09", "san victor"): "moca", ("17", "matanzas"): "bani", ("25", "baitoa"): "santiago"}
# The same municipality under another name in the boundary file.
POLYGON_NAME = {("24", "villa la mata"): "la mata"}

COUNT_KEYS = ["population", "men", "women", "urban", "rural", "internet_yes", "internet_no", "pop5", "pop3",
              "university", "no_schooling", "households", "piped_inside", "piped_yard"]


def polygon_key(m: dict) -> tuple[str, str]:
    """(province code, normalised polygon name) of the boundary polygon holding census municipality `m`."""
    key = (m["province"], norm(m["name"]))
    return (key[0], MERGED_INTO.get(key) or POLYGON_NAME.get(key) or key[1])


def municipal_counts(census: dict, boundaries: dict, world_counties: list[str]) -> list[dict]:
    """One record per boundary polygon, in world["counties"] order: the summed census counts of the municipalities
    it holds, their names (`includes`) and the polygon's own name and area."""
    by_geoid = {c["geoid"]: c for c in boundaries["counties"]}
    index = {(by_geoid[g]["state_fips"], norm(by_geoid[g]["name"])): k for k, g in enumerate(world_counties)}
    out = []
    for g in world_counties:
        c = by_geoid[g]
        out.append({"geoid": g, "name": c["name"], "province": c["state_fips"], "area_km2": c["area_km2"],
                    "includes": [], **{k: 0 for k in COUNT_KEYS}, "_n": 0})
    missing = []
    for m in census["municipalities"]:
        k = index.get(polygon_key(m))
        if k is None:
            missing.append(m["name"])
            continue
        rec = out[k]
        rec["includes"].append(m["name"])
        rec["_n"] += 1
        for key in COUNT_KEYS:
            rec[key] += m.get(key) or 0
    if missing:
        raise ValueError(f"census municipalities without a polygon: {missing}")
    empty = [r["name"] for r in out if not r["_n"]]
    if empty:
        raise ValueError(f"polygons without census figures: {empty}")
    for r in out:
        del r["_n"]
    return out


def share(num: float, den: float) -> float | None:
    return round(num / den, 4) if den else None
