// Two languages: Spanish (the default) and English. ?lang=en|es picks one and is remembered.
//
//   t("Search cities")              → "Buscar ciudades" in Spanish, the key itself in English
//   t("{n} of {m}", {n: 3, m: 32})  → placeholders are filled in either language
//   L(lens, "name")                 → lens.name_es in Spanish when the data has it, else lens.name
//
// The keys are the English text, so a string without a translation still reads (in English) rather than breaking.

const KEY = "rdciv.lang";
const SUPPORTED = ["es", "en"];

function pick() {
  const q = new URLSearchParams(location.search).get("lang");
  if (SUPPORTED.includes(q)) {
    try { localStorage.setItem(KEY, q); } catch { /* private mode */ }
    return q;
  }
  try {
    const saved = localStorage.getItem(KEY);
    if (SUPPORTED.includes(saved)) return saved;
  } catch { /* private mode */ }
  return "es";
}

export const LANG = pick();
export const LOCALE = LANG === "es" ? "es-DO" : "en-US";

const ES = {
  // page and top bar
  "Dominican Republic": "República Dominicana",
  "The Dominican Republic as a strategy-game map": "La República Dominicana como mapa de juego de estrategia",
  "Hex map of the Dominican Republic": "Mapa de hexágonos de la República Dominicana",
  "Surveying the land…": "Explorando el territorio…",
  "Could not load the map data ({e}).": "No se pudieron cargar los datos del mapa ({e}).",
  "Search provinces & towns": "Provincias y pueblos",  // the search icon says "search"; the long form was cut off
  "Search": "Buscar",
  "Search provinces and towns (/ or Ctrl K)": "Buscar provincias y pueblos (/ o Ctrl K)",
  "Search results": "Resultados de la búsqueda",
  "Share": "Compartir",
  "Share this view": "Compartir esta vista",
  "Share: copy a link or download an image": "Compartir: copiar un enlace o descargar una imagen",
  "Keyboard and mouse help": "Ayuda de teclado y ratón",
  "Help (?)": "Ayuda (?)",
  "Almanac": "Almanaque",
  "Open the Almanac": "Abrir el Almanaque",
  "What every number means and where it comes from": "Qué significa cada número y de dónde sale",
  "Close the Almanac": "Cerrar el Almanaque",
  "Almanac pages": "Páginas del Almanaque",
  "National figures": "Cifras nacionales",
  "Census {y}": "Censo {y}",
  "Details": "Detalles",
  "Map lenses": "Lentes del mapa",
  "Choose a lens": "Elige un lente",
  "Lens legend": "Leyenda del lente",
  "Minimap: click to jump": "Minimapa: haz clic para saltar",
  "Show the minimap": "Mostrar el minimapa",
  "Hide the minimap": "Ocultar el minimapa",
  "Link copied": "Enlace copiado",
  // national stats (top bar)
  "Population": "Población",
  "Urban": "Urbana",
  "Internet": "Internet",
  "Area": "Superficie",
  "Residents counted by the census.": "Residentes contados por el censo.",
  "Share of residents living in urban zones.": "Proporción de residentes que viven en zonas urbanas.",
  "Share of people aged 5+ who used the internet in the 3 months before the census.": "Proporción de personas de 5 años o más que usaron internet en los 3 meses anteriores al censo.",
  "Click for the report.": "Haz clic para ver el informe.",
  "Open the report": "Abrir el informe",
  // tooltip
  "{n} people": "{n} habitantes",
  "{n} m deep": "{n} m de profundidad",
  "Water": "Agua",
  "Land": "Tierra",
  "Haiti (not mapped)": "Haití (fuera del mapa)",
  "Click to open the city": "Haz clic para abrir el municipio",
  "Click to open {name}": "Haz clic para abrir {name}",
  // panels
  "Province": "Provincia",
  "Municipality": "Municipio",
  "Close panel (Esc)": "Cerrar el panel (Esc)",
  "Close (Esc)": "Cerrar (Esc)",
  "National capital": "Capital de la nación",
  "Head town: {s}": "Cabecera: {s}",
  "People": "Población",
  "Daily life": "Vida diaria",
  "Knowledge": "Conocimiento",
  "Land cover": "Cobertura del suelo",
  "Municipalities": "Municipios",
  "Largest municipalities": "Municipios más poblados",
  "Density": "Densidad",
  "Urban residents": "Residentes urbanos",
  "Used the internet": "Usó internet",
  "University": "Universitarios",
  "No schooling": "Sin instrucción",
  "Mains water in the home": "Acueducto en la vivienda",
  "Households": "Hogares",
  "People per household": "Personas por hogar",
  "Forest": "Bosque",
  "Crops": "Cultivos",
  "Grassland & pasture": "Pastos",
  "Scrub": "Matorral",
  "Built-up": "Construido",
  "Wetland": "Humedales",
  "{n} men · {m} women": "{n} hombres · {m} mujeres",
  "#{r} of {n}": "n.º {r} de {n}",
  "Rank among the {n} provinces (1 = highest)": "Lugar entre las {n} provincias (1 = el más alto)",
  "Rank among the {n} municipalities (1 = highest)": "Lugar entre los {n} municipios (1 = el más alto)",
  "DR {v}": "RD {v}",
  "Dominican Republic: {v}": "República Dominicana: {v}",
  "{name} is newer than the 2021 boundary file: on the map its land is part of {p}.": "{name} es más reciente que el archivo de límites de 2021: en el mapa su territorio forma parte de {p}.",
  "Figures are the whole municipality's (its town and its countryside), from the 2022 census.": "Las cifras son del municipio entero (su pueblo y su campo), del censo de 2022.",
  "Source: ONE, X Censo Nacional de Población y Vivienda 2022. Ranks are among the {n} provinces (1 = highest).": "Fuente: ONE, X Censo Nacional de Población y Vivienda 2022. Los lugares son entre las {n} provincias (1 = el más alto).",
  "Source: ONE, X Censo Nacional de Población y Vivienda 2022. Ranks are among the {n} municipalities (1 = highest).": "Fuente: ONE, X Censo Nacional de Población y Vivienda 2022. Los lugares son entre los {n} municipios (1 = el más alto).",
  "Land cover: ESA WorldCover 2021.": "Cobertura del suelo: ESA WorldCover 2021.",
  "Almanac ›": "Almanaque ›",
  "Open {name}": "Abrir {name}",
  "{n} hexes": "{n} hexágonos",
  // lenses
  "Terrain": "Terreno",
  "Lenses": "Lentes",
  "Base map": "Mapa base",
  "Other": "Otros",
  "Close lens picker": "Cerrar el selector de lentes",
  "Show the full legend": "Mostrar la leyenda completa",
  "Turn the lens off (back to terrain)": "Quitar el lente (volver al terreno)",
  "Back to terrain": "Volver al terreno",
  "Click a category to show only it": "Haz clic en una categoría para ver solo esa",
  "Showing only {x}": "Solo se muestra {x}",
  "▲ Higher is better": "▲ Más alto es mejor",
  "▲ Higher is worse": "▲ Más alto es peor",
  "Hover or drag the scale to show only that range": "Pasa el cursor o arrastra la escala para ver solo ese rango",
  "No data": "Sin datos",
  "Source": "Fuente",
  // search
  "No province or town matches “{q}”": "Ninguna provincia ni pueblo coincide con «{q}»",
  // help
  "Controls": "Controles",
  "Move": "Moverse",
  "Drag": "Arrastrar",
  "Scroll": "Rueda",
  "Pan the map": "Mover el mapa",
  "Zoom in and out": "Acercar y alejar",
  "Double-click": "Doble clic",
  "Zoom in on a spot": "Acercar un punto",
  "Two fingers": "Dos dedos",
  "Pinch to zoom, drag to pan (touch)": "Pellizca para acercar, arrastra para mover (táctil)",
  "Minimap": "Minimapa",
  "Click or drag to jump": "Clic o arrastre para saltar",
  "Explore": "Explorar",
  "Click town": "Clic en un pueblo",
  "Open its municipality": "Abrir su municipio",
  "Click land": "Clic en la tierra",
  "Open that province": "Abrir esa provincia",
  "Search provinces and towns": "Buscar provincias y pueblos",
  "Next / previous lens": "Lente siguiente / anterior",
  "Legend": "Leyenda",
  "Panels": "Paneles",
  "This help": "Esta ayuda",
  "Close help, search, Almanac, then the panel": "Cerrar la ayuda, la búsqueda, el Almanaque y luego el panel",
  "Close help": "Cerrar la ayuda",
  "The <b>Almanac</b> lists the source of every number.": "El <b>Almanaque</b> dice de dónde sale cada número.",
  "Colours span the 2nd to 98th percentile of hexes; values beyond take the end colour.": "Los colores van del percentil 2 al 98 de los hexágonos; los valores fuera de ese rango toman el color del extremo.",
  "Built on <a href=\"https://karpathy.ai/usaciv\" target=\"_blank\" rel=\"noopener\">usaciv</a> by Andrej Karpathy (MIT).": "Hecho sobre <a href=\"https://karpathy.ai/usaciv\" target=\"_blank\" rel=\"noopener\">usaciv</a> de Andrej Karpathy (MIT).",
  // share
  "Copy link": "Copiar enlace",
  "Download image": "Descargar imagen",
  "Link to this view": "Enlace a esta vista",
  "Link copied to the clipboard": "Enlace copiado al portapapeles",
  "Land cover, relief and rivers": "Cobertura del suelo, relieve y ríos",
  // reports
  "Provinces": "Provincias",
  "Close report": "Cerrar el informe",
  "Report": "Informe",
  "Highest": "Más alto",
  "Lowest": "Más bajo",
  "Show fewer": "Mostrar menos",
  "Show all {n}": "Mostrar los {n}",
  "Rankings": "Clasificación",
  "Largest": "Mayores",
  "People per km² of the province's land.": "Habitantes por km² de superficie de la provincia.",
  "people": "habitantes",
  "See it on the map: {name} lens": "Verlo en el mapa: lente {name}",
  "Areas": "Territorios",
  "Source code: <a href=\"https://github.com/war-light/rdciv\" target=\"_blank\" rel=\"noopener\">github.com/war-light/rdciv</a>.": "Código fuente: <a href=\"https://github.com/war-light/rdciv\" target=\"_blank\" rel=\"noopener\">github.com/war-light/rdciv</a>.",
  "Saved {f}": "Guardada: {f}",
  "Highlight a range of {x} values. Hover or drag; arrow keys move the highlight, Escape clears it.": "Resalta un rango de valores de {x}. Pasa el cursor o arrastra; las flechas mueven el resaltado y Escape lo quita.",
  "all values": "todos los valores",
  "{name} selected.": "{name} seleccionado.",
  "Selection closed.": "Selección cerrada.",
  "Resources": "Recursos",
  "Copy this link:": "Copia este enlace:",
  "Drawing the map…": "Dibujando el mapa…",
  "Could not create the image in this browser.": "No se pudo crear la imagen en este navegador.",
  "All lenses (L cycles)": "Todos los lentes (L los recorre)",
  "The link in the address bar always reopens this exact view.": "El enlace de la barra de direcciones siempre vuelve a abrir esta misma vista.",
};

