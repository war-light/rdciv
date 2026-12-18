// Shared building blocks for the municipality (city) and province (state) panels; both render into #city-panel.
import { compact, esc, int, pct } from "../format.js";
import { icon } from "./icon.js";
import { t } from "../i18n.js";

const panelEl = () => document.getElementById("city-panel");
const fin = Number.isFinite;

// One "value ▲ DR value" row; `rank` adds "#3 of 32". higherIsGood: true / false / null (neutral).
export function statRow(ic, fallback, label, v, nv, fmt, higherIsGood, rank = null, rankOf = 0, rankTip = "") {
  let cmp = "";
  if (fin(v) && fin(nv) && nv !== 0) {
    const ratio = v / nv;
    const level = Math.abs(ratio - 1) < 0.03;
    const cls = level || higherIsGood == null ? "" : (higherIsGood ? ratio >= 1 : ratio <= 1) ? "good" : "bad";
    const arrow = level ? "≈" : ratio > 1 ? "▲" : "▼";
    cmp = `<span class="cmp ${cls}" title="${esc(t("Dominican Republic: {v}", { v: fmt(nv) }))}">${arrow} ${esc(t("DR {v}", { v: fmt(nv) }))}</span>`;
  }
  const rk = rank ? `<span class="rank-chip" title="${esc(rankTip)}">${esc(t("#{r} of {n}", { r: rank, n: rankOf }))}</span>` : "";
  return `<div class="stat-row"><span class="sl">${icon(ic, fallback, { size: 14 })}${esc(label)}</span><span><b>${fmt(v)}</b>${cmp}${rk}</span></div>`;
}

const pct1 = (x) => pct(x, 1);
const perKm = (x) => (fin(x) ? `${int(x)} / km²` : "–");
const km2 = (x) => (fin(x) ? `${int(x)} km²` : "–");
const dec = (x) => (fin(x) ? x.toFixed(1) : "–");

/** The census profile rows of a place `o` (province, municipality or city), compared with the nation `n`. */
export function profileSections(o, n, { ranks = null, rankOf = 0, rankTip = "", area = true } = {}) {
  const r = (k) => ranks?.[k] ?? null;
  const row = (ic, fb, label, key, fmt, good) => statRow(ic, fb, label, o[key], n[key], fmt, good, r(key), rankOf, rankTip);
  const people = [
    area && fin(o.area_km2) ? statRow("terrain", "🗺️", t("Area"), o.area_km2, null, km2, null, r("area_km2"), rankOf, rankTip) : "",
    area && fin(o.density) ? row("l-people", "👥", t("Density"), "density", perKm, null) : "",
    row("l-developed", "🏙️", t("Urban residents"), "urban", pct1, null),
    fin(o.households) ? statRow("l-home", "🏠", t("Households"), o.households, null, int, null) : "",
    row("l-homeownership", "🔑", t("People per household"), "household_size", dec, null),
  ].join("");
  const knowledge = [
    row("l-broadband", "📡", t("Used the internet"), "internet", pct1, true),
    row("l-degrees", "🎓", t("University"), "university", pct1, true),
    row("l-poverty", "✏️", t("No schooling"), "no_schooling", pct1, false),
  ].join("");
  const life = row("l-home", "🚰", t("Mains water in the home"), "piped_water", pct1, true);
  return [
    { title: t("People"), html: people },
    { title: t("Knowledge"), html: knowledge },
    { title: t("Daily life"), html: life },
  ];
}

/** Land-cover bars from a {forest, crop, grass, shrub, wetland, developed} share object (0..1). */
export function landSection(land) {
  if (!land) return null;
  const rows = [
    ["forest", t("Forest"), "#3f7a45"], ["grass", t("Grassland & pasture"), "#a9b35a"], ["crop", t("Crops"), "#c2b84e"],
    ["shrub", t("Scrub"), "#c9b07a"], ["developed", t("Built-up"), "#9a948a"], ["wetland", t("Wetland"), "#4f8a6e"],
  ].filter(([k]) => land[k] > 0.005);
  if (!rows.length) return null;
  const max = Math.max(...rows.map(([k]) => land[k]));
  return {
    title: t("Land cover"),
    html: rows.map(([k, label, color]) => `<div class="ind"><span aria-hidden="true">■</span><span>${esc(label)}</span>
      <span class="n">${pct(land[k], 0)}</span><div class="bar"><i style="width:${(land[k] / max) * 100}%;background:${color}"></i></div></div>`).join(""),
  };
}

