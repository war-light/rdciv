"""Validate web/data/*.json against docs/DATA_CONTRACTS.md and report data quality.

    uv run python -m pipeline check

Part 1 checks each file's shape: required keys, types, per-cell array lengths and value ranges, and cross
references (lens sources, province order, city cells). Part 2 is a data-quality report: the density lens against
the census total, cities on water or sharing a cell, rivers outside the map, and per-lens null shares.

Every line is PASS, WARN or FAIL (NOTE for information). The exit code is 1 if anything FAILed. WARN thresholds are
the constants below.

Part 3 runs builder-level checks: any module in pipeline/build/ may define

    def check(web_dir: Path) -> list[tuple[str, str]]   # [(level, message)], level in PASS/NOTE/WARN/FAIL

to validate the files it PRODUCES. It is discovered automatically (see run_builder_checks); a check that raises is
reported as a FAIL with the error.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path

from .core.geo import MapProjection
from .core.hexgrid import HexGrid
from .core.paths import INTERIM, WEB_DATA

# Density lens × hex land area vs the census total. lenses.py places every resident, so this mainly catches
# dropped or double-counted people.
CONSERVATION_TOLERANCE = 0.005
LENS_NULL_WARN = 0.02  # share of Dominican land cells with a null lens value
# Islands big enough for hexes of their own: a point on each (lon, lat) and its province. On a 6 km grid a narrow
# channel can vanish and join the island to the mainland (Saona once was, through the Canal de Catuano).
ISLANDS = {"Isla Saona": (-68.72, 18.135, "La Romana"), "Isla Beata": (-71.52, 17.57, "Pedernales")}
PROVINCES = 32  # 31 provinces and the Distrito Nacional
MUNICIPALITIES = 158  # municipalities in the 2022 census

REQUIRED = ["world.json", "cities.json", "states.json", "nation.json", "lenses.json", "sources.json", "municipalities.json"]

WATER_IDS = range(0, 4)
RELIEF_IDS = range(0, 4)
COVER_KEYS = [
    "none", "forest_deciduous", "forest_evergreen", "forest_mixed", "scrub", "grassland",
    "pasture", "cropland", "wetland", "urban", "barren", "ice",
]
PCT_KEYS = ["forest", "crop", "pasture", "grass", "shrub", "wetland", "developed"]
LENS_FORMATS = {"int", "pct", "float", "category"}
LENS_SCALES = {"log", "linear"}
HIGHER_IS = {"good", "bad", "neutral"}
COLOR = re.compile(r"^#[0-9a-fA-F]{3}([0-9a-fA-F]{3})?([0-9a-fA-F]{2})?$")
CITY_ID = re.compile(r"^\d{2}-[a-z0-9]+(-[a-z0-9]+)*$")
# The census profile shared by provinces, municipalities, cities and the nation. Shares are fractions 0..1.
PROFILE_COUNTS = ["population", "men", "women", "households"]
PROFILE_SHARES = ["urban", "internet", "university", "no_schooling", "piped_water"]


# ---------------------------------------------------------------- reporting


class Report:
    """Collects PASS/WARN/FAIL/NOTE lines and prints them as they come."""

    def __init__(self, quiet: bool = False):
        self.lines: list[tuple[str, str]] = []
        self.quiet = quiet

    def _add(self, level: str, msg: str) -> None:
        self.lines.append((level, msg))
        if not self.quiet:
            print(f"  {level:4}  {msg}")

    def ok(self, msg):
        self._add("PASS", msg)

    def warn(self, msg):
        self._add("WARN", msg)

    def fail(self, msg):
        self._add("FAIL", msg)

    def note(self, msg):
        self._add("NOTE", msg)

    def section(self, title):
        if not self.quiet:
            print(f"\n[{title}]")

    def count(self, level: str) -> int:
        return sum(1 for lv, _ in self.lines if lv == level)

    @property
    def failed(self) -> bool:
        return self.count("FAIL") > 0


def is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _sample(items, n=5) -> str:
    items = list(items)
    more = f" … (+{len(items) - n})" if len(items) > n else ""
    return ", ".join(str(x) for x in items[:n]) + more


def need_keys(r: Report, what: str, obj, keys) -> bool:
    """FAIL if `obj` is not a dict or lacks keys. Returns True if all present."""
    if not isinstance(obj, dict):
        r.fail(f"{what}: expected an object, got {type(obj).__name__}")
        return False
    missing = [k for k in keys if k not in obj]
    if missing:
        r.fail(f"{what}: missing {', '.join(missing)}")
        return False
    return True


def check_cells(r: Report, name: str, arr, n: int, lo=None, hi=None, *, kind="int") -> bool:
    """A per-cell array: length n, every value an int (or number) within [lo, hi]."""
    if not isinstance(arr, list) or len(arr) != n:
        got = len(arr) if isinstance(arr, list) else type(arr).__name__
        r.fail(f"{name}: expected {n} values, got {got}")
        return False
    test = is_int if kind == "int" else is_num
    bad = [i for i, v in enumerate(arr) if not test(v) or (lo is not None and v < lo) or (hi is not None and v > hi)]
    if bad:
        r.fail(f"{name}: {len(bad)} values not {kind} in [{lo}, {hi}] (cells {_sample(bad)}; e.g. {arr[bad[0]]!r})")
        return False
    return True


# ---------------------------------------------------------------- validators


def check_world(r: Report, w) -> dict | None:
    """Validate world.json. Returns a small context (n, owner, states, …) for the other checks, or None."""
    if not isinstance(w, dict):
        r.fail("world.json: not an object")
        return None
    fails_before = r.count("FAIL")
    if w.get("version") != 2:
        r.fail(f"world.json: version is {w.get('version')!r}, expected 2")
    if not need_keys(r, "world.json grid", w.get("grid"), ["radius", "cols", "rows"]):
        return None
    g = w["grid"]
    if not (is_num(g["radius"]) and g["radius"] > 0 and is_int(g["cols"]) and is_int(g["rows"]) and g["cols"] > 0 and g["rows"] > 0):
        r.fail(f"world.json grid: bad values {g}")
        return None
    n = g["cols"] * g["rows"]
    need_keys(r, "world.json", w, ["width", "height", "margin", "projection", "owner", "county", "elev", "water", "relief",
                                   "cover", "pct", "tables", "states", "counties", "rivers"])
    need_keys(r, "world.json projection", w.get("projection"), ["min_x", "max_y", "margin", "lat1", "lat2", "lat0", "lon0"])

    states, counties = w.get("states") or [], w.get("counties") or []
    if not all(isinstance(s, dict) and {"fips", "abbr", "name"} <= s.keys() for s in states):
        r.fail("world.json states: every province needs fips, abbr, name")
    if len(states) != PROVINCES:
        r.fail(f"world.json states: {len(states)} provinces, expected {PROVINCES}")
    if not all(isinstance(c, dict) and {"geoid", "name"} <= c.keys() for c in counties):
        r.fail("world.json counties: every municipality needs geoid, name")

    ok = True
    owner = w.get("owner")
    ok &= check_cells(r, "world.json owner", owner, n, -2, len(states) - 1)
    ok &= check_cells(r, "world.json county", w.get("county"), n, -1, len(counties) - 1)
    ok &= check_cells(r, "world.json elev", w.get("elev"), n)
    if "elev_max" in w:
        ok &= check_cells(r, "world.json elev_max", w["elev_max"], n, 0, 4000)
    water = w.get("water")
    ok &= check_cells(r, "world.json water", water, n, 0, 3)
    ok &= check_cells(r, "world.json relief", w.get("relief"), n, 0, 3)
    ok &= check_cells(r, "world.json cover", w.get("cover"), n, 0, len(COVER_KEYS) - 1)
    owner_ok = isinstance(owner, list) and len(owner) == n and all(is_int(v) for v in owner)

    if owner_ok and isinstance(water, list) and len(water) == n:
        wet_land = sum(1 for o, wt in zip(owner, water) if o != -1 and wt != 0)
        dry_water = sum(1 for o, wt in zip(owner, water) if o == -1 and wt == 0)
        if wet_land or dry_water:
            r.warn(f"world.json: owner/water disagree on {wet_land} land cells with water>0 and {dry_water} water cells with water=0")
        empty = [s["name"] for k, s in enumerate(states) if k not in set(owner)]
        if empty:
            r.fail(f"world.json: provinces with no hex: {_sample(empty)}")
        if isinstance(w.get("relief"), list) and len(w["relief"]) == n:
            bad = sum(1 for wt, rl in zip(water, w["relief"]) if is_int(wt) and wt != 0 and rl != 0)
            if bad:
                r.fail(f"world.json relief: {bad} water cells have relief != 0")
        if isinstance(w.get("county"), list) and len(w["county"]) == n:
            loose = sum(1 for o, k in zip(owner, w["county"]) if (o >= 0) != (k >= 0))
            if loose:
                r.fail(f"world.json county: {loose} cells where province and municipality disagree on land/not land")

    pct = w.get("pct")
    if need_keys(r, "world.json pct", pct, PCT_KEYS):
        for k in PCT_KEYS:
            ok &= check_cells(r, f"world.json pct.{k}", pct[k], n, 0, 100)
        if owner_ok and all(isinstance(pct[k], list) and len(pct[k]) == n for k in PCT_KEYS):
            over = [i for i in range(n) if sum(pct[k][i] or 0 for k in PCT_KEYS if is_num(pct[k][i])) > 100 + len(PCT_KEYS)]
            if over:
                r.fail(f"world.json pct: {len(over)} cells sum above 100% (cells {_sample(over)})")

    tables = w.get("tables")
    if need_keys(r, "world.json tables", tables, ["water", "relief", "cover"]):
        for t, ids in (("water", WATER_IDS), ("relief", RELIEF_IDS)):
            got = sorted(e.get("id") for e in tables[t] if isinstance(e, dict))
            if got != list(ids) or not all("name" in e and "name_es" in e for e in tables[t]):
                r.fail(f"world.json tables.{t}: expected ids {list(ids)} with name and name_es, got {got}")
        bad = [e for e in tables["cover"] if not isinstance(e, dict) or not is_int(e.get("id")) or not 0 <= e["id"] < len(COVER_KEYS)
               or e.get("key") != COVER_KEYS[e["id"]] or "name" not in e or "name_es" not in e
               or (e["id"] and not COLOR.match(str(e.get("color", ""))))]
        if bad:
            r.fail(f"world.json tables.cover: {len(bad)} entries don't match the fixed cover ids/keys or lack name/name_es/color: {_sample(bad, 2)}")
        used = set(w.get("cover") or [])
        missing = sorted(used - {e.get("id") for e in tables["cover"] if isinstance(e, dict)})
        if missing:
            r.fail(f"world.json tables.cover: cover ids {missing} are used by cells but not described")

    rivers = w.get("rivers") or []
    bad = [i for i, rv in enumerate(rivers) if not isinstance(rv, dict) or not {"name", "rank", "pts"} <= rv.keys()
           or not is_int(rv["rank"]) or not isinstance(rv["pts"], list) or len(rv["pts"]) < 4 or len(rv["pts"]) % 2 or not all(is_num(v) for v in rv["pts"])]
    if bad:
        r.fail(f"world.json rivers: {len(bad)} malformed (need name, int rank, pts=[x0,y0,x1,y1,…])")

    if ok and r.count("FAIL") == fails_before:
        land = sum(1 for o in owner if o >= 0) if owner_ok else 0
        r.ok(f"world.json: {g['cols']}×{g['rows']} grid, {land} Dominican land hexes, {len(states)} provinces, "
             f"{len(counties)} municipality polygons, {len(rivers)} rivers")
    return {
        "n": n, "grid": g, "owner": owner if owner_ok else None, "states": states, "counties": counties,
        "water": water, "county": w.get("county"), "width": w.get("width"), "height": w.get("height"), "rivers": rivers,
        "projection": w.get("projection"),
    }


def _check_profile(r: Report, what: str, o: dict, *, area: bool) -> list[str]:
    """The census fields of a place. Returns a list of problems (empty = fine)."""
    bad = []
    for k in PROFILE_COUNTS:
        if not (is_int(o.get(k)) and o[k] >= 0):
            bad.append(f"{k}={o.get(k)!r}")
    if is_int(o.get("men")) and is_int(o.get("women")) and is_int(o.get("population")) and o["men"] + o["women"] != o["population"]:
        bad.append("men + women != population")
    for k in PROFILE_SHARES:
        v = o.get(k)
        if not (is_num(v) and 0 <= v <= 1):
            bad.append(f"{k}={v!r}")
    if not (is_num(o.get("household_size")) and 1 <= o["household_size"] <= 8):
        bad.append(f"household_size={o.get('household_size')!r}")
    if area:
        for k in ("area_km2", "density"):
            if not (is_num(o.get(k)) and o[k] > 0):
                bad.append(f"{k}={o.get(k)!r}")
    return bad


def _check_ranks(r: Report, what: str, rows: list[dict], n: int) -> None:
    """Every rank is an int in 1..n, and rank 1 of each key goes to the largest value."""
    keys = sorted({k for o in rows for k in (o.get("ranks") or {})})
    bad = []
    for k in keys:
        vals = [(o.get(k), o["ranks"].get(k)) for o in rows if isinstance(o.get("ranks"), dict) and k in o["ranks"]]
        if not all(is_int(rk) and 1 <= rk <= n for _, rk in vals):
            bad.append(f"{k}: ranks outside 1..{n}")
            continue
        top = [v for v, rk in vals if rk == 1]
        if top and is_num(top[0]) and any(is_num(v) and v > top[0] for v, _ in vals):
            bad.append(f"{k}: rank 1 is not the largest value")
    if bad:
        r.fail(f"{what} ranks: {_sample(bad)}")
    elif keys:
        r.ok(f"{what} ranks: {', '.join(keys)} in 1..{n}")


def check_states(r: Report, states, ctx: dict | None) -> None:
    if not isinstance(states, list):
        r.fail("states.json: expected a list")
        return
    fails_before = r.count("FAIL")
    if len(states) != PROVINCES:
        r.fail(f"states.json: {len(states)} provinces, expected {PROVINCES}")
    for k, s in enumerate(states):
        what = f"states.json {s.get('name') if isinstance(s, dict) else k}"
        if not need_keys(r, what, s, ["fips", "abbr", "name", "hexes", "land", *PROFILE_COUNTS, *PROFILE_SHARES]):
            continue
        if ctx and k < len(ctx["states"]) and (s["fips"], s["abbr"]) != (ctx["states"][k].get("fips"), ctx["states"][k].get("abbr")):
            r.fail(f"{what}: out of order with world.json states (index {k})")
        problems = _check_profile(r, what, s, area=True)
        if problems:
            r.fail(f"{what}: {_sample(problems)}")
    if r.count("FAIL") == fails_before:
        r.ok(f"states.json: {len(states)} provinces, {sum(s.get('population', 0) for s in states):,} people")
    _check_ranks(r, "states.json", [s for s in states if isinstance(s, dict)], len(states))


def check_cities(r: Report, cities, ctx: dict | None, state_abbrs: set) -> None:
    if not isinstance(cities, list):
        r.fail("cities.json: expected a list")
        return
    fails_before = r.count("FAIL")
    if len(cities) != MUNICIPALITIES:
        r.fail(f"cities.json: {len(cities)} municipalities, expected {MUNICIPALITIES}")
    ids = Counter(c.get("id") for c in cities if isinstance(c, dict))
    dup = [i for i, k in ids.items() if k > 1]
    if dup:
        r.fail(f"cities.json: duplicate ids {_sample(dup)}")
    bad_ids = [i for i in ids if not (isinstance(i, str) and CITY_ID.match(i))]
    if bad_ids:
        r.fail(f"cities.json: ids not '<2-digit province code>-<slug>': {_sample(bad_ids)}")
    for c in cities:
        what = f"cities.json {c.get('id') if isinstance(c, dict) else c!r}"
        if not need_keys(r, what, c, ["id", "name", "full", "seat", "states", "cell", "x", "y", *PROFILE_COUNTS, *PROFILE_SHARES]):
            continue
        problems = _check_profile(r, what, c, area=False)
        if not (isinstance(c["states"], list) and len(c["states"]) == 1 and c["states"][0] in state_abbrs):
            problems.append(f"states={c['states']!r}")
        if ctx and not (is_int(c["cell"]) and 0 <= c["cell"] < ctx["n"] and ctx["owner"] and ctx["owner"][c["cell"]] >= 0):
            problems.append(f"cell {c['cell']!r} is not a Dominican land hex")
        elif ctx and ctx["owner"]:
            prov = ctx["states"][ctx["owner"][c["cell"]]].get("abbr")
            if c["states"] != [prov]:
                problems.append(f"cell {c['cell']} is in province {prov}, not {c['states']}")
            for f in c.get("footprint") or []:
                if not (is_int(f) and 0 <= f < ctx["n"] and ctx["owner"][f] >= 0 and ctx["states"][ctx["owner"][f]].get("abbr") == prov):
                    problems.append(f"footprint cell {f!r} is outside the city's province")
                    break
        unknown_peers = [x for x in c.get("peers") or [] if x not in ids]
        if unknown_peers:
            problems.append(f"unknown peers {unknown_peers}")
        if problems:
            r.fail(f"{what}: {_sample(problems)}")
    capitals = [c.get("name") for c in cities if isinstance(c, dict) and c.get("capital")]
    if len(capitals) != 1:
        r.fail(f"cities.json: expected exactly one capital, got {capitals}")
    elif cities and not cities[0].get("capital"):
        r.fail("cities.json: the capital must come first (banners are placed in file order)")
    pops = [c.get("population", 0) for c in cities[1:] if isinstance(c, dict)]
    if any(a < b for a, b in zip(pops, pops[1:])):
        r.fail("cities.json: after the capital, cities must be sorted by population (largest first)")
    if r.count("FAIL") == fails_before:
        r.ok(f"cities.json: {len(cities)} municipalities, capital {capitals[0]}, {sum(c.get('population', 0) for c in cities):,} people")
    _check_ranks(r, "cities.json", [c for c in cities if isinstance(c, dict)], len(cities))


def check_municipalities(r: Report, doc, ctx: dict | None) -> None:
    if not need_keys(r, "municipalities.json", doc, ["rank_keys", "municipalities"]):
        return
    fails_before = r.count("FAIL")
    rows = doc["municipalities"]
    if ctx and [m.get("geoid") for m in rows] != [c.get("geoid") for c in ctx["counties"]]:
        r.fail("municipalities.json: not in the same order as world.json counties")
    for m in rows:
        what = f"municipalities.json {m.get('geoid') if isinstance(m, dict) else m!r}"
        if not need_keys(r, what, m, ["geoid", "name", "state", "includes", "hexes", "land", *PROFILE_COUNTS, *PROFILE_SHARES]):
            continue
        problems = _check_profile(r, what, m, area=True)
        if not (isinstance(m["includes"], list) and m["includes"]):
            problems.append("includes is empty")
        if problems:
            r.fail(f"{what}: {_sample(problems)}")
    included = sum(len(m.get("includes") or []) for m in rows if isinstance(m, dict))
    if included != MUNICIPALITIES:
        r.fail(f"municipalities.json: polygons include {included} census municipalities, expected {MUNICIPALITIES}")
    if r.count("FAIL") == fails_before:
        r.ok(f"municipalities.json: {len(rows)} polygons holding {included} census municipalities")


def check_nation(r: Report, nat, states) -> None:
    if not need_keys(r, "nation.json", nat, ["vintage", "year", "nation"]):
        return
    n = nat["nation"]
    problems = _check_profile(r, "nation.json", n, area=True) if isinstance(n, dict) else ["nation is not an object"]
    if problems:
        r.fail(f"nation.json: {_sample(problems)}")
        return
    if isinstance(states, list):
        total = sum(s.get("population", 0) for s in states if isinstance(s, dict))
        if total != n["population"]:
            r.fail(f"nation.json: population {n['population']:,} != sum of provinces {total:,}")
            return
    r.ok(f"nation.json: {n['population']:,} people, {n.get('provinces')} provinces, {n.get('municipalities')} municipalities ({nat['vintage']})")


def check_lenses(r: Report, doc, ctx: dict | None, source_ids: set | None) -> None:
    if not need_keys(r, "lenses.json", doc, ["vintage", "groups", "lenses"]):
        return
    fails_before = r.count("FAIL")
    groups = {g.get("id") for g in doc["groups"] if isinstance(g, dict) and "name" in g and "name_es" in g}
    if len(groups) != len(doc["groups"]):
        r.fail("lenses.json groups: every group needs id, name and name_es")
    ids = Counter(l.get("id") for l in doc["lenses"] if isinstance(l, dict))
    if any(k > 1 for k in ids.values()):
        r.fail(f"lenses.json: duplicate lens ids {[i for i, k in ids.items() if k > 1]}")
    keys = ["id", "group", "name", "name_es", "icon", "emoji", "unit", "unit_es", "format", "scale", "domain", "ramp",
            "higher_is", "source", "description", "description_es", "values"]
    for lens in doc["lenses"]:
        what = f"lenses.json {lens.get('id') if isinstance(lens, dict) else lens!r}"
        if not need_keys(r, what, lens, keys):
            continue
        if lens["group"] not in groups:
            r.fail(f"{what}: unknown group {lens['group']!r}")
        if lens["format"] not in LENS_FORMATS or lens["scale"] not in LENS_SCALES or lens["higher_is"] not in HIGHER_IS:
            r.fail(f"{what}: format/scale/higher_is must be one of {sorted(LENS_FORMATS)}/{sorted(LENS_SCALES)}/{sorted(HIGHER_IS)}")
        d = lens["domain"]
        if not (isinstance(d, list) and len(d) == 2 and all(is_num(v) for v in d) and d[0] < d[1]) or (lens["scale"] == "log" and d[0] <= 0):
            r.fail(f"{what}: domain must be [lo, hi] with lo < hi (lo > 0 for log): {d!r}")
        if not (isinstance(lens["ramp"], list) and len(lens["ramp"]) >= 2 and all(COLOR.match(str(c)) for c in lens["ramp"])):
            r.fail(f"{what}: ramp must be ≥2 #hex colours")
        if source_ids is not None and lens["source"] not in source_ids:
            r.warn(f"{what}: source {lens['source']!r} is not in sources.json")
        vals = lens["values"]
        if ctx is None:
            continue
        if not isinstance(vals, list) or len(vals) != ctx["n"]:
            r.fail(f"{what}: values must have {ctx['n']} entries, got {len(vals) if isinstance(vals, list) else type(vals).__name__}")
            continue
        bad = [i for i, v in enumerate(vals) if v is not None and not is_num(v)]
        if bad:
            r.fail(f"{what}: {len(bad)} values are neither number nor null (cells {_sample(bad)})")
        if ctx["owner"]:
            off = [i for i, v in enumerate(vals) if v is not None and ctx["owner"][i] < 0]
            if off:
                r.fail(f"{what}: {len(off)} values on cells outside the Dominican Republic (must be null)")
        if lens["format"] == "pct" and any(is_num(v) and not -1e-9 <= v <= 1 + 1e-9 for v in vals):
            r.fail(f"{what}: format pct but some values are outside 0..1 (pct lenses are fractions)")
    if r.count("FAIL") == fails_before:
        r.ok(f"lenses.json: {len(doc['lenses'])} lenses in {len(groups)} groups ({doc['vintage']})")


def check_sources(r: Report, doc) -> set | None:
    if not isinstance(doc, list):
        r.fail("sources.json: expected a list")
        return None
    fails_before = r.count("FAIL")
    keys = ["id", "title", "publisher", "homepage", "license", "description", "description_es", "used_for", "vintage", "files"]
    ids = set()
    for s in doc:
        what = f"sources.json {s.get('id') if isinstance(s, dict) else s!r}"
        if not need_keys(r, what, s, keys):
            continue
        if s["id"] in ids:
            r.fail(f"{what}: duplicate id")
        ids.add(s["id"])
        bad = [f for f in s["files"] if not isinstance(f, dict) or not {"file", "url", "retrieved", "sha256", "bytes"} <= f.keys()]
        if bad:
            r.fail(f"{what}: {len(bad)} file entries lack file/url/retrieved/sha256/bytes")
        if not s["files"]:
            r.warn(f"{what}: no files cited (not fetched yet?)")
    if r.count("FAIL") == fails_before:
        r.ok(f"sources.json: {len(doc)} sources, {sum(len(s['files']) for s in doc if isinstance(s, dict))} files")
    return ids


# ---------------------------------------------------------------- data quality


def _interim(interim_dir: Path, name: str):
    p = interim_dir / f"{name}.json"
    return json.loads(p.read_text()) if p.exists() else None


def quality_density(r: Report, ctx: dict, lenses: dict, samples, total: int) -> None:
    """Density × the hex's land area, summed, against the census total."""
    lens = next((l for l in lenses.get("lenses", []) if isinstance(l, dict) and l.get("id") == "density"), None)
    if not lens or not samples or len(samples) != ctx["n"]:
        r.note("density conservation: density lens or the _world interim samples missing")
        return
    R = ctx["grid"]["radius"]
    hex_area = 1.5 * math.sqrt(3) * R * R
    placed = sum(v * hex_area * sum(1 for k in s if k >= 0) / len(s) for v, s in zip(lens["values"], samples) if is_num(v) and s)
    ratio = placed / total if total else float("nan")
    (r.ok if abs(ratio - 1) < CONSERVATION_TOLERANCE else r.warn)(
        f"density conservation: {placed:,.0f} people on hexes vs {total:,} counted ({ratio:.4f}; tolerance ±{CONSERVATION_TOLERANCE:.1%})")


