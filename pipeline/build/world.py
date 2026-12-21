"""The map itself: hex grid, land/water, relief, land cover, provinces, municipalities, rivers.

Also saves interim "_world" (grid + projection + per-cell province/municipality/water/cover)
so the other builders can drop their data onto the same hexes.

Names: the data contract (and the browser code) calls provinces "states" and municipalities "counties".
Every table row carries `name`/`rule` in English and `name_es`/`rule_es` in Spanish.
"""

from __future__ import annotations

import math
from collections import Counter

from ..core.geo import MapProjection, Shape, ShapeIndex
from ..core.hexgrid import SQRT3, HexGrid
from ..core.store import load_interim, save_interim, write_web

REQUIRES = ["one_boundaries", "natural_earth", "etopo", "worldcover", "osm_rivers"]
PRODUCES = ["_world", "world.json"]

HEX_RADIUS_KM = 3.0
MARGIN_KM = 30.0

# Cell owner codes (besides province index >= 0)
WATER, FOREIGN = -1, -2

# --- tables (written to world.json so the frontend and Almanac read one definition) ---------

LAND, OCEAN, COAST, LAKE = range(4)
TIDAL_SEA_SHARE = 0.5  # share of ETOPO samples below 0 m that keeps a sea-centred hex as water
COAST_DEPTH_M = -200
WATER_TABLE = [
    {"id": LAND, "name": "Land", "name_es": "Tierra",
     "rule": "At least 4 of the hex's 7 sample points (centre + 6) fall inside ONE's province outlines or Natural "
             "Earth's Haiti, unless the centre is sea and most of its ETOPO samples are below sea level.",
     "rule_es": "Al menos 4 de los 7 puntos de muestra del hexágono (centro + 6) caen dentro de los límites "
                "provinciales de la ONE o del Haití de Natural Earth, salvo que el centro sea mar y la mayoría de sus "
                "muestras de ETOPO estén bajo el nivel del mar."},
    {"id": OCEAN, "name": "Ocean", "name_es": "Mar abierto", "color": "#1b4266",
     "rule": "Sea deeper than 200 m and not next to land.", "rule_es": "Mar de más de 200 m de profundidad y sin tierra al lado."},
    {"id": COAST, "name": "Coast", "name_es": "Costa", "color": "#2d6d97",
     "rule": "Sea next to a land hex, or shallower than 200 m.", "rule_es": "Mar junto a tierra, o de menos de 200 m de profundidad."},
    {"id": LAKE, "name": "Lake", "name_es": "Lago", "color": "#3a80b0",
     "rule": "Water hex with Natural Earth lake points (Lago Enriquillo, Étang Saumâtre).",
     "rule_es": "Hexágono de agua con puntos de lago de Natural Earth (lago Enriquillo, Étang Saumâtre)."},
]

# Sea channels narrower than a hex, as a point in the channel (lon, lat). The hex over each is made sea, or the
# island beyond would read as part of the mainland. The Canal de Catuano (1-2 km of mangrove and shallows) parts
# Isla Saona, which ONE counts in La Romana, from Punta Catuano in La Altagracia.
CHANNELS = {"Canal de Catuano": (-68.72, 18.215)}

WATER_NOTE = (
    "ONE's province outlines and Natural Earth's Haiti don't meet exactly along the border. A sea hex whose ETOPO mean "
    "is above sea level becomes land when at least 4 of its 6 neighbours are land, or when it touches both Dominican "
    "and Haitian land; it takes the neighbours' majority owner. The hex over the Canal de Catuano is made sea, so "
    "Isla Saona stays an island. A sea hex's elevation is the mean of its ETOPO samples below sea level (its depth)."
)
WATER_NOTE_ES = (
    "Los límites provinciales de la ONE y el Haití de Natural Earth no coinciden exactamente en la frontera. Un "
    "hexágono de mar cuya media de ETOPO está sobre el nivel del mar pasa a ser tierra si al menos 4 de sus 6 vecinos "
    "son tierra, o si toca tierra dominicana y haitiana a la vez; toma el dueño mayoritario de sus vecinos. El "
    "hexágono sobre el canal de Catuano pasa a ser mar, para que la isla Saona siga siendo una isla. La elevación de "
    "un hexágono de mar es la media de sus muestras de ETOPO bajo el nivel del mar (su profundidad)."
)

