import { css } from "../color.js";
import { esc, popShort } from "../format.js";
import { isCapital } from "../world.js";
import { t } from "../i18n.js";
import { profileSections, landSection, popLine, showPanel } from "./infoPanel.js";

/**
 * Opens the panel for province `idx` (index into world.json states / states.json).
 * ctx: {w, nation, states (states.json or null), cities, municipalities, onClose, onPedia, onCity(city)}
 */
export function openStatePanel(idx, ctx) {
  const { w, nation } = ctx;
  const n = nation.nation;
  const geo = w.raw.states[idx] || {};
  let st = ctx.states?.[idx];
  if (st && geo.fips && st.fips && st.fips !== geo.fips) st = ctx.states.find((s) => s.fips === geo.fips);
  st = st || { ...geo };
  const name = st.name || geo.name || t("Province");
  const abbr = st.abbr || geo.abbr || "";
  const count = ctx.states?.length || w.raw.states.length;

  const cities = (ctx.cities || []).filter((c) => (c.states || []).includes(abbr));
  const cityRows = cities.length
    ? `<div class="city-list">${cities
        .slice(0, 12)
        .map((c) => `<button class="city-row" data-city="${esc(c.id)}" title="${esc(c.full || c.name)}">
            <span class="cr-name">${isCapital(c) ? "★ " : ""}${esc(c.name)}</span>
            <span class="cr-pop">${popShort(c.population)}</span><span class="cr-go" aria-hidden="true">›</span></button>`)
        .join("")}</div>`
    : "";

  showPanel({
    kind: "state",
    kindLabel: t("Province"),
    stripe: css(w.stateColor[idx] || [190, 190, 190]),
    title: name,
    sub: `${esc(t("{n} hexes", { n: st.hexes ?? "–" }))} · ${esc(t("Municipalities"))}: ${cities.length}`,
    headExtra: st.population != null ? popLine(st) : "",
    sections: [
      ...profileSections(st, n, { ranks: st.ranks, rankOf: count, rankTip: t("Rank among the {n} provinces (1 = highest)", { n: count }) }),
      landSection(st.land),
      cityRows && { title: t("Largest municipalities"), html: cityRows },
    ],
    foot: `${esc(t("Source: ONE, X Censo Nacional de Población y Vivienda 2022. Ranks are among the {n} provinces (1 = highest).", { n: count }))}
      ${esc(t("Land cover: ESA WorldCover 2021."))}`,
    onClose: ctx.onClose,
    onPedia: ctx.onPedia,
    wire(panel) {
      panel.querySelectorAll("[data-city]").forEach((b) => {
        b.onclick = () => {
          const c = ctx.cities.find((x) => x.id === b.dataset.city);
          if (c) ctx.onCity(c);
        };
      });
    },
  });
}
