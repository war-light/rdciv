# Data contracts (rdciv)

The pipeline (Python) and the browser (web/js) agree on these files in `web/data/`. Change a contract here first, then on
both sides. All coordinates are **map km**: Albers equal-area (standard parallels 17.9° and 19.55° N, origin 18.7° N
70.2° W), origin top-left, y **down** (see `pipeline/core/geo.py`). Per-cell arrays have length `grid.cols * grid.rows`,
with index `row * cols + col` (pointy-top, odd-r layout, see `pipeline/core/hexgrid.py` ⇄ `web/js/hex.js`). `null`
always means "no data". Never write `0` as a stand-in for "unknown".

The file and field names are usaciv's: **"states" are the 32 provinces** (31 provinces and the Distrito Nacional) and
**"counties" are the municipality polygons** of ONE's 2021 boundary file. Text meant for people comes in English (`name`,
`unit`, `description`, `rule`, …) with a Spanish twin (`name_es`, `unit_es`, `description_es`, `rule_es`, …); the browser
copies the twin over the English field when the page is in Spanish (`web/js/i18n.js`, `localize`). Place names are the
publishers' and are not translated.

## Pipeline conventions

* **Sources** (`pipeline/sources/*.py`) are discovered automatically: any `Source` subclass with `info = SourceInfo(...)`.
  `process()` returns a dict. It may include `"vintage"` (str) and `"_files"` (list of raw-file paths relative to
  `data/raw/<id>/` that this processing actually used; the Almanac cites only those).
* **Builders** (`pipeline/build/*.py`) are discovered automatically: a module with `REQUIRES`, `PRODUCES` and `build()`.
  They run in dependency order. Interims made by builders start with `_`. Helpers without `build()` (`dr.py`) are fine.
* The **`_world` interim** (made by `world`) holds: `grid`, `projection` (`MapProjection` kwargs), `owner`, `county`,
  `county_samples` (7 municipality indices per Dominican land cell, `[]` for other cells; sample 0 = centre), `states`
  (province code list, same order as world.json states), `counties` (geoid list), `water`, `cover`, `pct` (same as
  world.json). Builders that need to know whether a cell is Dominican land must use `owner[cell] >= 0`.
* Python is **standard library only** (including the xlsx and GeoTIFF readers in `pipeline/core/`). Downloads go through
  `Source.download()`, which caches them and records provenance in `data/raw/<id>/manifest.json`.
* Under `--offline` (`core.fetch.OFFLINE`, `Source.offline`) sources skip discovery requests and use the newest complete
  cached data; a download of a file that is not cached raises `OfflineError`.
* **Builder checks.** Any module in `pipeline/build/` may define `check(web_dir: Path) -> list[(level, message)]`, level one
  of `PASS`, `NOTE`, `WARN`, `FAIL`. `pipeline check` runs them after its own checks; report a missing output as a NOTE.
* **Census interim** (`one_census`): `municipalities` is the 158 census municipalities with `province` (two-digit code),
  `name` and counts: `population`, `men`, `women`, `urban`, `rural`, `internet_yes`, `internet_no`, `pop5`, `pop3`,
  `university`, `no_schooling`, `households`, `piped_inside`, `piped_yard`. `pipeline/build/dr.py` folds them onto the
  boundary polygons: San Víctor → Moca, Matanzas → Baní, Baitoa → Santiago (newer than the boundary file), and
  Villa La Mata is the polygon "La Mata".

## The census profile

Provinces, municipality polygons, cities and the nation share these fields (counts are ints, shares fractions 0..1):

```jsonc
{
  "population": 771748, "men": 377324, "women": 394424,   // men + women = population
  "households": 272180, "household_size": 2.84,            // population ÷ households
  "urban": 0.836,        // residents of zones the census classes as urban
  "internet": 0.871,     // people 5+ who used the internet in the 3 months before the census, of those who answered
  "university": 0.198,   // people 3+ whose highest level (attending or attended) is university or higher
  "no_schooling": 0.074, // people 3+ who never attended school, pre-school included
  "piped_water": 0.857,  // households with mains water piped inside the home
  "area_km2": 474.1, "density": 1652.5   // provinces, polygons and the nation only (area of ONE's outline)
}
```