FLAT, HILLS, MOUNTAINS, PEAKS = range(4)
LAND_MIN_ALT_M = -60  # ETOPO samples below this inside a land hex are sea floor (Enriquillo's shore is at about -40 m)
HILLS_SD, MOUNTAINS_SD, MOUNTAINS_MEAN, PEAKS_MEAN = 70, 190, 1500, 2300
RELIEF_TABLE = [
    {"id": FLAT, "name": "Flat", "name_es": "Llano",
     "rule": f"Elevation standard deviation around the hex under {HILLS_SD} m.",
     "rule_es": f"Desviación estándar de la elevación alrededor del hexágono menor de {HILLS_SD} m."},
    {"id": HILLS, "name": "Hills", "name_es": "Lomas",
     "rule": f"Elevation standard deviation ≥ {HILLS_SD} m.", "rule_es": f"Desviación estándar ≥ {HILLS_SD} m."},
    {"id": MOUNTAINS, "name": "Mountains", "name_es": "Montañas",
     "rule": f"Elevation standard deviation ≥ {MOUNTAINS_SD} m, or mean elevation ≥ {MOUNTAINS_MEAN:,} m.",
     "rule_es": f"Desviación estándar ≥ {MOUNTAINS_SD} m, o elevación media ≥ {MOUNTAINS_MEAN} m."},
    {"id": PEAKS, "name": "Peaks", "name_es": "Cumbres",
     "rule": f"Mean elevation ≥ {PEAKS_MEAN:,} m (the high Cordillera Central around Pico Duarte).",
     "rule_es": f"Elevación media ≥ {PEAKS_MEAN} m (la Cordillera Central alta, alrededor del Pico Duarte)."},
]
RELIEF_NOTE = (
    "From ETOPO 2022 samples about 0.9 km apart with altitude ≥ -60 m. The mean is the hex's own (about 28 samples); "
    "the roughness (standard deviation) is measured over the hex and its six neighbours (about 200 samples, a window "
    "some 15 km across), so a 3 km hex on a mountainside reads as mountains rather than as one even slope. Water "
    "hexes are always flat."
)
RELIEF_NOTE_ES = (
    "A partir de muestras de ETOPO 2022 separadas unos 0,9 km, con altitud ≥ -60 m. La media es la del propio "
    "hexágono (unas 28 muestras); la rugosidad (desviación estándar) se mide sobre el hexágono y sus seis vecinos "
    "(unas 200 muestras, una ventana de unos 15 km), para que un hexágono de 3 km en una ladera se lea como montaña y "
    "no como una pendiente pareja. Los hexágonos de agua siempre son llanos."
)