def quality_cities(r: Report, ctx: dict, cities: list) -> None:
    county = ctx.get("county")
    if isinstance(county, list) and len(county) == ctx["n"]:
        geoids = [c.get("geoid") for c in ctx["counties"]]
        with_hex = {geoids[k] for k in county if is_int(k) and k >= 0}
        off = [c["name"] for c in cities if is_int(c.get("cell")) and 0 <= c["cell"] < ctx["n"] and county[c["cell"]] >= 0
               and geoids[county[c["cell"]]] != c.get("municipality")]
        excused = [n for n in off if next(c for c in cities if c["name"] == n).get("municipality") not in with_hex]
        wrong = [n for n in off if n not in excused]
        if wrong:
            r.warn(f"cities on another municipality's hex: {_sample(wrong)}")
        else:
            r.ok("cities: each on a hex of its own municipality"
                 + (f" (except {_sample(excused)}, whose polygon has no hex of its own)" if excused else ""))
    water = ctx["water"]
    wet = [c["name"] for c in cities if is_int(c.get("cell")) and isinstance(water, list) and water[c["cell"]] != 0]
    shared = [cell for cell, k in Counter(c.get("cell") for c in cities).items() if k > 1]
    if wet:
        r.warn(f"cities on water hexes: {_sample(wet)}")
    if shared:
        r.warn(f"cells holding more than one city: {_sample(shared)}")
    if not wet and not shared:
        r.ok(f"cities: all {len(cities)} on their own land hex")