## world.json

```jsonc
{
  "version": 2,
  "grid": {"radius": 3, "cols": 88, "rows": 76},
  "width": 448.2, "height": 333.3, "margin": 30,
  "projection": {"min_x": -190.4, "max_y": 137.2, "margin": 30, "lat1": 17.9, "lat2": 19.55, "lat0": 18.7, "lon0": -70.2},
  "owner":  [int],   // -1 water, -2 foreign land (Haiti), >=0 index into states
  "county": [int],   // index into counties, -1 if none (always -1 off Dominican land, >= 0 on it)
  "elev":   [int],   // metres. Land: mean of land samples. Water: mean of the hex's ETOPO samples below sea level (<= 0)
  "elev_max": [int], // metres, the highest land sample in the hex (0 for water)
  "water":  [int],   // 0 land, 1 ocean, 2 coast (next to land or shallower than 200 m), 3 lake
  "relief": [int],   // 0 flat, 1 hills, 2 mountains, 3 peaks. 0 for water
  "cover":  [int],   // land-cover id (see tables.cover). 0 = none (water, Haiti)
  "pct": {           // share of the cell's WorldCover land points, 0..100 ints (Dominican cells; 0 elsewhere)
    "forest": [int], "crop": [int], "pasture": [int], "grass": [int], "shrub": [int],
    "wetland": [int], "developed": [int]
  },
  "tables": {        // every row has name / name_es and rule / rule_es
    "water":  [{"id": 0, "name": "Land", "name_es": "Tierra", "rule": "...", "rule_es": "..."}, ...],
    "relief": [{"id": 0, "name": "Flat", "name_es": "Llano", ...}, ...],
    "cover":  [{"id": 2, "key": "forest_evergreen", "name": "Forest", "name_es": "Bosque", "color": "#2f5a3a", "worldcover": [10], ...}, ...],
    "notes":  {"water": "...", "relief": "...", "cover": "..."}, "notes_es": {...}
  },
  "states":   [{"fips": "02", "abbr": "AZ", "name": "Azua"}],          // fips = ISO 3166-2:DO number; abbr is this map's
  "counties": [{"geoid": "DO010101", "name": "San Francisco de Macorís"}],
  "rivers":   [{"name": "Río Yaque del Norte", "rank": 3, "pts": [x0, y0, x1, y1, ...]}]   // OSM, clipped to the map
}
```

Cover ids are usaciv's fixed list (0 none · 1 forest_deciduous · 2 forest_evergreen · 3 forest_mixed · 4 scrub ·
5 grassland · 6 pasture · 7 cropland · 8 wetland · 9 urban · 10 barren · 11 ice); this map uses 0, 2, 4, 5, 7, 8, 9 and 10,
and `tables.cover` lists only those. Dominant cover per cell = the largest WorldCover group among its land points. A
cell is **urban** if built-up (WorldCover 50) is at least 30% of its land points. WorldCover has no pasture class:
pasture counts as grassland.

## cities.json

A list of the 158 census municipalities, each drawn at its head town (cabecera). **The capital comes first**, then the
rest by population, largest first (banners are placed in file order).

```jsonc
[{
  "id": "25-santiago",                   // <province code>-<slug of the name>
  "name": "Santiago", "full": "Santiago",
  "seat": "Santiago de los Caballeros",  // the head town (GeoNames), where the city is drawn
  "states": ["ST"], "province": "25",    // the province's abbr (one) and code
  "municipality": "DO030301",            // geoid of the boundary polygon holding it (see municipalities.json)
  "capital": false, "metro": true,
  "x": 169.0, "y": 83.7, "cell": 1704,   // map km of the head town; its hex (a Dominican land hex, one city per hex)
  "footprint": [1616, 1617, 1704],       // hexes drawn as built-up town around it
  "ranks": {"population": 3, ...},       // 1..158, 1 = highest
  "peers": ["32-santo-domingo-norte", ...],   // the municipalities closest in population
  ...the census profile, without area_km2 / density
}]
```

## states.json