URBAN_MIN_PCT = 30
# id, key, name, name_es, colour, WorldCover codes, rule, rule_es. Ids are fixed by docs/DATA_CONTRACTS.md.
COVER = [
    (2, "forest_evergreen", "Forest", "Bosque", "#2f5a3a", [10],
     "Tree cover (10): broadleaf rainforest, pine in the Cordillera Central, dry forest.",
     "Cobertura arbórea (10): bosque latifoliado, pinares de la Cordillera Central, bosque seco."),
    (4, "scrub", "Scrub", "Matorral", "#c9b07a", [20],
     "Shrubland (20): the dry southwest and the Línea Noroeste.",
     "Matorral (20): el suroeste seco y la Línea Noroeste."),
    (5, "grassland", "Grassland & pasture", "Pastos y sabanas", "#a9b35a", [30],
     "Grassland (30). In the Dominican Republic most of it is cattle pasture.",
     "Pastizales (30). En la República Dominicana son sobre todo pastos para ganado."),
    (7, "cropland", "Cropland", "Cultivos", "#c2b84e", [40],
     "Cropland (40): rice in the Cibao, cane in the east, vegetables and plantains.",
     "Cultivos (40): arroz en el Cibao, caña en el este, víveres y hortalizas."),
    (8, "wetland", "Wetland & mangrove", "Humedales y manglares", "#4f8a6e", [90, 95],
     "Herbaceous wetland (90) and mangroves (95).",
     "Humedales herbáceos (90) y manglares (95)."),
    (9, "urban", "Urban", "Urbano", "#8a8378", [50],
     f"Built-up land (50) is ≥ {URBAN_MIN_PCT}% of the hex's land, whatever else is there.",
     f"Lo construido (50) es ≥ {URBAN_MIN_PCT}% de la tierra del hexágono, haya lo que haya además."),
    (10, "barren", "Barren", "Árido", "#bfae95", [60],
     "Bare or sparsely vegetated land (60): rock, sand, salt flats.",
     "Suelo desnudo o con poca vegetación (60): roca, arena, salinas."),
]
COVER_NOTE = (
    "From ESA WorldCover 2021, read at about 150 m and sampled on a 0.5 km lattice inside each hex (about 90 points). "
    "Water and no-data pixels are ignored; shares are of the remaining land points, rounded to whole percent, and the "
    "urban threshold is applied to the rounded built-up share. WorldCover has no separate pasture class: pasture is "
    "counted as grassland, and some cane and other crops are too. Haitian hexes have cover 0 (none)."
)
COVER_NOTE_ES = (
    "A partir de ESA WorldCover 2021, leído a unos 150 m y muestreado en una retícula de 0,5 km dentro de cada "
    "hexágono (unos 90 puntos). Se ignoran los píxeles de agua y sin datos; las proporciones son sobre los puntos de "
    "tierra restantes, redondeadas a porcentajes enteros, y el umbral urbano se aplica a la proporción construida "
    "redondeada. WorldCover no separa los pastos: cuentan como pastizal, igual que parte de la caña y otros cultivos. "
    "Los hexágonos haitianos tienen cobertura 0 (ninguna)."
)
GROUPS = {"forest": (10,), "scrub": (20,), "grassland": (30,), "cropland": (40,), "wetland": (90, 95), "barren": (60,)}
GROUP_ID = {"forest": 2, "scrub": 4, "grassland": 5, "cropland": 7, "wetland": 8, "barren": 10}
URBAN_ID = 9
PCT = {"forest": (10,), "crop": (40,), "pasture": (), "grass": (30,), "shrub": (20,), "wetland": (90, 95), "developed": (50,)}
COVER_STEP_KM = 0.5
NOT_LAND = (0, 80)  # no data, permanent water


def classify_relief(mean: float, std: float) -> int:
    if mean >= PEAKS_MEAN:
        return PEAKS
    if std >= MOUNTAINS_SD or mean >= MOUNTAINS_MEAN:
        return MOUNTAINS
    if std >= HILLS_SD:
        return HILLS
    return FLAT


def dominant_cover(counts: Counter, land: int) -> int:
    """Cover id for a hex from its WorldCover class counts (land = points that are not water or no-data)."""
    if not land:
        return 0
    if round(100 * counts[50] / land) >= URBAN_MIN_PCT:  # same rounding as pct.developed
        return URBAN_ID
    best, best_n = None, 0
    for g, codes in GROUPS.items():  # dict order breaks ties
        n = sum(counts[c] for c in codes)
        if n > best_n:
            best, best_n = g, n
    return GROUP_ID[best] if best else 0


def simplify(points: list[tuple[float, float]], min_km: float) -> list[tuple[float, float]]:
    out = [points[0]]
    for p in points[1:-1]:
        if math.dist(p, out[-1]) >= min_km:
            out.append(p)
    out.append(points[-1])
    return out


def clip_segment(p, q, w, h):
    """Liang–Barsky: the part of segment p→q inside [0,w]×[0,h], or None."""
    (x0, y0), (x1, y1) = p, q
    dx, dy = x1 - x0, y1 - y0
    t0, t1 = 0.0, 1.0
    for pk, qk in ((-dx, x0), (dx, w - x0), (-dy, y0), (dy, h - y0)):
        if pk == 0:
            if qk < 0:
                return None
            continue
        t = qk / pk
        if pk < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 > t1:
            return None
    return (x0 + t0 * dx, y0 + t0 * dy), (x0 + t1 * dx, y0 + t1 * dy)