def quality_rivers(r: Report, ctx: dict) -> None:
    W, H = ctx["width"], ctx["height"]
    if not (is_num(W) and is_num(H)):
        return
    outside_all, stray = [], 0
    for rv in ctx["rivers"]:
        pts = rv.get("pts") if isinstance(rv, dict) else None
        if not isinstance(pts, list):
            continue
        inside = [0 <= pts[j] <= W and 0 <= pts[j + 1] <= H for j in range(0, len(pts) - 1, 2)]
        if not any(inside):
            outside_all.append(rv.get("name"))
        stray += inside.count(False)
    if outside_all:
        r.warn(f"rivers entirely outside the map: {len(outside_all)} ({_sample(outside_all)})")
    elif stray:
        r.warn(f"rivers: {stray} vertices outside the map (contract says clipped)")
    else:
        r.ok(f"rivers: all {len(ctx['rivers'])} inside the map")


def quality_islands(r: Report, ctx: dict) -> None:
    """Each island in ISLANDS is a land mass of its own on the hex map, all of it in its province."""
    owner, proj_d, states = ctx["owner"], ctx.get("projection"), ctx["states"]
    if not owner or not isinstance(proj_d, dict):
        return
    try:
        proj = MapProjection(**proj_d)
    except TypeError:
        return
    g = ctx["grid"]
    grid = HexGrid(g["radius"], g["cols"], g["rows"])
    names = [s.get("name") for s in states]
    good, bad = [], []
    for island, (lon, lat, province) in ISLANDS.items():
        start = grid.cell_at(*proj(lon, lat))
        if start < 0 or owner[start] < 0:
            bad.append(f"{island} has no land hex at {lon}, {lat}")
            continue
        seen, todo = {start}, [start]
        while todo:
            for j in grid.neighbours(todo.pop()):
                if j not in seen and owner[j] >= 0:
                    seen.add(j)
                    todo.append(j)
        others = sorted({names[owner[i]] for i in seen} - {province})
        if others:
            bad.append(f"{island} is joined to {_sample(others, 3)}" + (" (the mainland)" if len(others) > 3 else ""))
        else:
            good.append(f"{island} ({len(seen)} hexes)")
    if bad:
        r.fail(f"islands: {'; '.join(bad)}")
    else:
        r.ok(f"islands: {', '.join(good)} on their own")


