"""Lenses = per-hex map overlays built from municipal census figures, land cover and elevation.

Each Dominican hex is sampled at 7 points (see world.py). A municipality's people are spread over the hexes in
proportion to how many of its sample points fall in each hex, in two parts: its rural residents by area, and its
urban residents by area weighted by each hex's built-up share (WorldCover), so towns are denser than the farmland
around them. Every person is counted once. Density = people ÷ the hex's land area; every other census lens is the
mean of the municipalities in the hex, weighted by those people.

Text fields come in English (`name`, `unit`, `description`) and Spanish (`name_es`, `unit_es`, `description_es`).
"""

from __future__ import annotations

import math
from collections import Counter

from ..core.hexgrid import HexGrid
from ..core.store import load_interim, load_interim_payload, write_web
from .dr import municipal_counts, share

REQUIRES = ["_world", "one_boundaries", "one_census"]
PRODUCES = ["lenses.json"]

GROUPS = [
    {"id": "people", "name": "People", "name_es": "Población"},
    {"id": "knowledge", "name": "Knowledge", "name_es": "Conocimiento"},
    {"id": "life", "name": "Daily life", "name_es": "Vida diaria"},
    {"id": "land", "name": "Land", "name_es": "Tierra"},
]


def nice(v: float, up: bool) -> float:
    """v rounded outward (up or down) to 2 significant digits."""
    if v == 0:
        return 0
    mag = 10 ** (math.floor(math.log10(abs(v))) - 1)
    return round((math.ceil if up else math.floor)(v / mag) * mag, 10)


def percentile_domain(values: list, log: bool) -> list[float] | None:
    """[2nd, 98th] percentile of the non-null hex values, rounded outward; positive values only on a log scale."""
    vals = sorted(v for v in values if v is not None and (v > 0 or not log))
    if not vals:
        return None
    lo, hi = vals[int(0.02 * (len(vals) - 1))], vals[int(0.98 * (len(vals) - 1))]
    lo, hi = nice(lo, False), nice(hi, True)
    return [lo, hi] if hi > lo else [lo, nice(vals[-1], True)]


DOMAIN_NOTE = " Colours span the 2nd–98th percentile of hexes; values beyond are drawn at the end colours."
DOMAIN_NOTE_ES = " Los colores abarcan del percentil 2 al 98 de los hexágonos; los valores fuera de ese rango se pintan con los colores de los extremos."
CENSUS = "ONE, X Censo Nacional de Población y Vivienda 2022"

