import { css } from "../color.js";
import { esc } from "../format.js";
import { isCapital } from "../world.js";
import { t } from "../i18n.js";
import { profileSections, landSection, popLine, showPanel, hidePanel } from "./infoPanel.js";

/**
 * A municipality, drawn at its head town (cities.json). Its land cover comes from its boundary polygon's record in
 * municipalities.json, which also says when the polygon holds municipalities created after the boundary file.
 * ctx: {w, nation, cities, municipalities, onClose, onPedia, onState(stateIndex)}
 */
export function openCityPanel(city, ctx) {
  const { w, nation } = ctx;
  const n = nation.nation;
  const owner = city.cell != null ? w.raw.owner[city.cell] : -1;
  const col = css(w.stateColor[owner] || [190, 190, 190]);
  const pIdx = w.raw.states.findIndex((s) => s.abbr === (city.states || [])[0]);
  const prov = pIdx >= 0 ? w.raw.states[pIdx] : null;
  const poly = ctx.municipalities?.find((m) => m.geoid === city.municipality) || null;
  const count = ctx.cities?.length || 0;

  const chip = prov
    ? `<div class="chips"><button class="chip" data-state="${pIdx}" title="${esc(t("Open {name}", { name: prov.name }))}">${esc(prov.name)}</button></div>`
    : "";
  const seat = city.seat && city.seat !== city.name ? `<div class="muted">${esc(t("Head town: {s}", { s: city.seat }))}</div>` : "";
  // San Víctor, Matanzas and Baitoa have no polygon of their own yet: their land is drawn as part of the parent's.
  const merged = poly && poly.name !== city.name && poly.includes?.length > 1
    ? `<p class="muted">${esc(t("{name} is newer than the 2021 boundary file: on the map its land is part of {p}.", { name: city.name, p: poly.name }))}</p>`
    : "";

  showPanel({
    kind: "city",
    kindLabel: t("Municipality"),
    stripe: col,
    title: city.name,
    titleHtml: `${isCapital(city) ? `<span class="cap" title="${esc(t("National capital"))}">★</span> ` : ""}${esc(city.name)}`,
    sub: `${seat}${chip}`,
    headExtra: popLine(city),
    sections: [
      ...profileSections(city, n, {
        ranks: city.ranks, rankOf: count, area: false,
        rankTip: t("Rank among the {n} municipalities (1 = highest)", { n: count }),
      }),
      poly && !merged ? landSection(poly.land) : null,
    ],
    foot: `${merged}${esc(t("Figures are the whole municipality's (its town and its countryside), from the 2022 census."))}
      ${esc(t("Source: ONE, X Censo Nacional de Población y Vivienda 2022. Ranks are among the {n} municipalities (1 = highest).", { n: count }))}`,
    onClose: ctx.onClose,
    onPedia: ctx.onPedia,
    wire(panel) {
      panel.querySelectorAll("[data-state]").forEach((b) => (b.onclick = () => ctx.onState(+b.dataset.state)));
    },
  });
}

export const closeCityPanel = hidePanel;