The 32 provinces in world.json `states` order, each with `fips`, `abbr`, `name`, `hexes` (its land hexes), `label` (map
label anchor), `land` (cover shares of its land points: `forest`, `crop`, `grass`, `shrub`, `wetland`, `developed`, 0..1),
`ranks` (1..32) and the census profile with `area_km2` and `density`.

## municipalities.json

```jsonc
{
  "rank_keys": ["population", ...],
  "municipalities": [{                   // the 155 boundary polygons, in world.json counties order
    "geoid": "DO030301", "name": "Santiago", "state": "25",
    "includes": ["Santiago", "Baitoa"],  // every census municipality whose figures it holds (158 in all)
    "hexes": 18, "land": {...}, "ranks": {...},
    ...the census profile with area_km2 and density (summed over everything it includes)
  }]
}
```

## nation.json

```jsonc
{
  "vintage": "X Censo Nacional de Población y Vivienda 2022", "year": 2022,
  "nation": {...the census profile, "provinces": 32, "municipalities": 158},
  "yields": [], "industries": {}   // usaciv fields, empty here
}
```

## lenses.json

```jsonc
{
  "vintage": "X Censo Nacional de Población y Vivienda 2022",
  "groups": [{"id": "people", "name": "People", "name_es": "Población"}, ...],
  "lenses": [{
    "id": "density", "group": "people", "name": "Population", "name_es": "Población",
    "icon": "l-people", "emoji": "👥", "unit": "people / km²", "unit_es": "habitantes / km²",
    "format": "int",                 // int | pct (fractions 0..1) | float | category
    "scale": "log",                  // log | linear
    "domain": [3.5, 2000],           // colour range (2nd–98th percentile of land hexes); log needs lo > 0
    "ramp": ["#1b1035", ...],        // ≥ 2 colours, low → high
    "higher_is": "neutral",          // good | bad | neutral
    "source": "one_census",          // a sources.json id
    "description": "...", "description_es": "...",
    "values": [number | null]        // per cell; null off Dominican land
  }]
}
```

Census lenses take the value of the municipality polygon under each hex. **Density** spreads each polygon's rural
residents over its hexes by sample share and its urban residents by sample share weighted by built-up land, then divides
by the hex's land area, so `Σ density × hex land area` is the census total (`pipeline check` verifies it). Land lenses
are the hex's WorldCover shares.

## sources.json