const DICT = { es: ES, en: {} };

export function t(key, vars) {
  let s = DICT[LANG][key] ?? key;
  if (vars) s = s.replace(/\{(\w+)\}/g, (m, k) => (k in vars ? vars[k] : m));
  return s;
}

/** A data object's field in the page's language: obj[field + "_es"] in Spanish when present, else obj[field]. */
export function L(obj, field) {
  if (!obj) return "";
  return (LANG !== "en" && obj[`${field}_${LANG}`]) || obj[field];
}

/** Copy every `<field>_<lang>` onto `<field>` in place, for each object in each list (no-op in English). */
export function localize(...lists) {
  if (LANG === "en") return;
  const suffix = `_${LANG}`;
  for (const list of lists) {
    for (const o of list || []) {
      if (!o || typeof o !== "object") continue;
      for (const k of Object.keys(o)) if (k.endsWith(suffix) && o[k] != null) o[k.slice(0, -suffix.length)] = o[k];
    }
  }
}

/** Switch language (reloads, keeping the view in the hash). */
export function setLang(lang) {
  try { localStorage.setItem(KEY, lang); } catch { /* private mode */ }
  const u = new URL(location.href);
  u.searchParams.set("lang", lang);
  location.replace(u.toString());
}

/** Fill the static page: [data-t] text, [data-t-attr="attr:key;attr:key"] attributes, <html lang>. */
export function translatePage(root = document) {
  document.documentElement.lang = LANG;
  for (const el of root.querySelectorAll("[data-t]")) el.textContent = t(el.dataset.t);
  for (const el of root.querySelectorAll("[data-t-attr]")) {
    for (const pair of el.dataset.tAttr.split(";")) {
      const [attr, key] = pair.split(":");
      if (attr && key) el.setAttribute(attr.trim(), t(key.trim()));
    }
  }
}
