"""X Censo Nacional de Población y Vivienda 2022 (ONE): population and a few household figures by municipality.

ONE's site (one.gob.do) sits behind a browser check that scripts cannot pass, so the tables are downloaded from the
Internet Archive's copies of ONE's own files (the original address is kept in each file's URL).

Each table lists region → province → municipality → distrito municipal, with the rows of each place followed by its
breakdown rows. The province and municipality list comes from the population table, whose municipalities are the
indented rows under each province; the other tables are read against that list by name, in order.
"""

from __future__ import annotations

from urllib.parse import quote

from ..core.names import is_district, norm
from ..core.source import Source, SourceInfo
from ..core.xlsx import read_sheet
from .one_boundaries import PROVINCES

ARCHIVE = "https://web.archive.org/web/20260115044448id_/https://one.gob.do/media/"
TABLES = {
    # file: (path under one.gob.do/media/, title)
    "poblacion.xlsx": ("ykgmmi5r/población-por-sexo-según-provincia-y-municipio-xcnpv.xlsx",
                       "Población por sexo, según provincia y municipio de residencia"),
    "zona.xlsx": ("2njp32ut/cuadro-2-volumen-iii.xlsx",
                  "Población por zona de residencia, sexo e índice de masculinidad (Volumen III, cuadro 2)"),
    "internet.xlsx": ("1y5ffiwr/cuadro-4-vol-4.xlsx",
                      "Población de 5 años y más por uso de internet en los 3 meses anteriores al censo (Volumen IV, cuadro 4)"),
    "instruccion.xlsx": ("ogvpxzsv/cuadro-1-del-volumen-iv.xlsx",
                         "Población de 3 años y más por nivel de instrucción (Volumen IV, cuadro 1)"),
    "agua.xlsx": ("o2znoymg/cuadro-14-volumen-ii.xlsx",
                  "Hogares por fuente de abastecimiento de agua para uso doméstico (Volumen II, cuadro 14)"),
}


def num(v) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def label(row) -> str:
    return (row[0] or "") if row else ""


def municipality_list(rows) -> list[tuple[str, list[str]]]:
    """[(province name, [municipality names])] from the population table (municipalities are indented)."""
    out: list[tuple[str, list[str]]] = []
    for r in rows:
        lab = label(r)
        if not lab.strip() or num(r[1] if len(r) > 1 else None) is None or lab.strip().lower() == "total":
            continue
        if lab.startswith(" "):
            out[-1][1].append(lab.strip())
        else:
            out.append((lab.strip(), []))
    return out


def walk(rows, tree) -> dict[tuple[str, str | None], int]:
    """{(province, municipality or None): index of its first row} for a table, matched by name in table order.

    A row is a province when it names a province not yet seen; otherwise it is a municipality of the current
    province when it names one not yet seen (distritos municipales never are). The first row of a municipality
    is its total; a later row with the same name is the distrito municipal of its seat.
    """
    provinces = {norm(p): p for p, _ in tree}
    munis = {p: {norm(m): m for m in ms} for p, ms in tree}
    found: dict[tuple[str, str | None], int] = {}
    current = None
    for i, r in enumerate(rows):
        lab = label(r)
        if not lab.strip() or is_district(lab) or num(r[1] if len(r) > 1 else None) is None:
            continue
        key = norm(lab)
        if current and key in munis[current] and (current, munis[current][key]) not in found:
            found[(current, munis[current][key])] = i
        elif key in provinces and (provinces[key], None) not in found:
            current = provinces[key]
            found[(current, None)] = i
    return found


def after(rows, i: int, name: str, limit: int = 12):
    """The first row after row i (within `limit` rows) whose label is `name`."""
    for r in rows[i + 1 : i + 1 + limit]:
        if label(r).strip().lower() == name.lower():
            return r
    return None


