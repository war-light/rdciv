# rdciv: la República Dominicana como mapa de estrategia

**En vivo / Live: [war-light.github.io/rdciv](https://war-light.github.io/rdciv/)**

*The Dominican Republic as a strategy-game map, built from real data. [English below](#english).*

![La República Dominicana dibujada como un mapa de estrategia 4X: terreno en hexágonos, ríos, nombres de provincias y estandartes de municipios](docs/images/hero.jpg)

Un visualizador (no un juego) que dibuja la República Dominicana **real** como un mapa de estrategia por turnos. El
terreno en hexágonos sale de datos de elevación y de cobertura del suelo. Los 158 municipios del Censo 2022 aparecen
como pueblos con su población. Hay lentes del censo y de la tierra, y cada número lleva a su fuente pública en el
**Almanaque** de la aplicación. La página está en español y en inglés (botón `EN` / `ES`).

Está hecho a partir de [usaciv](https://karpathy.ai/usaciv), el mapa de Estados Unidos de Andrej Karpathy (licencia
MIT). Es un sitio estático: módulos ES y Canvas 2D, sin framework, sin npm y sin paso de compilación. Los datos los
genera un pequeño proceso en Python que solo usa la biblioteca estándar, a partir de descargas públicas que no
necesitan claves.

<table>
  <tr>
    <td><img src="docs/images/cibao.jpg" alt="El Cibao de cerca: Santiago, Moca, La Vega y San Francisco de Macorís, los arrozales del Bajo Yuna y los picos de la Cordillera Central"></td>
    <td><img src="docs/images/lens-internet.jpg" alt="El lente de internet: cada municipio coloreado por la proporción de personas que usaron internet"></td>
  </tr>
  <tr>
    <td colspan="2"><img src="docs/images/panel-santiago.jpg" alt="El panel del municipio de Santiago, en inglés: población, hogares, internet, universitarios, acueducto y cobertura del suelo, con su lugar entre los 158 municipios"></td>
  </tr>
</table>

## Qué tiene

- **El mapa.** 2.063 hexágonos de tierra de 6 km de punta a punta: bosques, pastos, cultivos, matorral, humedales,
  lomas, montañas y los picos de la Cordillera Central. Ríos de OpenStreetMap, costas suavizadas, colores de
  provincia. Haití aparece bajo una niebla, como contexto.
- **Provincias.** Las 31 provincias y el Distrito Nacional, con población, superficie, densidad, población urbana,
  internet, estudios, agua del acueducto, hogares y cobertura del suelo, y su lugar entre las 32.
- **Municipios.** Los 158 municipios del censo, cada uno en su cabecera, con las mismas cifras y su lugar entre
  los 158.
- **Lentes.** Densidad de población, población urbana, internet, universitarios, sin instrucción, acueducto, bosque,
  cultivos y pastos, y superficie construida. La leyenda es un histograma que se puede filtrar.
- **Informes nacionales.** Haz clic en una cifra de la barra superior para ver la clasificación de provincias y
  municipios.
- **Compartir.** Cada vista tiene un enlace (en el hash de la URL) y se puede descargar como imagen. Busca con `/`;
  `?` muestra los atajos. Funciona en el móvil.

## Para empezar

Hace falta [uv](https://docs.astral.sh/uv/), que trae un Python adecuado (3.11+).

```bash
uv run python -m pipeline serve        # http://127.0.0.1:8765
```

Los datos ya generados (`web/data/`, menos de 1 MB) vienen incluidos. `web/` es un sitio estático completo que se
puede subir a cualquier hosting estático. Para regenerar los datos desde las fuentes originales:

```bash
uv run python -m pipeline all          # descargar (con caché) → procesar → generar web/data/*.json → comprobar
```

La primera vez descarga unos 130 MB en `data/raw/`.

## Fuentes de datos

| Fuente | Quién la publica | Para qué |
|---|---|---|
| X Censo Nacional de Población y Vivienda 2022 | Oficina Nacional de Estadística (ONE) | Población, hogares, estudios, internet, agua |
| Límites administrativos (COD-AB) | ONE, distribuido por OCHA | Provincias, municipios, tierra y mar |
| ESA WorldCover 2021 (v200) | Agencia Espacial Europea | Cobertura del suelo, densidad urbana |
| ETOPO 2022 | NOAA NCEI | Relieve, sombreado, profundidad del mar |
| OpenStreetMap | Colaboradores de OpenStreetMap | Ríos |
| GeoNames | GeoNames | Cabeceras municipales |
| Natural Earth 1:10m | Natural Earth | Haití, lagos |

El sitio de la ONE está detrás de un desafío de Cloudflare, así que los cuadros del censo se leen de la copia del
Internet Archive (las URL están en `pipeline/sources/one_census.py`).

---

<a id="english"></a>

## English

A visualizer (not a game) that draws the **real** Dominican Republic like a turn-based strategy map, adapted from
Andrej Karpathy's [usaciv](https://karpathy.ai/usaciv) (MIT). The page opens in Spanish; the `EN` button (or
`?lang=en`) switches to English and is remembered.

### What's in it

- **The map.** 2,063 land hexes, 6 km corner to corner, coloured by their dominant land cover (ESA WorldCover 2021),
  with relief from NOAA's ETOPO 2022 and OpenStreetMap's named rivers of 25 km or longer. Haiti is drawn under a fog
  for context and not mapped.
- **Provinces and municipalities.** The 32 provinces (31 plus the Distrito Nacional) and the 158 municipalities of
  the 2022 census, with population, households, urban share, internet use, schooling, piped water and land cover,
  and ranks. Each municipality is drawn at its head town (cabecera); its figures are the whole municipality's.
- **Lenses.** Population density, urban share, internet, university, no schooling, piped water, forest, crops and
  pasture, and built-up land.
- **National reports.** Click a figure in the top bar for province and municipality rankings.

### How it works

The pipeline and the browser code are usaciv's, with the US sources and builders replaced:

```
pipeline/
  core/       cached downloads with a provenance manifest, the Albers projection (geo.py), the hex grid,
              a tiny xlsx reader (xlsx.py), a GeoTIFF reader (geotiff.py) and name matching (names.py)
  sources/    one_census, one_boundaries, worldcover, etopo, osm_rivers, geonames, natural_earth
  build/      world, states, municipalities, cities, lenses, catalog (sources.json)
  check.py    validates web/data against docs/DATA_CONTRACTS.md and prints a data-quality report
tests/        unittest suite (standard library only)
tools/        shoot.py: screenshots of the map in a headless browser
web/          the static site; web/js/i18n.js holds the Spanish strings
```

The flow is **source → interim → builder → web/data**. The grid is 88×76 hexes of 3 km radius on an Albers
equal-area projection (standard parallels 17.9° and 19.55° N). Each census municipality's residents are spread over
the hexes of its polygon: the rural ones by area and the urban ones by area weighted by built-up land, so towns stand
out from the farmland around them. `check` confirms every resident is placed.

Three census municipalities (San Víctor, Matanzas and Baitoa) are newer than ONE's 2021 boundary file. Their
residents are spread over the polygon they were part of (Moca, Baní and Santiago), and their panels say so.

```bash
uv run python -m pipeline list                        # sources and builders (in build order)
uv run python -m pipeline build --force               # rebuild web/data from the cached interim files
uv run python -m pipeline check                       # validate web/data (exit 1 on FAIL)
uv run python -m unittest discover -s tests           # tests
uv run --group dev python tools/shoot.py --lang en    # screenshots in out/shots/ (needs `playwright install chromium`)
```

### Not adapted yet

usaciv's City View, Advisors and map layers (roads, rail, ports, wonders) need data this map does not have yet;
they are switched off in `web/js/ext/index.js`. The dev pages in `web/dev/` (art gallery, trailer maker) are still
usaciv's.

### Publishing

`web/` is the whole site. The workflow in `.github/workflows/pages.yml` publishes it to GitHub Pages on every push to
`main`. GitHub Pages sends no `X-Frame-Options` header, so the map can be embedded in an iframe, for example on
[earthciv.org](https://earthciv.org).

### Credits and terms

The code is MIT-licensed (see [LICENSE](LICENSE)), as usaciv's is. The licence covers the code only, not the data:

- Census figures: © Oficina Nacional de Estadística (ONE), X Censo Nacional de Población y Vivienda 2022.
- Boundaries: ONE, distributed by OCHA (COD-AB), CC BY-IGO 3.0.
- Land cover: © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA
  WorldCover consortium, CC BY 4.0.
- Rivers: © OpenStreetMap contributors, ODbL 1.0.
- Head towns: GeoNames, CC BY 4.0.
- Elevation (NOAA ETOPO 2022) and Natural Earth are in the public domain.

The look is inspired by turn-based 4X strategy games, but every glyph, icon and texture is original and drawn in
code. This project is not affiliated with or endorsed by any game publisher.