export const popLine = (o, extra = "") =>
  `<div class="cp-pop">${icon("pop", "👥", { size: 16 })} <b>${int(o.population)}</b> ${esc(t("people"))}${
    fin(o.men) ? ` <span class="muted">· ${esc(t("{n} men · {m} women", { n: compact(o.men), m: compact(o.women) }))}</span>` : ""}${extra}</div>`;

/**
 * Fill and show the panel.
 * spec: {kind: "city"|"state", stripe, title, sub, headExtra, sections: [{title, html}], foot, onClose, onPedia, wire(panel)}
 */
export function showPanel(spec) {
  const panel = panelEl();
  panel.dataset.kind = spec.kind;
  panel.setAttribute("aria-label", `${spec.kindLabel}: ${spec.title}`);
  panel.innerHTML = `
    <div class="sheet-grip" aria-hidden="true"></div>
    <div class="cp-head">
      <div class="stripe" style="background:${spec.stripe}"></div>
      <button class="icon-btn cp-close" aria-label="${t("Close panel (Esc)")}" title="${t("Close (Esc)")}">${icon("close", "✕", { size: 13 })}</button>
      <div class="cp-kind">${esc(spec.kindLabel)}</div>
      <h2 class="cp-name">${spec.titleHtml ?? esc(spec.title)}</h2>
      ${spec.sub ? `<div class="cp-full">${spec.sub}</div>` : ""}
      ${spec.headExtra || ""}
    </div>
    ${spec.sections.filter(Boolean).map((s) => `<section class="cp-section"><h3>${s.title}</h3>${s.html}</section>`).join("")}
    <div class="cp-foot">${spec.foot || ""} <a href="#" data-pedia>${t("Almanac ›")}</a></div>`;
  panel.hidden = false;
  panel.scrollTop = 0;
  panel.classList.remove("dragging-sheet");
  panel.style.transform = "";
  document.body.classList.add("panel-open");
  panel.querySelector(".cp-close").onclick = spec.onClose;
  panel.querySelector("[data-pedia]").onclick = (e) => {
    e.preventDefault();
    spec.onPedia?.();
  };
  spec.wire?.(panel);
}

export function hidePanel() {
  const panel = panelEl();
  panel.hidden = true;
  panel.innerHTML = "";
  delete panel.dataset.kind;
  document.body.classList.remove("panel-open");
}

// Bottom-sheet swipe-down to close (mobile). Installed once.
export function installSheetSwipe(onClose) {
  const panel = panelEl();
  let start = null;
  panel.addEventListener("pointerdown", (e) => {
    if (e.pointerType === "mouse" || !matchMedia("(max-width: 700px)").matches) return;
    // Only from the grip/head, or anywhere while the sheet is scrolled to the top.
    const fromHead = e.target.closest(".sheet-grip, .cp-head");
    if (!fromHead && panel.scrollTop > 0) return;
    if (e.target.closest("button, a, input")) return;
    start = { y: e.clientY, id: e.pointerId, dy: 0, head: !!fromHead };
  });
  panel.addEventListener("pointermove", (e) => {
    if (!start || e.pointerId !== start.id) return;
    start.dy = Math.max(0, e.clientY - start.y);
    if (start.dy > 6 && (start.head || panel.scrollTop <= 0)) {
      panel.classList.add("dragging-sheet");
      panel.style.transform = `translateY(${start.dy}px)`;
    }
  });
  const end = (e) => {
    if (!start || e.pointerId !== start.id) return;
    const dy = start.dy;
    start = null;
    panel.classList.remove("dragging-sheet");
    panel.style.transform = "";
    if (dy > 80) onClose();
  };
  panel.addEventListener("pointerup", end);
  panel.addEventListener("pointercancel", end);
}