def clip_polyline(pts, w, h) -> list[list[tuple[float, float]]]:
    """Split a polyline into the pieces that lie inside the map rectangle."""
    pieces, cur = [], []
    for p, q in zip(pts, pts[1:]):
        seg = clip_segment(p, q, w, h)
        if seg is None:
            if len(cur) >= 2:
                pieces.append(cur)
            cur = []
            continue
        a, b = seg
        if cur and math.dist(cur[-1], a) < 1e-9:
            cur.append(b)
        else:
            if len(cur) >= 2:
                pieces.append(cur)
            cur = [a, b]
        if b != q:  # left the map inside this segment
            pieces.append(cur)
            cur = []
    if len(cur) >= 2:
        pieces.append(cur)
    return pieces


def land_runs(pts, is_land, step: float = 0.5) -> list[list[tuple[float, float]]]:
    """Split a projected polyline (densified every `step` km) into the runs whose points satisfy is_land."""
    runs, cur = [], []
    for k, (p, q) in enumerate(zip(pts, pts[1:])):
        n = max(1, math.ceil(math.dist(p, q) / step))
        for j in range(0 if k == 0 else 1, n + 1):
            t = j / n
            pt = (p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1]))
            if is_land(pt):
                cur.append(pt)
            else:
                if len(cur) >= 2:
                    runs.append(cur)
                cur = []
    if len(cur) >= 2:
        runs.append(cur)
    return runs


def join_lines(lines: list[list[tuple[float, float]]], tol: float = 0.2) -> list[list[tuple[float, float]]]:
    """Greedily join polylines whose ends meet (within `tol` km), reversing pieces as needed."""
    lines = [list(l) for l in lines]
    joined = True
    while joined:
        joined = False
        ends = {}
        for a, la in enumerate(lines):
            if la:
                for p in (la[0], la[-1]):
                    ends.setdefault((round(p[0] / tol), round(p[1] / tol)), []).append(a)
        for a in range(len(lines)):
            la = lines[a]
            if not la:
                continue
            cands = set()
            for p in (la[0], la[-1]):
                kx, ky = round(p[0] / tol), round(p[1] / tol)
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        cands.update(ends.get((kx + dx, ky + dy), ()))
            for b in sorted(cands):
                lb = lines[b]
                if a == b or not lb or not lines[a]:
                    continue
                la = lines[a]
                for la2, lb2 in ((la, lb), (la, lb[::-1]), (la[::-1], lb), (la[::-1], lb[::-1])):
                    if math.dist(la2[-1], lb2[0]) <= tol:
                        lines[a] = la2 + lb2[1:]
                        lines[b] = []
                        joined = True
                        break
        lines = [l for l in lines if l]
    return lines


