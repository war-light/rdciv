"""Province and municipality outlines: ONE's administrative boundaries, as published by OCHA (COD-AB)."""

import json
import zipfile

from ..core.geo import geojson_rings
from ..core.names import norm, strip_prefix
from ..core.source import Source, SourceInfo

URL = (
    "https://data.humdata.org/dataset/1b26ea94-4d28-4167-9209-4984ab087973/resource/"
    "85463dd1-c39b-411a-892f-792e11eb5acd/download/dom_admin_boundaries.geojson.zip"
)
FILE = "dom_admin_boundaries.geojson.zip"
SIMPLIFY_DEG = 0.0004  # ~45 m: far below a 3 km hex, and it keeps the point-in-polygon tests quick

# ISO 3166-2:DO codes (the same numbers ONE uses) and a short label for provinces too small for their name.
PROVINCES = {
    "distrito nacional": ("01", "DN"), "azua": ("02", "AZ"), "bahoruco": ("03", "BH"), "baoruco": ("03", "BH"),
    "barahona": ("04", "BR"), "dajabon": ("05", "DJ"), "duarte": ("06", "DU"), "elias pina": ("07", "EP"),
    "el seibo": ("08", "SE"), "espaillat": ("09", "ES"), "independencia": ("10", "IN"), "la altagracia": ("11", "AL"),
    "la romana": ("12", "RO"), "la vega": ("13", "VE"), "maria trinidad sanchez": ("14", "MT"),
    "monte cristi": ("15", "MC"), "montecristi": ("15", "MC"), "pedernales": ("16", "PN"), "peravia": ("17", "PV"),
    "puerto plata": ("18", "PP"), "hermanas mirabal": ("19", "HM"), "samana": ("20", "SM"),
    "san cristobal": ("21", "SC"), "san juan": ("22", "SJ"), "san pedro de macoris": ("23", "SPM"),
    "sanchez ramirez": ("24", "SR"), "santiago": ("25", "ST"), "santiago rodriguez": ("26", "SRO"),
    "valverde": ("27", "VA"), "monsenor nouel": ("28", "MN"), "monte plata": ("29", "MP"),
    "hato mayor": ("30", "HMY"), "san jose de ocoa": ("31", "OC"), "santo domingo": ("32", "SD"),
}


def simplify_ring(ring: list[tuple[float, float]]) -> list[tuple[float, float]]:
    out = [ring[0]]
    for p in ring[1:-1]:
        if abs(p[0] - out[-1][0]) + abs(p[1] - out[-1][1]) >= SIMPLIFY_DEG:
            out.append(p)
    out.append(ring[-1])
    return out if len(out) >= 4 else ring


class OneBoundaries(Source):
    info = SourceInfo(
        id="one_boundaries",
        title="Límites administrativos (provincias y municipios)",
        publisher="Oficina Nacional de Estadística (ONE), distributed by OCHA (COD-AB)",
        homepage="https://data.humdata.org/dataset/cod-ab-dom",
        license="CC BY-IGO 3.0",
        description="The outlines of the Distrito Nacional, the 31 provinces and 155 municipalities. They decide which "
        "province and municipality each hex belongs to, and where the coast is.",
        description_es="Los límites del Distrito Nacional, las 31 provincias y los 155 municipios. Deciden a qué provincia "
        "y municipio pertenece cada hexágono, y dónde está la costa.",
        used_for=["Map: land and sea", "Province borders", "Municipality of each hex"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force, expect_binary=True)

    def _features(self, name):
        with zipfile.ZipFile(self.raw_dir / FILE) as z:
            return json.loads(z.read(name))["features"]

    def process(self):
        states, counties = [], []
        for f in self._features("dom_admin2.geojson"):
            p = f["properties"]
            name = strip_prefix(p["adm2_name"])
            code, abbr = PROVINCES[norm(name)]
            rings = [simplify_ring(r) for r in geojson_rings(f["geometry"])]
            states.append({"fips": code, "abbr": abbr, "name": name, "pcode": p["adm2_pcode"],
                           "area_km2": round(p["area_sqkm"], 1), "rings": rings})
        by_pcode = {s["pcode"]: s for s in states}
        for f in self._features("dom_admin3.geojson"):
            p = f["properties"]
            prov = by_pcode[p["adm2_pcode"]]
            rings = [simplify_ring(r) for r in geojson_rings(f["geometry"])]
            counties.append({"geoid": p["adm3_srcid"], "name": strip_prefix(p["adm3_name"]), "state_fips": prov["fips"],
                             "area_km2": round(p["area_sqkm"], 1), "rings": rings})
        assert len({s["fips"] for s in states}) == len(states) == 32, "expected 32 provinces with distinct codes"
        print(f"    {len(states)} provinces, {len(counties)} municipalities, "
              f"{sum(len(r) for c in counties for r in c['rings']):,} municipality vertices after simplifying")
        return {
            "vintage": "ONE administrative boundaries (COD-AB), valid from 2021-06-29",
            "_files": [FILE],
            "states": states,
            "counties": counties,
        }
