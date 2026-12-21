"""Land cover: ESA WorldCover 2021 (10 m), read from the files' own 160 m overview level."""

from ..core.geotiff import GeoTiff
from ..core.source import Source, SourceInfo

BASE = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{}_Map.tif"
TILES = ["N15W072", "N15W069", "N18W072", "N18W069"]  # 3°×3° tiles named by their south-west corner
LEVEL = 4  # 36000 px per tile at level 0; level 4 is 2250 px (1/750°, ~150 m)
# The map's window (lon/lat), a little wider than the hex map.
WEST, EAST, SOUTH, NORTH = -72.6, -67.8, 17.0, 20.4
CLASSES = {
    0: "no data", 10: "tree cover", 20: "shrubland", 30: "grassland", 40: "cropland", 50: "built-up",
    60: "bare / sparse vegetation", 70: "snow and ice", 80: "permanent water bodies", 90: "herbaceous wetland",
    95: "mangroves", 100: "moss and lichen",
}
CHARS = {code: chr(ord("A") + k) for k, code in enumerate(CLASSES)}


class WorldCover(Source):
    info = SourceInfo(
        id="worldcover",
        title="ESA WorldCover 2021 (v200)",
        publisher="European Space Agency (ESA)",
        homepage="https://esa-worldcover.org/",
        license="CC BY 4.0 (© ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) "
        "processed by ESA WorldCover consortium)",
        description="Global land cover from Sentinel-1 and Sentinel-2 at 10 m. The map reads the files' own reduced "
        "copy at about 150 m and samples it every 0.5 km inside each hex (about 90 points).",
        description_es="Cobertura del suelo mundial de Sentinel-1 y Sentinel-2 a 10 m. El mapa lee la copia reducida que "
        "traen los propios archivos, a unos 150 m, y la muestrea cada 0,5 km dentro de cada hexágono (unos 90 puntos).",
        used_for=["Land cover of each hex (forest, farmland, scrub, towns…)", "Land lenses"],
    )

    def fetch(self, force=False):
        for t in TILES:
            self.download(BASE.format(t), f"{t}.tif", force=force, expect_binary=True)

    def process(self):
        step = 1 / 750
        cols, nrows = round((EAST - WEST) / step), round((NORTH - SOUTH) / step)
        mosaic = [bytearray(b"A" * cols) for _ in range(nrows)]
        for t in TILES:
            rows, west, north, sx, sy = GeoTiff(self.raw_dir / f"{t}.tif").read(LEVEL)
            assert abs(sx - step) < 1e-9 and abs(sy - step) < 1e-9, (sx, sy)
            table = bytes(ord(CHARS.get(v, "A")) for v in range(256))
            c0 = round((west - WEST) / step)
            r0 = round((NORTH - north) / step)
            for r, line in enumerate(rows):
                y = r0 + r
                if not 0 <= y < nrows:
                    continue
                a, b = max(0, -c0), min(len(line), cols - c0)
                if a < b:
                    mosaic[y][c0 + a : c0 + b] = line[a:b].translate(table)
        print(f"    mosaic {cols}×{nrows} at {step * 111.32 * 1000:.0f} m (N–S)")
        return {
            "vintage": "ESA WorldCover 2021 v200, 1/750° overview",
            "_files": [f"{t}.tif" for t in TILES],
            "crs": "EPSG:4326",
            "west": WEST,
            "north": NORTH,
            "step": step,
            "cols": cols,
            "rows_n": nrows,
            "legend": {ch: code for code, ch in CHARS.items()},
            "classes": {str(k): v for k, v in CLASSES.items()},
            "rows": [m.decode() for m in mosaic],
        }
