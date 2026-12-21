import csv

from ..core.source import Source, SourceInfo

# ETOPO 2022 (15 arc-second) via NOAA ERDDAP, every 2nd point (30″, ~0.9 km): about 30 samples in a 3 km hex.
# The window covers the whole map rectangle (the Dominican Republic, the edge of Haiti and the sea around them).
STRIDE = 2
LAT, LON = (17.0, 20.4), (-72.6, -67.8)
URL = (
    "https://coastwatch.pfeg.noaa.gov/erddap/griddap/ETOPO_2022_v1_15s.csv"
    f"?z%5B({LAT[0]}):{STRIDE}:({LAT[1]})%5D%5B({LON[0]}):{STRIDE}:({LON[1]})%5D"
)
FILE = f"etopo2022_15s_lat{LAT[0]}_{LAT[1]}_lon{LON[0]}_{LON[1]}_stride{STRIDE}.csv"


class Etopo(Source):
    info = SourceInfo(
        id="etopo",
        title="ETOPO 2022 global relief model (15 arc-second)",
        publisher="NOAA National Centers for Environmental Information (via ERDDAP)",
        homepage="https://www.ncei.noaa.gov/products/etopo-global-relief-model",
        license="Public domain (U.S. Government work)",
        description="Land elevation and sea depth, sampled every 30 arc-seconds (~0.9 km). Each hex's relief (flat, "
        "hills, mountains, peaks) comes from the mean and roughness of the land samples in and around it.",
        description_es="Elevación de la tierra y profundidad del mar, muestreadas cada 30 segundos de arco (~0,9 km). El "
        "relieve de cada hexágono (llano, lomas, montañas, cumbres) sale de la media y la rugosidad de las muestras de "
        "tierra en él y a su alrededor.",
        used_for=["Relief (hills, mountains)", "Hill-shading", "Sea depth"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force)

    def process(self):
        lat, lon, alt = [], [], []
        with open(self.raw_dir / FILE, newline="") as f:
            rows = csv.reader(f)
            next(rows), next(rows)  # header + units
            for la, lo, al in rows:
                if al == "NaN":
                    continue
                lat.append(round(float(la), 5))
                lon.append(round(float(lo), 5))
                alt.append(int(float(al)))
        return {
            "vintage": "ETOPO 2022 v1, 15 arc-second, sampled every 30 arc-seconds",
            "_files": [FILE],
            "lat": lat,
            "lon": lon,
            "alt": alt,
        }
