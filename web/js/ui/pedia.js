// The Almanac: what every number means and exactly where it comes from. Pages are written in both languages.
import { resolveTables } from "../terrain.js";
import { esc } from "../format.js";
import { icon, glyph } from "./icon.js";
import { LANG, LOCALE, t } from "../i18n.js";

const COVER_ICON = { forest_deciduous: "l-forest", forest_evergreen: "l-forest", forest_mixed: "l-forest", cropland: "l-farmland", pasture: "l-farmland", urban: "l-developed" };
const es = LANG === "es";
const tx = (spanish, english) => (es ? spanish : english);

export function initPedia(data) {
  const modal = document.getElementById("pedia");
  const card = modal.querySelector(".modal-card");
  const nav = document.getElementById("pedia-nav");
  const body = document.getElementById("pedia-body");
  const srcName = (id) => data.sources?.find((s) => s.id === id)?.title || id || "";
  const n = data.nation?.nation || {};
  const g = data.world.grid;
  let restoreFocus = null;

  const h2 = (ic, fb, text) => `<h2>${icon(ic, fb, { size: 24 })}<span>${esc(text)}</span></h2>`;
  const num = (v) => (Number.isFinite(v) ? v.toLocaleString(LOCALE) : "–");

  // id → [title, render]
  const pages = {
    about: [tx("Sobre este mapa", "About this map"), () => `
      ${h2("pedia", "📖", tx("Sobre este mapa", "About this map"))}
      ${tx(`<p>La República Dominicana en ${g.cols}×${g.rows} hexágonos de ${g.radius * 2} km de punta a punta, a partir del
        Censo 2022 de la ONE, la elevación de ETOPO 2022 y la cobertura del suelo de ESA WorldCover. Todas las fuentes
        están en <i>Fuentes</i>.</p>
        <h4>Hexágonos</h4>
        <p>Cada hexágono es de la provincia y el municipio que quedan bajo su centro. Su relieve depende de la elevación en
        él y en sus vecinos; su color, del tipo de suelo que más tierra ocupa. Más en <i>Terreno</i>.</p>
        <h4>Pueblos</h4>
        <p>Cada pueblo es uno de los ${n.municipalities ?? 158} municipios del censo, dibujado en su cabecera. Sus cifras son
        las del municipio completo, zona rural incluida.</p>`,
      `<p>The Dominican Republic in ${g.cols}×${g.rows} hexes, ${g.radius * 2} km corner to corner, built from ONE's 2022
        census, ETOPO 2022 elevation and ESA WorldCover land cover. Every source is listed under <i>Sources</i>.</p>
        <h4>Hexes</h4>
        <p>Each hex belongs to the province and municipality under its centre. Its relief depends on the elevation in it and
        its neighbours; its colour, on the land cover that takes up most of its land. More under <i>Terrain</i>.</p>
        <h4>Towns</h4>
        <p>Each town is one of the census's ${n.municipalities ?? 158} municipalities, drawn at its head town (cabecera). Its
        figures are the whole municipality's, rural areas included.</p>`)}
      <h4>${esc(t("Controls"))}</h4>
      <table>${(es ? [
        ["Moverse", "Arrastrar, flechas o WASD"], ["Acercar", "Rueda, +/– o doble clic"],
        ["Abrir un pueblo o una provincia", "Clic"], ["Buscar", "/ o ⌘K"], ["Cambiar de lente", "L"],
        ["Ver todos los atajos", "?"], ["Cerrar", "Esc"],
      ] : [
        ["Pan", "Drag, arrow keys or WASD"], ["Zoom", "Scroll, +/– or double-click"],
        ["Open a town or a province", "Click"], ["Search", "/ or ⌘K"], ["Next lens", "L"],
        ["All shortcuts", "?"], ["Close", "Esc"],
      ]).map(([what, how]) => `<tr><td class="nm"><b>${what}</b></td><td>${how}</td></tr>`).join("")}</table>
      <p>${tx(`La dirección de la página guarda el lente, la selección y la vista, así que quien abra el enlace ve lo mismo
        que tú. <i>Compartir</i> lo copia o descarga una imagen.`,
        `The page address keeps the lens, selection and view, so anyone who opens the link sees what you see. <i>Share</i>
        copies it or downloads a picture.`)}</p>`],

    census: [tx("Censo 2022", "Census 2022"), () => `
      ${h2("pop", "👥", tx("Censo 2022", "Census 2022"))}
      <p>${tx(`Las cifras de población son del <b>X Censo Nacional de Población y Vivienda 2022</b> de la Oficina Nacional
        de Estadística (ONE): ${num(n.population)} residentes en ${num(n.households)} hogares.`,
        `Population figures are from the <b>X Censo Nacional de Población y Vivienda 2022</b> (the 10th national census of
        population and housing) by the Oficina Nacional de Estadística (ONE): ${num(n.population)} residents in
        ${num(n.households)} households.`)}</p>
      <table>
        <tr><td class="nm"><b>${esc(t("Urban residents"))}</b></td><td>${tx("Residentes en zonas que el censo clasifica como urbanas.", "Residents of zones the census classes as urban.")}</td></tr>
        <tr><td class="nm"><b>${esc(t("Used the internet"))}</b></td><td>${tx("Personas de 5 años o más que usaron internet en los tres meses anteriores al censo, entre quienes respondieron.", "People aged 5+ who used the internet in the three months before the census, among those who answered.")}</td></tr>
        <tr><td class="nm"><b>${esc(t("University"))}</b></td><td>${tx("Personas de 3 años o más cuyo nivel más alto (en curso o alcanzado) es universitario o superior.", "People aged 3+ whose highest level of schooling (attending or attended) is university or higher.")}</td></tr>
        <tr><td class="nm"><b>${esc(t("No schooling"))}</b></td><td>${tx("Personas de 3 años o más que nunca asistieron a la escuela, ni al preescolar.", "People aged 3+ who never attended school, pre-school included.")}</td></tr>
        <tr><td class="nm"><b>${esc(t("Mains water in the home"))}</b></td><td>${tx("Hogares con agua del acueducto dentro de la vivienda.", "Households with water from the public mains piped inside the home.")}</td></tr>
        <tr><td class="nm"><b>${esc(t("People per household"))}</b></td><td>${tx("Población ÷ hogares.", "Population ÷ households.")}</td></tr>
      </table>
      <h4>${tx("Municipios nuevos", "New municipalities")}</h4>
      <p>${tx(`El censo cuenta 158 municipios, pero el archivo oficial de límites (2021) tiene 155: San Víctor, Matanzas y
        Baitoa aún no tienen polígono propio. En el mapa se dibujan en su cabecera, y sus residentes se reparten por los
        hexágonos del municipio del que salieron (Moca, Baní y Santiago).`,
        `The census counts 158 municipalities, but the official boundary file (2021) has 155: San Víctor, Matanzas and Baitoa
        have no polygon of their own yet. The map draws them at their head town, and spreads their residents over the hexes of
        the municipality they came from (Moca, Baní and Santiago).`)}</p>`],

    provinces: [tx("Provincias", "Provinces"), () => `
      ${h2("terrain", "🗺️", tx("Provincias", "Provinces"))}
      <p>${tx(`Las ${n.provinces ?? 32} provincias incluyen el Distrito Nacional. Las cifras de una provincia son los totales
        del censo para toda ella, zona rural incluida. Para abrir una, haz clic en cualquiera de sus hexágonos de tierra.`,
        `The ${n.provinces ?? 32} provinces include the Distrito Nacional. A province's figures are the census totals for all
        of it, rural areas included. Click any of its land hexes to open it.`)}</p>
      <p>${tx(`Los <b>puestos</b> («n.º 3 de 32») comparan las ${n.provinces ?? 32} provincias; el n.º 1 tiene el valor más
        alto. La superficie es la tierra dentro de los límites de la ONE (${num(Math.round(n.area_km2 ?? 0))} km² en total).`,
        `<b>Ranks</b> ("#3 of 32") compare the ${n.provinces ?? 32} provinces; #1 has the highest value. Area is the land
        inside ONE's boundaries (${num(Math.round(n.area_km2 ?? 0))} km² in all).`)}</p>
      <p>${tx(`Los códigos de provincia son los números ISO 3166-2:DO; las abreviaturas de los rótulos son de este mapa.`,
        `Province codes are the ISO 3166-2:DO numbers; the abbreviations on the labels are this map's own.`)}</p>`],

    terrain: [tx("Terreno", "Terrain"), () => {
      const tb = data.w?.tables || resolveTables(data.world.tables);
      const row = (x) => `<tr><td class="nm">${x.color ? `<span class="swatch" style="background:${esc(x.color)}"></span>` : ""}${
        COVER_ICON[x.key] ? icon(COVER_ICON[x.key], "", { size: 15 }) + " " : ""}<b>${esc(x.name)}</b></td><td>${esc(x.rule || "")}</td></tr>`;
      return `
      ${h2("terrain", "🗺️", tx("Terreno", "Terrain"))}
      <p>${tx(`El mapa usa la proyección Albers de áreas iguales, así que todos los hexágonos cubren la misma superficie.`,
        `The map uses the Albers equal-area projection, so every hex covers the same ground area.`)}</p>
      <p>${tx(`La elevación sale del modelo ETOPO 2022 de la NOAA, muestreado cada 30 segundos de arco (~0,9 km). El relieve
        de un hexágono depende de la elevación media y de la rugosidad (desviación estándar) de las muestras en él y en sus
        seis vecinos; el sombreado viene de las diferencias de altura con los hexágonos vecinos, con luz del noroeste.`,
        `Elevation comes from NOAA's ETOPO 2022 model, sampled every 30 arc-seconds (~0.9 km). A hex's relief depends on the
        mean elevation and roughness (standard deviation) of the samples in it and its six neighbours; shading comes from
        elevation differences with neighbouring hexes, lit from the north-west.`)}</p>
      <h4>${icon("l-forest", "🌲", { size: 16 })} ${esc(t("Land cover"))}</h4>
      <p>${tx(`El color de cada hexágono es el grupo de cobertura que más tierra ocupa en él, según ESA WorldCover 2021. Los
        símbolos pequeños muestran la mezcla: los árboles crecen con la proporción de bosque, y los campos, juncos, matorrales y
        matas de hierba marcan cultivos, humedales, matorral y pastos.`,
        `The base colour of each hex is the land-cover group that covers most of its land, from ESA WorldCover 2021. Small symbols
        show the mix: trees scale with the forest share, and fields, reeds, shrubs and grass tufts mark cropland, wetland,
        scrub and grassland.`)}</p>
      <table>${tb.cover.filter((x) => x.id > 0 && x.rule).map(row).join("")}</table>
      <h4>${tx("Relieve", "Relief")}</h4>
      <table>${tb.relief.filter((x) => x.rule).map(row).join("")}</table>
      <h4>${icon("r-hydro", "💧", { size: 16 })} ${esc(t("Water"))}</h4>
      <table>${tb.water.filter((x) => x.id > 0 && x.rule).map(row).join("")}</table>
      <p>${tx(`Los ríos son los ríos con nombre de OpenStreetMap de 25 km o más.`, `Rivers are OpenStreetMap's named rivers of 25 km or longer.`)}</p>
      <h4>${tx("Más allá de la frontera", "Beyond the border")}</h4>
      <p class="muted">${tx(`Haití aparece bajo una niebla ligera, como contexto. Sus hexágonos no tienen cobertura del suelo
        ni datos del censo.`, `Haiti is drawn under a light fog for context. Its hexes have no land cover or census data.`)}</p>`;
    }],

    lenses: [t("Lenses"), () => `
      ${h2("layers", "▤", t("Lenses"))}
      <p>${tx(`Los lentes vuelven a colorear el mapa según una sola medida. Los del censo se construyen por municipio: cada
        hexágono toma el valor del municipio bajo su centro. La densidad reparte a los residentes rurales de cada municipio
        según el área y a los urbanos según lo construido, así que los pueblos destacan. Los lentes de tierra miden la
        cobertura dentro de cada hexágono.`,
        `Lenses recolour the map by one measure. The census lenses are built per municipality: each hex takes the value of the
        municipality under its centre. Density spreads each municipality's rural residents by area and its urban residents by
        built-up land, so towns stand out. The land lenses measure the cover inside each hex.`)}</p>
      <p>${tx(`Los colores de cada lente van del percentil 2 al 98 de los hexágonos; los valores fuera de ese rango toman el
        color del extremo. La leyenda muestra cuántos hexágonos caen en cada valor: pasa el cursor o arrastra sobre ella para
        ver solo ese rango en el mapa.`,
        `Each lens's colours span the 2nd to 98th percentile of hexes; values beyond take the end colour. The legend shows how
        many hexes fall at each value: hover or drag on it to show only that range on the map.`)}</p>
      ${(data.lenses.groups || [{ id: null, name: "" }]).map((gr) => {
        const ls = data.lenses.lenses.filter((l) => !gr.id || l.group === gr.id);
        if (!ls.length) return "";
        return `${gr.name ? `<h3 class="grp">${icon(`g-${gr.id}`, "", { size: 16 })} ${esc(gr.name)}</h3>` : ""}${ls.map((l) => `
          <div class="lens-entry"><div class="le-ic">${glyph(l, 26)}</div><div>
          <h4>${esc(l.name)}</h4><p>${esc(l.description)}<br>
          <i class="le-ramp" style="background:linear-gradient(90deg, ${(l.ramp || []).map(esc).join(",")})"></i>
          <span class="muted">${tx("Escala", "Scale")}: ${esc(l.scale === "log" ? tx("logarítmica", "log") : tx("lineal", "linear"))}, ${
            l.format === "pct" ? `${Math.round(l.domain[0] * 100)}–${Math.round(l.domain[1] * 100)}%` : `${num(l.domain[0])}–${num(l.domain[1])}`} ${esc(l.unit || "")}${
            l.higher_is === "good" ? ` · ${tx("más alto es mejor", "higher is better")}` : l.higher_is === "bad" ? ` · ${tx("más alto es peor", "higher is worse")}` : ""}${
            l.source ? " · " + esc(srcName(l.source)) : ""}</span></p></div></div>`).join("")}`;
      }).join("")}`],

    sources: [tx("Fuentes", "Sources"), () => `
      ${h2("pedia", "📖", tx("Fuentes", "Sources"))}
      ${data.sources.map((s) => `
        <h4>${esc(s.title)}</h4>
        <p>${esc(s.description)}<br>
        <span class="muted">${esc(s.publisher)} · ${esc(s.license)}${s.vintage ? " · " + esc(s.vintage) : ""} ·
        <a href="${esc(s.homepage)}" target="_blank" rel="noopener">${tx("sitio", "homepage")}</a></span></p>
        <table>${(s.files || []).map((f) => `<tr><td><code>${esc(f.url)}</code></td><td class="muted" style="white-space:nowrap">${esc((f.retrieved || "").slice(0, 10))}<br>${((f.bytes || 0) / 1e6).toFixed(1)} MB</td></tr>`).join("")}</table>`).join("")}`],

    credits: [tx("Créditos", "Credits"), () => `
      ${h2("pedia", "📖", tx("Créditos", "Credits"))}
      <p>${tx(`rdciv está hecho a partir de <a href="https://karpathy.ai/usaciv" target="_blank" rel="noopener">usaciv</a>,
        el mapa de Estados Unidos de Andrej Karpathy, publicado con licencia MIT. El código de rdciv sigue bajo la misma licencia.`,
        `rdciv is built from <a href="https://karpathy.ai/usaciv" target="_blank" rel="noopener">usaciv</a>, Andrej Karpathy's
        map of the United States, published under the MIT licence. rdciv's code stays under the same licence.`)}</p>
      <h4>${tx("Datos", "Data")}</h4>
      <ul>
        <li>${tx("Población", "Population")}: © Oficina Nacional de Estadística (ONE), X Censo Nacional de Población y Vivienda 2022.</li>
        <li>${tx("Límites", "Boundaries")}: ONE, ${tx("distribuidos por", "distributed by")} OCHA (COD-AB), CC BY-IGO 3.0.</li>
        <li>${tx("Cobertura del suelo", "Land cover")}: © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium, CC BY 4.0.</li>
        <li>${tx("Ríos", "Rivers")}: © ${tx("colaboradores de", "")} OpenStreetMap${tx("", " contributors")}, ODbL 1.0.</li>
        <li>${tx("Cabeceras", "Head towns")}: GeoNames, CC BY 4.0.</li>
        <li>${tx("Elevación", "Elevation")}: NOAA ETOPO 2022, ${tx("dominio público", "public domain")}.</li>
        <li>${tx("Haití, lagos", "Haiti, lakes")}: Natural Earth, ${tx("dominio público", "public domain")}.</li>
      </ul>`],
  };

  const show = (id) => {
    if (!pages[id]) id = "about";
    body.innerHTML = pages[id][1]();
    body.scrollTop = 0;
    nav.querySelectorAll("button").forEach((b) => {
      const on = b.dataset.page === id;
      b.classList.toggle("active", on);
      b.setAttribute("aria-current", on ? "page" : "false");
    });
  };
  nav.innerHTML = `<div class="hd">${esc(t("Almanac"))}</div>` + Object.entries(pages).map(([id, [title]]) => `<button data-page="${id}">${esc(title)}</button>`).join("");
  nav.onclick = (e) => {
    const b = e.target.closest("button[data-page]");
    if (b) show(b.dataset.page);
  };
  const close = () => {
    if (modal.hidden) return;
    modal.hidden = true;
    if (restoreFocus && document.contains(restoreFocus)) restoreFocus.focus();
    restoreFocus = null;
  };
  modal.onclick = (e) => {
    if (e.target === modal || e.target.closest("[data-close]")) close();
  };
  // Keep Tab inside the dialog.
  modal.addEventListener("keydown", (e) => {
    if (e.key !== "Tab") return;
    const f = [...card.querySelectorAll("button, a[href], [tabindex]:not([tabindex='-1'])")].filter((x) => x.offsetParent);
    if (!f.length) return;
    const first = f[0], last = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  });

  return {
    open(page = "about") {
      if (modal.hidden) restoreFocus = document.activeElement;
      show(page);
      modal.hidden = false;
      (nav.querySelector("button.active") || card.querySelector("[data-close]"))?.focus();
    },
    close,
    get isOpen() {
      return !modal.hidden;
    },
  };
}