def quality_lens_nulls(r: Report, ctx: dict, lenses: dict) -> None:
    if not ctx["owner"]:
        return
    land = [i for i, o in enumerate(ctx["owner"]) if o >= 0]
    for lens in lenses.get("lenses", []):
        vals = lens.get("values") if isinstance(lens, dict) else None
        if not isinstance(vals, list) or len(vals) != ctx["n"] or not land:
            continue
        share = sum(1 for i in land if vals[i] is None) / len(land)
        (r.warn if share > LENS_NULL_WARN else r.ok)(
            f"lens {lens.get('id')}: {share:.1%} of {len(land)} land cells are null (warn above {LENS_NULL_WARN:.0%})")


# ---------------------------------------------------------------- entry point


def _load(r: Report, web_dir: Path, name: str, required: bool):
    p = web_dir / name
    if not p.exists():
        (r.fail if required else r.note)(f"{name}: missing" + ("" if required else " (optional, skipped)"))
        return None
    try:
        return json.loads(p.read_text())
    except ValueError as exc:
        r.fail(f"{name}: invalid JSON ({exc})")
        return None


LEVELS = ("PASS", "NOTE", "WARN", "FAIL")


def builder_checks() -> list[tuple[str, object]]:
    """(builder module name, check function) for every pipeline/build module that defines check(web_dir)."""
    import importlib
    import pkgutil

    from . import build as build_pkg

    out = []
    for m in sorted(pkgutil.iter_modules(build_pkg.__path__), key=lambda m: m.name):
        mod = importlib.import_module(f"{build_pkg.__name__}.{m.name}")
        fn = getattr(mod, "check", None)
        if callable(fn):
            out.append((m.name, fn))
    return out