def hex_lattice(radius: float, step: float) -> list[tuple[float, float]]:
    """Offsets of a square lattice (spacing `step`) that fall inside a pointy-top hex."""
    half_w = SQRT3 / 2 * radius
    n = int(radius // step) + 1
    out = []
    for iy in range(-n, n + 1):
        for ix in range(-n, n + 1):
            x, y = (ix + 0.5) * step, (iy + 0.5) * step
            if abs(x) <= half_w and abs(y) <= radius - abs(x) / SQRT3:
                out.append((x, y))
    return out


def majority(values: list, centre) -> object:
    """Most common value; ties go to `centre` if it is among the tied, else to the first seen."""
    counts = Counter(values)
    top = max(counts.values())
    tied = [v for v in counts if counts[v] == top]
    return centre if centre in tied else tied[0]


def build() -> None:
    bounds = load_interim("one_boundaries")
    ne = load_interim("natural_earth")
    etopo = load_interim("etopo")
    wc = load_interim("worldcover")
    osm = load_interim("osm_rivers")

    states = sorted(bounds["states"], key=lambda s: s["name"])
    counties = sorted(bounds["counties"], key=lambda c: c["geoid"])
    foreign = [c for c in ne["countries"] if c["name"] == "Haiti"]

    # Projection: fit the country with a margin.
    probe = MapProjection(0, 0, 0)
    xs, ys = [], []
    for s in states:
        for ring in s["rings"]:
            for lon, lat in ring:
                x, y = probe.albers(lon, lat)
                xs.append(x)
                ys.append(y)
    proj = MapProjection(min(xs), max(ys), MARGIN_KM)
    width = max(xs) - min(xs) + 2 * MARGIN_KM
    height = max(ys) - min(ys) + 2 * MARGIN_KM
    grid = HexGrid.covering(width, height, HEX_RADIUS_KM)
    print(f"    grid {grid.cols}×{grid.rows} = {grid.size} hexes of {HEX_RADIUS_KM:g} km; map {width:.0f}×{height:.0f} km")

    def shape(rings):
        return Shape([[proj(lon, lat) for lon, lat in r] for r in rings])

    state_idx = ShapeIndex([shape(s["rings"]) for s in states], cell_km=20)
    county_idx = ShapeIndex([shape(c["rings"]) for c in counties], cell_km=10)
    foreign_idx = ShapeIndex([shape(c["rings"]) for c in foreign], cell_km=20)
    lake_idx = ShapeIndex([shape(l["rings"]) for l in ne["lakes"]], cell_km=10)

    # --- elevation statistics per hex (land samples and all samples) -----------------------------
    stats_all = [[0, 0.0, 0.0] for _ in range(grid.size)]
    stats_land = [[0, 0.0, 0.0] for _ in range(grid.size)]
    peak = [None] * grid.size  # highest land sample (m)
    below_sea = [0] * grid.size  # ETOPO samples below 0 m ...
    below_sum = [0.0] * grid.size  # ... and their altitude sum
    for lat, lon, alt in zip(etopo["lat"], etopo["lon"], etopo["alt"]):
        i = grid.cell_at(*proj(lon, lat))
        if i < 0:
            continue
        if alt < 0:
            below_sea[i] += 1
            below_sum[i] += alt
        for st in (stats_all[i], stats_land[i]) if alt >= LAND_MIN_ALT_M else (stats_all[i],):
            st[0] += 1
            st[1] += alt
            st[2] += alt * alt
        if alt >= LAND_MIN_ALT_M and (peak[i] is None or alt > peak[i]):
            peak[i] = alt

    def sea_share(i):
        return below_sea[i] / stats_all[i][0] if stats_all[i][0] else 0.0

    def mean_std(st):
        n, s1, s2 = st
        if not n:
            return None, None
        m = s1 / n
        return m, math.sqrt(max(0.0, s2 / n - m * m))

    # --- ownership: majority of 7 sample points --------------------------------------------------
    # The centre plus six points 60% of the way to each corner. Each point is lake, a province, Haiti
    # or other water; the majority decides (the centre breaks ties). All seven also give an
    # area-weighted municipality mix for lenses.
    offsets = [(0.0, 0.0)] + [
        (0.6 * HEX_RADIUS_KM * math.cos(math.radians(60 * k - 30)), 0.6 * HEX_RADIUS_KM * math.sin(math.radians(60 * k - 30)))
        for k in range(6)
    ]
    owner = [WATER] * grid.size
    water = [OCEAN] * grid.size
    for i in range(grid.size):
        cx, cy = grid.center(*grid.col_row(i))
        kinds = []
        for dx, dy in offsets:
            x, y = cx + dx, cy + dy
            if lake_idx.locate(x, y) >= 0:
                kinds.append("lake")
            elif (s := state_idx.locate(x, y)) >= 0:
                kinds.append(s)
            elif foreign_idx.locate(x, y) >= 0:
                kinds.append(FOREIGN)
            else:
                kinds.append("sea")
        land = [k for k in kinds if not isinstance(k, str)]
        m_all, _ = mean_std(stats_all[i])
        tidal = kinds[0] == "sea" and m_all is not None and (m_all <= 0 and sea_share(i) >= TIDAL_SEA_SHARE)
        if len(land) * 2 > len(kinds) and not tidal:
            ours = [k for k in land if k >= 0]
            n_foreign = len(land) - len(ours)
            if len(ours) > n_foreign or (len(ours) == n_foreign and kinds[0] != FOREIGN):
                owner[i] = majority(ours, kinds[0])
            else:
                owner[i] = FOREIGN
            water[i] = LAND
        else:
            wet = [k for k in kinds if isinstance(k, str)]
            lakeish = "lake" in wet and majority(wet, kinds[0] if kinds[0] in wet else "lake") == "lake"
            water[i] = LAKE if lakeish else OCEAN

    # Sliver fix along the Haitian border: a sea hex above sea level surrounded by land becomes land.
    slivers = []
    for i in range(grid.size):
        if water[i] != OCEAN:
            continue
        m, _ = mean_std(stats_all[i])
        land_nb = [owner[j] for j in grid.neighbours(i) if water[j] == LAND]
        border = FOREIGN in land_nb and any(o >= 0 for o in land_nb)
        if m is not None and m > 0 and sea_share(i) < TIDAL_SEA_SHARE and (len(land_nb) >= 4 or border):
            slivers.append((i, Counter(land_nb).most_common(1)[0][0]))
    for i, o in slivers:
        owner[i], water[i] = o, LAND
    print(f"    {len(slivers)} sliver water hexes turned into land")

    # Channels narrower than a hex: the hex over them is opened to the sea, so an island isn't joined on.
    for name, (lon, lat) in CHANNELS.items():
        i = grid.cell_at(*proj(lon, lat))
        assert i >= 0 and water[i] == LAND, f"channel {name}: no land hex at {lon}, {lat} (the grid changed?)"
        owner[i], water[i] = WATER, OCEAN  # OCEAN becomes COAST below: it is next to land
        print(f"    {name}: hex {i} opened to the sea")

    # --- municipalities ----------------------------------------------------------------------------
    county = [-1] * grid.size
    county_samples: list[list[int]] = [[] for _ in range(grid.size)]
    for i in range(grid.size):
        if owner[i] >= 0:
            cx, cy = grid.center(*grid.col_row(i))
            county_samples[i] = [county_idx.locate(cx + dx, cy + dy) for dx, dy in offsets]
    borrowed = 0
    for i in range(grid.size):
        smp = county_samples[i]
        if smp and max(smp) < 0:
            nb = [k for j in grid.neighbours(i) if owner[j] == owner[i] for k in county_samples[j] if k >= 0]
            if nb:
                smp[0] = Counter(nb).most_common(1)[0][0]
                borrowed += 1
    county_state = [c["state_fips"] for c in counties]
    off_state = 0
    for i, smp in enumerate(county_samples):
        valid = [k for k in smp if k >= 0]
        if not valid:
            continue
        same = [k for k in valid if county_state[k] == states[owner[i]]["fips"]]
        pool = same or valid
        county[i] = smp[0] if smp[0] in pool else Counter(pool).most_common(1)[0][0]
        off_state += not same
    print(f"    {borrowed} hexes borrowed a neighbour's municipality; {off_state} have none in their own province")

    # --- elevation, water depth classes and relief -------------------------------------------------
    elev = [0] * grid.size
    relief = [FLAT] * grid.size
    elev_max = [0] * grid.size
    no_elev = 0
    for i in range(grid.size):
        if water[i] == LAND:
            m, _ = mean_std(stats_land[i])
            if m is None:
                m, _ = mean_std(stats_all[i])
                m = None if m is None else max(m, 0.0)
            if m is None:
                no_elev += 1
                continue
            # Roughness over the hex and its neighbours (land samples only).
            n = s1 = s2 = 0
            for j in [i, *grid.neighbours(i)]:
                n += stats_land[j][0]
                s1 += stats_land[j][1]
                s2 += stats_land[j][2]
            sd = math.sqrt(max(0.0, s2 / n - (s1 / n) ** 2)) if n else 0.0
            elev[i] = round(m)
            relief[i] = classify_relief(max(m, 0.0), sd)
            elev_max[i] = max(0, round(peak[i])) if peak[i] is not None else max(0, elev[i])
        else:
            m, _ = mean_std(stats_all[i])
            if m is None:
                no_elev += 1
                elev[i] = -4000
            elif water[i] != LAKE and below_sea[i]:
                elev[i] = round(below_sum[i] / below_sea[i])
            else:
                elev[i] = min(round(m), 0)
            if water[i] == OCEAN:
                near_land = any(water[j] == LAND for j in grid.neighbours(i))
                water[i] = COAST if near_land or elev[i] > COAST_DEPTH_M else OCEAN
    land_cells = [i for i in range(grid.size) if owner[i] >= 0]
    rc = Counter(relief[i] for i in land_cells)
    print(f"    {len(land_cells)} Dominican land hexes; relief flat/hills/mountains/peaks = "
          f"{rc[FLAT]}/{rc[HILLS]}/{rc[MOUNTAINS]}/{rc[PEAKS]}; {no_elev} hexes without elevation samples")

    # --- land cover from WorldCover --------------------------------------------------------------
    rows, legend = wc["rows"], wc["legend"]
    west, north, step = wc["west"], wc["north"], wc["step"]
    ncols, nrows = wc["cols"], len(rows)
    lattice = hex_lattice(HEX_RADIUS_KM, COVER_STEP_KM)
    cover = [0] * grid.size
    pct = {k: [0] * grid.size for k in PCT}
    no_cover = 0
    for i in land_cells:
        cx, cy = grid.center(*grid.col_row(i))
        counts: Counter = Counter()
        for ox, oy in lattice:
            lon, lat = proj.inverse(cx + ox, cy + oy)
            c, r = int((lon - west) / step), int((north - lat) / step)
            if 0 <= c < ncols and 0 <= r < nrows:
                counts[rows[r][c]] += 1
        counts = Counter({legend[ch]: n for ch, n in counts.items()})
        land = sum(n for code, n in counts.items() if code not in NOT_LAND)
        cover[i] = dominant_cover(counts, land)
        if not land:
            no_cover += 1
            continue
        for k, codes in PCT.items():
            pct[k][i] = round(100 * sum(counts[c] for c in codes) / land)
    cc = Counter(cover[i] for i in land_cells)
    print(f"    {len(lattice)} land-cover points per hex; {no_cover} hexes without land pixels; cover {dict(cc)}")

    # --- rivers ----------------------------------------------------------------------------------
    def on_land(pt):
        c = grid.cell_at(*pt)
        return c >= 0 and water[c] == LAND

    by_river: dict[tuple, list] = {}
    for r in osm["rivers"]:
        line = [proj(lon, lat) for lon, lat in r["line"]]
        parts = [run for p in clip_polyline(line, width, height) for run in land_runs(p, on_land)]
        by_river.setdefault((r["name"], r["rank"]), []).extend(parts)
    rivers = []
    for (name, rank), parts in by_river.items():
        for piece in join_lines(parts):
            if sum(math.dist(a, b) for a, b in zip(piece, piece[1:])) < 2.0:
                continue
            pts = simplify(piece, 0.8)
            if len(pts) >= 2:
                rivers.append({"name": name, "rank": rank, "pts": [round(v, 2) for p in pts for v in p]})
    print(f"    {len(rivers)} river polylines ({len(by_river)} named rivers)")

    cover_table = [{"id": 0, "key": "none", "name": "None", "name_es": "Ninguna",
                    "rule": "Water, Haiti, or no WorldCover land pixels.", "rule_es": "Agua, Haití, o sin píxeles de tierra en WorldCover."}] + [
        {"id": cid, "key": key, "name": name, "name_es": name_es, "color": color, "worldcover": codes, "rule": rule, "rule_es": rule_es}
        for cid, key, name, name_es, color, codes, rule, rule_es in COVER
    ]
    tables = {
        "water": WATER_TABLE,
        "relief": RELIEF_TABLE,
        "cover": cover_table,
        "notes": {"water": WATER_NOTE, "relief": RELIEF_NOTE, "cover": COVER_NOTE},
        "notes_es": {"water": WATER_NOTE_ES, "relief": RELIEF_NOTE_ES, "cover": COVER_NOTE_ES},
    }
    states_out = [{"fips": s["fips"], "abbr": s["abbr"], "name": s["name"]} for s in states]
    write_web(
        "world.json",
        {
            "version": 2,
            "grid": grid.to_dict(),
            "width": round(width, 1),
            "height": round(height, 1),
            "margin": MARGIN_KM,
            "projection": proj.to_dict(),
            "owner": owner,
            "county": county,
            "elev": elev,
            "elev_max": elev_max,
            "water": water,
            "relief": relief,
            "cover": cover,
            "pct": pct,
            "tables": tables,
            "states": states_out,
            "counties": [{"geoid": c["geoid"], "name": c["name"]} for c in counties],
            "rivers": rivers,
        },
    )
    save_interim(
        "_world",
        {
            "grid": grid.to_dict(),
            "projection": proj.to_dict(),
            "owner": owner,
            "county": county,
            "county_samples": county_samples,
            "states": [s["fips"] for s in states],
            "counties": [c["geoid"] for c in counties],
            "water": water,
            "cover": cover,
            "pct": pct,
        },
    )