The Almanac's bibliography, written by the `catalog` builder: `[{id, title, publisher, homepage, license, description,
used_for, vintage, files: [{file, url, retrieved, sha256, bytes}]}]`.

## Browser module boundaries (web/js)

* `world.js`: `prepareWorld(world, cities, extras) → w` with `w.grid`, `w.raw`, `w.stateColor[]`, `w.cityByCell: Map<cell, city>`;
  `applyLens(w, lens, band = null)` sets `w.colors`/`w.rgb`; exports `WATER = -1`, `FOREIGN = -2`.
* `camera.js`: `Camera` with `fit()`, `toScreen()`, `toWorld()`, `zoomAt()`, `panBy()`, `centerOn()`, `flyTo(x, y, scale, ms)`,
  `step(dt) → bool stillMoving`, `view()`.
* `render/*`: map drawing and banners. `main.js` owns input, state and wiring. `ui/*` owns DOM panels.
* The `state` object (owned by `main.js`, read by `render/*`): `cities`, `lens` (a lenses.json lens or null = terrain),
  `band` (`[t0, t1]` in normalised lens units 0..1, or null: cells outside are dimmed, see `applyLens`), `hoverCell`,
  `selectedCity` (a city object or null), `selectedState` (a state index, abbr, fips or `{index|abbr|fips}`, or null;
  resolved with `world.js` `stateIndex(w, ref)`), `showResources`.
* `render/snapshot.js`: `renderToCanvas(target, cam, w, state, nation, opts) → {cam, hits}` draws a full frame off-screen
  (share images, OG cards) without touching the on-screen cache. `target` is a canvas, OffscreenCanvas or 2D context;
  `opts`: `banners = true`, `overlay = true`, `dpr = 1`, `fit = "contain"|"cover"|"same"`, or an explicit `scale`, `x`, `y`.

## Browser extension API (window.__app; main.js "extension API", app/api.js)

Extensions live in `web/js/ext/<name>/index.js` and export `install(app)`. usaciv's `cityView`, `advisors` and `layers`
are still in the tree but **switched off** in rdciv (`MODULES = []` in `ext/index.js`): they need US data files this map
does not have, and the sections below that mention them describe usaciv. The API:

**Data.**
* `app.data.<name>`: the core files (`world`, `cities`, `states`, `nation`, `lenses`, `resources`, `sources`) are loaded
  before anything runs. Optional files: `undefined` until loaded, `null` when missing (404) or invalid.
* `app.loadData(name) → Promise<data | null>`: loads `data/<name>.json` once (cached promise; later calls return the same
  promise) and sets `app.data[name]`. Emits `"data"` `{name, data}` when it arrives. `infrastructure`, `military`,
  `wonders`, `trade` are requested automatically right after the first frame; `citizens`, `districts`, `disasters` (and
  `counties`) only when something calls `loadData`. `app.loadCounties()` = `app.loadData("counties")`.

**Static map layers** (art that belongs in the cached map, drawn once per cache render):

```js
const off = app.registerStaticLayer({
  id: "roads",                 // unique; registering the same id again replaces the layer
  z: 55,                       // where it draws among the built-in steps (app.layerZ / render/map.js Z)
  draw(ctx, vp, w, o) {},      // required. ctx starts in world km (saved/restored around the call)
  visible() { return on; },    // optional; false = not drawn, not hit-tested (part of the cache key)
  sig() { return "v1"; },      // optional; any string that changes when the art must re-render (cache key)
  minRpx: 6, maxRpx: Infinity, // optional zoom range in hex radius css px (drawn when minRpx <= Rpx < maxRpx)
  hit(xKm, yKm, Rpx) { return item | null; },   // optional hover / click test, pointer in world km
  tooltip(item) { return "<b>html</b>" | {text: "plain"} | null; },  // optional; a string is HTML: escape data yourself
  click(item, ev) { return true; },             // optional; true consumes the click (see below)
  warm(ctx, vp, w, o) {},      // optional; paint sprites for vp's zoom in idle time (stamps may land anywhere)
  snapshot: true,              // default true: drawn into share images too
});
off();   // or app.unregisterStaticLayer("roads" | layer)
```

* `o` = `{Rpx, s, dpr, lod, lens, selectedCity, showResources, snapshot, app, cells, range: {r0, r1, c0, c1},
  world(), screen(), toScreen(x, y) → [css px]}`. `cells` are the visible cell indices; `o.screen()` switches ctx to
  screen css px of the cache canvas (use `o.toScreen`), `o.world()` back. Use sprites (`render/art/sprites.js`
  getSprite/drawSprite) for anything richer than a few paths.
* Built-in z steps: `WATER 10`, `LAND 20` (land tiles), `GRID 30`, `GLYPHS 40` (terrain), `RIVERS_BORDERS 50`, `CITIES 60`
  (city tiles), `FOG 70` (edge mist), `RESOURCES 80` (screen-space icons), `LABELS 90` (state names). A layer with z
  between two steps draws after the lower one; equal to a step = right after it. Suggested slots: 45 terrain
  improvements, **55 roads and rail**, 58 restricted ground / protected land hatching, **65 sites** (ports, airports,
  forts, wonders, plaques), **85 trade routes** (above resources, under state names).
* The cache key includes every layer's id, `visible()` and `sig()`, so toggling or restyling re-renders the cache and
  nothing else does. Errors in `draw`/`hit`/`sig`/... are logged once per layer and the layer is skipped.
* **Performance**: nothing may animate continuously (an idle map draws no frames); keep each layer under ~3 ms per cache
  render at typical zooms (time it with `drawStatic(..., {layers: app.staticLayers(), timings: T})`: it reports
  `layer:<id>`); precompute geometry once (not per draw); cull to `vp`.
* `app.staticLayers()` lists the registered layers; `app.hitLayer(mx, my)` (screen css px) → `{layer: id, item} | null`.

**Hover and click.** The hover tooltip asks the layers (highest z first, only those drawn at the current zoom) after the
city banners: the first non-null `hit()` wins and its `tooltip(item)` is shown (the cell tooltip otherwise). The
`"hover"` event payload is `{cell, city, resource, x, y, layer, item}` (`layer` = id or null). A click builds
`ev = {cell, city, resource, state, x, y, pointerType, layer, item}`; outside a mode the layer's `click(item, ev)` goes
first (true consumes it), then the `"mapclick"` handlers, then the default (select city/state). While a mode is active
(City View, advisors) the `"mapclick"` handlers go first and the layer's `click` only after them.

**Map toggles.** `app.ui.addMapToggle({id, label, icon, get() → bool, set(on), title?, default?}) → remove()`: a switch
in the "Map" menu next to the Resources toggle in the lens dock (one button + a small menu, so it fits phones). `set` is
yours (flip the state your layer's `visible()` reads); main redraws. The hash key `layers` lists the switches that are on
(`#layers=roads,rail,military`, `layers=none`) and is written only while some switch differs from its default; switches
added after load are set from it, and ids whose extension has not loaded yet stay in the URL. `app.ui.mapToggles()` →
`[{id, label, on}]`. `app.ui.setMapToggle(id, on) → bool` switches one from code exactly as the menu would (redraw,
hash), e.g. an advisor's "show roads, rail and forts" button; false if no toggle has that id (yet).

**URL.** Core keys: `lens`, `city` (a cities.json id such as `25-santiago`), `state`, `at`, plus extension keys (`advisor`, `layers`, ...).
* `#state=` accepts a province code (`25`), this map's abbreviation (`ST`, `st`) or a province name (`Santiago`); a link keeps the form it
  was opened with.
* `at=x,y,z`: `x`, `y` = the map-km point at the centre of the screen (rounded), and `z` = **log2(camera scale ÷
  home-fit scale)**, the zoom relative to the "whole country fits" view: `0` = home framing, `1` = twice as close,
  negative = zoomed out past it. It is relative so a link frames the same area on any screen size; it is *not* the
  absolute scale (css px per km) that `app.flyTo(x, y, scale)` and `camera.scale` use. Convert with
  `scale = fitScale × 2^z`. `at` is written only once the user (or an extension) has moved the camera.
* When the hash is written: during a fly-to the link names the **destination** right away (within one 350 ms debounce
  of the flight starting); after a pan or wheel zoom it catches up 350 ms after the camera settles; `app.setMode`
  writes it on the next task. Lens, selection and mode changes push a history entry (Back undoes them); camera moves
  replace the current one. `app.hash.flush()` writes immediately (Share calls it before copying).

**Optional state and debug handles** (not data contracts; don't rely on them from other extensions without asking):
* `state.cityBadges`: an optional `Map<city id, {label, color: "#rrggbb"}>` that `render/banners.js` reads to draw a
  city-type tab on banners that show their yield row. Filled by `ext/cityView` from districts.json; absent = no tabs.
* `app.cityView.model`: read-only getter on the City View's current model (debugging).
* `app.mapArt = {model, on, layers}`: added by `ext/layers` for debugging. `model` holds `installations`, `ports`,
  `airports`, `wonders`, each item `{data (the json row), cell, x, y}`. The layers' hit items have the shape
  `{kind: "fort"|"range"|"port"|"airport"|"wonder"|"route", data}` (route items: `data.route` with `a`/`b`); the
  advisors rely on that shape for map-to-dashboard links, so keep it.

**Who reads which fields.** The advisors read every counties.json column after `cell`, military.json `states`, districts.json
`cities` and `counties`, and citizens.json `cities`; the City View reads citizens.json, districts.json, military.json
`cities`, trade.json zones and infrastructure.json `cbsa`. Update `web/js/ext/advisors` and `web/js/ext/cityView`
when renaming a field in those files.

**Lenses.** Legend ticks print numbers only (plus short units: %, $, min, /km²); a longer `unit` is printed once under
the ticks, so keep `unit` a plain phrase ("adherents per 100 residents"), not part of the number. `lens.note` is shown in the legend; `format: "category"` lenses get a swatch legend (see lenses.json).