def run_builder_checks(r: Report, web_dir: Path, checks=None) -> None:
    """Run each builder's check(web_dir) and add its lines to the report (prefixed with the builder name)."""
    checks = builder_checks() if checks is None else checks
    if not checks:
        return
    r.section("builder checks")
    for name, fn in checks:
        try:
            lines = fn(web_dir) or []
        except Exception as exc:  # a broken check must not hide the rest of the report
            r.fail(f"{name}: check() raised {type(exc).__name__}: {exc}")
            continue
        for item in lines:
            try:
                level, msg = item
            except (TypeError, ValueError):
                r.fail(f"{name}: check() returned {item!r}, expected (level, message)")
                continue
            level = str(level).upper()
            if level not in LEVELS:
                r.fail(f"{name}: unknown level {level!r} for: {msg}")
                continue
            r._add(level, f"{name}: {msg}")


def run(web_dir: Path = WEB_DATA, interim_dir: Path = INTERIM, quiet: bool = False, builder_checks_=None) -> Report:
    """Run every check and return the report.

    builder_checks_: None = discover the builder check() functions (part 3); a list of (name, fn) to run those
    instead; [] to skip part 3.
    """
    r = Report(quiet)
    r.section("contracts (docs/DATA_CONTRACTS.md)")
    docs = {name: _load(r, web_dir, name, True) for name in REQUIRED}
    ctx = check_world(r, docs["world.json"]) if docs["world.json"] is not None else None
    source_ids = check_sources(r, docs["sources.json"]) if docs["sources.json"] is not None else None
    if docs["nation.json"] is not None:
        check_nation(r, docs["nation.json"], docs["states.json"])
    if docs["states.json"] is not None:
        check_states(r, docs["states.json"], ctx)
    abbrs = {s.get("abbr") for s in (ctx or {}).get("states", [])}
    if docs["cities.json"] is not None:
        check_cities(r, docs["cities.json"], ctx, abbrs)
    if docs["municipalities.json"] is not None:
        check_municipalities(r, docs["municipalities.json"], ctx)
    if docs["lenses.json"] is not None:
        check_lenses(r, docs["lenses.json"], ctx, source_ids)

    r.section("data quality")
    if ctx is None:
        r.note("world.json unusable; skipping the data-quality report")
        run_builder_checks(r, web_dir, builder_checks_)
        return r
    wi = _interim(interim_dir, "_world")
    samples = (wi.get("data") or {}).get("county_samples") if wi else None
    total = (docs["nation.json"] or {}).get("nation", {}).get("population", 0)
    if isinstance(docs["lenses.json"], dict):
        quality_density(r, ctx, docs["lenses.json"], samples, total)
        quality_lens_nulls(r, ctx, docs["lenses.json"])
    if isinstance(docs["cities.json"], list):
        quality_cities(r, ctx, [c for c in docs["cities.json"] if isinstance(c, dict)])
    quality_rivers(r, ctx)
    quality_islands(r, ctx)
    run_builder_checks(r, web_dir, builder_checks_)
    return r


def main(web_dir: Path = WEB_DATA, interim_dir: Path = INTERIM) -> int:
    r = run(web_dir, interim_dir)
    print(f"\ncheck: {r.count('PASS')} pass, {r.count('WARN')} warn, {r.count('FAIL')} fail")
    return 1 if r.failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