# Municipal lenses: id → (value from summed census counts, metadata).
MUNICIPAL_LENSES = {
    "urban": (
        lambda r: share(r["urban"], r["urban"] + r["rural"]),
        {
            "group": "people", "name": "Urban", "name_es": "Urbana", "icon": "l-developed", "emoji": "🏙️",
            "unit": "share of residents in urban zones", "unit_es": "residentes en zona urbana",
            "higher_is": "neutral", "ramp": ["#121218", "#2c2c3c", "#4b4b66", "#727294", "#a3a3c2", "#e2e2f0"],
            "description": f"Share of residents living in zones the census classes as urban ({CENSUS}, Volume III, table 2).",
            "description_es": f"Proporción de residentes que viven en zonas que el censo clasifica como urbanas ({CENSUS}, volumen III, cuadro 2).",
        },
    ),
    "internet": (
        lambda r: share(r["internet_yes"], r["internet_yes"] + r["internet_no"]),
        {
            "group": "knowledge", "name": "Internet", "name_es": "Internet", "icon": "l-broadband", "emoji": "📡",
            "unit": "people 5+ who used the internet in the last 3 months", "unit_es": "personas de 5+ años que usaron internet en los últimos 3 meses",
            "higher_is": "good", "ramp": ["#1a0a2e", "#3f1d6b", "#6a3fa0", "#9a72c9", "#c9a9e6", "#f3e8ff"],
            "description": f"Share of people aged 5 and over who used the internet in the three months before the census, among those who answered yes or no ({CENSUS}, Volume IV, table 4).",
            "description_es": f"Proporción de personas de 5 años o más que usaron internet en los tres meses anteriores al censo, entre quienes respondieron sí o no ({CENSUS}, volumen IV, cuadro 4).",
        },
    ),
    "university": (
        lambda r: share(r["university"], r["pop3"]),
        {
            "group": "knowledge", "name": "University", "name_es": "Universitarios", "icon": "l-degrees", "emoji": "🎓",
            "unit": "people 3+ whose schooling reached university", "unit_es": "personas de 3+ años con nivel universitario",
            "higher_is": "good", "ramp": ["#08203e", "#0f4c81", "#2a7fc1", "#5fa8e0", "#a6d1f2", "#eaf5ff"],
            "description": f"Share of people aged 3 and over whose highest level of schooling (attending or attended) is university or higher education ({CENSUS}, Volume IV, table 1). Children count in the denominator, so places with more children score lower.",
            "description_es": f"Proporción de personas de 3 años o más cuyo nivel de instrucción más alto (en curso o alcanzado) es universitario o superior ({CENSUS}, volumen IV, cuadro 1). Los niños cuentan en el denominador, así que los lugares con más niños salen más bajos.",
        },
    ),
    "no_schooling": (
        lambda r: share(r["no_schooling"], r["pop3"]),
        {
            "group": "knowledge", "name": "No schooling", "name_es": "Sin instrucción", "icon": "l-poverty", "emoji": "✏️",
            "unit": "people 3+ with no schooling", "unit_es": "personas de 3+ años sin ningún nivel de instrucción",
            "higher_is": "bad", "ramp": ["#03051a", "#4c1d4b", "#a11a5b", "#e83f3f", "#f69c73", "#faebdd"],
            "description": f"Share of people aged 3 and over who have never attended school, including pre-school ({CENSUS}, Volume IV, table 1). Children aged 3 to 5 who have not started yet are counted here too.",
            "description_es": f"Proporción de personas de 3 años o más que nunca han asistido a la escuela, incluido el preescolar ({CENSUS}, volumen IV, cuadro 1). Los niños de 3 a 5 años que aún no empiezan también cuentan aquí.",
        },
    ),
    "piped_water": (
        lambda r: share(r["piped_inside"], r["households"]),
        {
            "group": "life", "name": "Piped water", "name_es": "Agua del acueducto", "icon": "l-home", "emoji": "🚰",
            "unit": "households with mains water inside the home", "unit_es": "hogares con agua del acueducto dentro de la vivienda",
            "higher_is": "good", "ramp": ["#0b2a2e", "#165a5c", "#2f8f83", "#7cc29a", "#d4ecb0", "#ffffe0"],
            "description": f"Share of households whose water for domestic use comes from the public mains, piped inside the home ({CENSUS}, Volume II, table 14). Mains water in the yard, standpipes, wells, rain and trucks count as not.",
            "description_es": f"Proporción de hogares cuya agua de uso doméstico viene del acueducto, dentro de la vivienda ({CENSUS}, volumen II, cuadro 14). El acueducto en el patio, las llaves públicas, los pozos, la lluvia y los camiones cuentan como no.",
        },
    ),
}

# Land lenses from the world builder's per-hex land-cover shares (WorldCover), 0..100 → 0..1.
LAND_LENSES = {
    "forest": (["forest"], {
        "name": "Forest", "name_es": "Bosque", "icon": "l-forest", "emoji": "🌳",
        "ramp": ["#0b1f0f", "#14401c", "#1f6b2b", "#3a9443", "#7fc07a", "#d5efcd"],
        "description": "Share of the hex's land with tree cover (ESA WorldCover 2021).",
        "description_es": "Proporción de la tierra del hexágono con cobertura arbórea (ESA WorldCover 2021).",
    }),
    "farmland": (["crop", "grass"], {
        "name": "Crops & pasture", "name_es": "Cultivos y pastos", "icon": "l-farmland", "emoji": "🌾",
        "ramp": ["#141d05", "#2f4510", "#557019", "#84a02a", "#b8cf55", "#eef7b8"],
        "description": "Share of the hex's land in cropland or grassland (ESA WorldCover 2021). Most Dominican grassland is cattle pasture; natural savanna on the high mountains counts too.",
        "description_es": "Proporción de la tierra del hexágono en cultivos o pastizales (ESA WorldCover 2021). La mayoría de los pastizales dominicanos son pastos para ganado; las sabanas de altura también cuentan.",
    }),
    "developed": (["developed"], {
        "name": "Built-up", "name_es": "Construido", "icon": "l-developed", "emoji": "🏘️",
        "ramp": ["#121218", "#2c2c3c", "#4b4b66", "#727294", "#a3a3c2", "#e2e2f0"],
        "description": "Share of the hex's land covered by buildings, roads and other built-up surfaces (ESA WorldCover 2021).",
        "description_es": "Proporción de la tierra del hexágono cubierta por edificios, calles y otras superficies construidas (ESA WorldCover 2021).",
    }),
}