class OneCensus(Source):
    info = SourceInfo(
        id="one_census",
        title="X Censo Nacional de Población y Vivienda 2022",
        publisher="Oficina Nacional de Estadística (ONE)",
        homepage="https://one.gob.do/datos-y-estadisticas/temas/censos/poblacion-y-vivienda/2022",
        license="Public statistics of the Dominican Republic (ONE); cite ONE as the source",
        description="Population by municipality and province on census day (10–23 November 2022), with urban and "
        "rural residents, internet use, schooling and household water supply. Downloaded from the Internet "
        "Archive's copies of ONE's tables, as one.gob.do blocks scripted downloads.",
        description_es="Población por municipio y provincia el día del censo (10 al 23 de noviembre de 2022), con "
        "residentes urbanos y rurales, uso de internet, nivel de instrucción y abastecimiento de agua de los hogares. Los "
        "cuadros de la ONE se descargan de las copias del Internet Archive, porque one.gob.do bloquea las descargas "
        "automáticas.",
        used_for=["Population of municipalities, provinces and the country", "Cities", "Population lens",
                  "Urban, internet, university and piped-water lenses"],
    )

    def fetch(self, force=False):
        for file, (path, _) in TABLES.items():
            self.download(ARCHIVE + quote(path), file, force=force, expect_binary=True)

    def _rows(self, file):
        """The first sheet, with any empty leading columns dropped (some tables start in column B)."""
        rows = read_sheet(self.raw_dir / file)
        skip = min(next(j for j, v in enumerate(r) if v not in (None, "")) for r in rows
                   if sum(v not in (None, "") for v in r) >= 2)
        return [r[skip:] for r in rows]

    def process(self):
        pop = self._rows("poblacion.xlsx")
        tree = municipality_list(pop)
        assert len(tree) == 32, f"expected 32 provinces, found {len(tree)}"
        prov_code = {p: PROVINCES[norm(p)][0] for p, _ in tree}
        places: dict[tuple[str, str | None], dict] = {}
        for key, i in walk(pop, tree).items():
            r = pop[i]
            places[key] = {"population": int(num(r[1])), "men": int(num(r[2])), "women": int(num(r[3]))}
        nation_row = next(r for r in pop if label(r).strip().lower() == "total")
        nation = {"population": int(num(nation_row[1])), "men": int(num(nation_row[2])), "women": int(num(nation_row[3]))}

        def add(file, fn, what):
            rows = self._rows(file)
            idx = walk(rows, tree)
            total = next(i for i, r in enumerate(rows) if label(r).strip().lower() == "total")
            for k, v in fn(rows, total).items():
                nation[k] = v
            missing = []
            for key in places:
                i = idx.get(key)
                if i is None and key[1] is not None and len(dict(tree)[key[0]]) == 1:
                    i = idx.get((key[0], None))  # a one-municipality province (the Distrito Nacional) has one row
                if i is None:
                    missing.append(key[1] or key[0])
                    continue
                places[key].update(fn(rows, i))
            if missing:
                print(f"    {what}: no row for {', '.join(missing)}")

        def zona(rows, i):
            r = rows[i]
            return {"urban": int(num(r[4])), "rural": int(num(r[7]))}

        def internet(rows, i):
            yes, no = after(rows, i, "Sí lo utilizó"), after(rows, i, "No lo utilizó")
            return {"internet_yes": int(num(yes[1])), "internet_no": int(num(no[1])), "pop5": int(num(rows[i][1]))}

        def school(rows, i):
            uni = after(rows, i, "Universitaria o Superior")
            none = after(rows, i, "Ninguno")
            return {"pop3": int(num(rows[i][1])), "university": int(num(uni[1])), "no_schooling": int(num(none[1]))}

        def water(rows, i):
            r = rows[i]
            return {"households": int(num(r[1])), "piped_inside": int(num(r[2])), "piped_yard": int(num(r[3]))}

        add("zona.xlsx", zona, "urban/rural")
        add("internet.xlsx", internet, "internet")
        add("instruccion.xlsx", school, "schooling")
        add("agua.xlsx", water, "water")

        # A row matched to the wrong place (say a seat's own district instead of the municipality's total) shows up
        # as figures that don't fit its population. The tables themselves differ a little (Samaná: Volume III
        # counts 4% more residents than the population table), so this only reports.
        for (p, m), v in places.items():
            pop, odd = v["population"], []
            if not 0.85 * pop <= v.get("pop5", 0) <= pop:
                odd.append(f"people 5+ = {v.get('pop5', 0) / pop:.0%}")
            if not 0.9 * pop <= v.get("pop3", 0) <= pop:
                odd.append(f"people 3+ = {v.get('pop3', 0) / pop:.0%}")
            if abs(v.get("urban", 0) + v.get("rural", 0) - pop) > 0.02 * pop:
                odd.append(f"urban + rural = {(v.get('urban', 0) + v.get('rural', 0)) / pop:.0%}")
            if not 2.2 <= pop / max(v.get("households", 0), 1) <= 4:
                odd.append(f"{pop / max(v.get('households', 0), 1):.2f} people per household")
            if odd:
                print(f"    ! {m or p}: {', '.join(odd)} of its population")

        provinces = [{"code": prov_code[p], "name": p, **places[(p, None)]} for p, _ in tree]
        municipalities = [
            {"province": prov_code[p], "name": m, **places[(p, m)]} for p, ms in tree for m in ms if (p, m) in places
        ]
        print(f"    {len(provinces)} provinces, {len(municipalities)} municipalities, "
              f"population {nation['population']:,}")
        return {
            "vintage": "X Censo Nacional de Población y Vivienda 2022",
            "year": 2022,
            "_files": list(TABLES),
            "tables": {f: t for f, (_, t) in TABLES.items()},
            "nation": nation,
            "provinces": provinces,
            "municipalities": municipalities,
        }
