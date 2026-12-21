"""Where the towns are: GeoNames' populated places in the Dominican Republic."""

import csv
import io
import zipfile

from ..core.source import Source, SourceInfo

URL = "https://download.geonames.org/export/dump/DO.zip"
FILE = "DO.zip"


class GeoNames(Source):
    info = SourceInfo(
        id="geonames",
        title="GeoNames gazetteer (Dominican Republic)",
        publisher="GeoNames",
        homepage="https://www.geonames.org/",
        license="CC BY 4.0",
        description="Names and coordinates of populated places. Each municipality's city is drawn at its head town "
        "(cabecera), found here by name inside the municipality.",
        description_es="Nombres y coordenadas de lugares poblados. Cada municipio se dibuja en su cabecera, que se busca "
        "aquí por nombre dentro del municipio.",
        used_for=["Where each city is drawn"],
    )

    def fetch(self, force=False):
        # GeoNames rewrites the dump every day, so a cached copy is kept until --force.
        self.download(URL, FILE, force=force, expect_binary=True)

    def process(self):
        places = []
        with zipfile.ZipFile(self.raw_dir / FILE) as z:
            text = io.TextIOWrapper(z.open("DO.txt"), encoding="utf-8")
            for r in csv.reader(text, delimiter="\t", quoting=csv.QUOTE_NONE):
                if r[6] != "P":
                    continue
                places.append({
                    "id": int(r[0]), "name": r[1], "alt": [a for a in r[3].split(",") if a][:12],
                    "lat": float(r[4]), "lon": float(r[5]), "code": r[7], "admin1": r[10],
                    "population": int(r[14] or 0),
                })
        print(f"    {len(places):,} populated places")
        return {"vintage": "GeoNames DO dump", "_files": [FILE], "places": places}