def build() -> None:
    world = load_interim("_world")
    census_payload = load_interim_payload("one_census")
    muni = municipal_counts(census_payload["data"], load_interim("one_boundaries"), world["counties"])
    grid = HexGrid(**world["grid"])
    owner, samples, pct, cover = world["owner"], world["county_samples"], world["pct"], world["cover"]
    hex_area = 1.5 * math.sqrt(3) * grid.radius**2

    # How much of each municipality each hex holds (sample hits), and that weighted by built-up share.
    hits = [Counter(k for k in s if k >= 0) for s in samples]
    total_hits = Counter()
    total_built = Counter()
    for i, h in enumerate(hits):
        for k, n in h.items():
            total_hits[k] += n
            total_built[k] += n * pct["developed"][i]
    unsampled = [m["name"] for k, m in enumerate(muni) if not total_hits[k]]
    if unsampled:
        raise ValueError(f"municipalities without a sample point: {unsampled}")

    people = [None] * grid.size
    weights: list[list[tuple[int, float]]] = [[] for _ in range(grid.size)]
    density = [None] * grid.size
    for i, h in enumerate(hits):
        if not h:
            continue
        parts = []
        for k, n in h.items():
            m = muni[k]
            # The urban/rural table (Volume III) counts a few more people than the population table; its urban
            # share is applied to the official population.
            u = m["population"] * m["urban"] / (m["urban"] + m["rural"])
            rural = (m["population"] - u) * n / total_hits[k]
            urban = u * (n * pct["developed"][i] / total_built[k] if total_built[k] else n / total_hits[k])
            parts.append((k, rural + urban))
        weights[i] = parts
        people[i] = sum(p for _, p in parts)
        land_share = sum(h.values()) / len(samples[i])
        density[i] = round(people[i] / (hex_area * land_share), 2)

    total = sum(m["population"] for m in muni)
    placed = sum(p for p in people if p)
    print(f"    population on hexes {placed:,.0f} of {total:,} ({placed / total:.4%})")

    lenses = [{
        "id": "density", "group": "people", "name": "Population", "name_es": "Población", "icon": "l-people", "emoji": "👥",
        "unit": "people / km²", "unit_es": "habitantes / km²", "format": "int", "scale": "log",
        "ramp": ["#1b1035", "#4b2377", "#9a3b8a", "#e0645e", "#f9b24a", "#fff3a8"], "higher_is": "neutral",
        "source": "one_census",
        "description": "Residents per km² of land. Each municipality's rural residents are spread over its hexes by "
        "area, and its urban residents by area weighted by each hex's built-up share (ESA WorldCover), so towns stand "
        f"out from the farmland around them ({CENSUS}).",
        "description_es": "Residentes por km² de tierra. Los residentes rurales de cada municipio se reparten entre sus "
        "hexágonos según el área, y los urbanos según el área ponderada por lo construido en cada hexágono (ESA "
        f"WorldCover), así que los pueblos destacan sobre el campo que los rodea ({CENSUS}).",
        "values": density,
    }]
    for lid, (fn, meta) in MUNICIPAL_LENSES.items():
        mvals = [fn(m) for m in muni]
        values = [None] * grid.size
        for i, parts in enumerate(weights):
            vals = [(mvals[k], p) for k, p in parts if mvals[k] is not None]
            wsum = sum(p for _, p in vals)
            if wsum:
                values[i] = round(sum(v * p for v, p in vals) / wsum, 4)
        lenses.append({"id": lid, **meta, "format": "pct", "scale": "linear", "source": "one_census", "values": values})

    for lid, (keys, meta) in LAND_LENSES.items():
        values = [round(sum(pct[k][i] for k in keys) / 100, 2) if owner[i] >= 0 and cover[i] else None
                  for i in range(grid.size)]
        lenses.append({"id": lid, "group": "land", **meta, "unit": "share of land", "unit_es": "de la tierra",
                       "format": "pct", "scale": "linear", "higher_is": "neutral", "source": "worldcover",
                       "values": values})

    for lens in lenses:
        lens["domain"] = percentile_domain(lens["values"], lens["scale"] == "log")
        lens["description"] += DOMAIN_NOTE
        lens["description_es"] += DOMAIN_NOTE_ES

    groups = [g for g in GROUPS if any(l["group"] == g["id"] for l in lenses)]
    write_web("lenses.json", {"vintage": census_payload["vintage"], "groups": groups, "lenses": lenses})
