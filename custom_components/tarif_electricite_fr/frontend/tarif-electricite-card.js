// Tarif électricité FR card: the price of the current contract at a glance.
//
// Base shows the price. Heures pleines / heures creuses shows both prices, the
// current one first in weight, and when the next change comes. Tempo shows the
// six prices, the current one in bold, with the colours of today and tomorrow.
// Under the prices: what the last two days cost and what today costs so far (a
// day runs from midnight, from 06:00 with Tempo), in the colour of the day with
// Tempo, when the energy dashboard prices the meter with this integration. A
// click on them opens a graph: one point per day, its cost and its colour.
//
// The entities are found through the entity registry (platform and translation
// key), so the card needs no configuration and survives renamed entities.

const DOMAIN = "tarif_electricite_fr";
const CARD_TYPE = "tarif-electricite-card";
const COLOURS = ["bleu", "blanc", "rouge"];
const SLOTS = ["hc", "hp"];

const STRINGS = {
  en: {
    card_name: "Electricity tariff",
    card_description: "The price of your EDF contract: Base, peak/off-peak hours or Tempo",
    no_entities: "No Tarif électricité FR entities found",
    per_kwh: "€/kWh",
    now: "now",
    hp: "Peak",
    hc: "Off-peak",
    hp_short: "HP",
    hc_short: "HC",
    bleu: "Blue",
    blanc: "White",
    rouge: "Red",
    today: "Today",
    tomorrow: "Tomorrow",
    unknown: "not known yet",
    next_hc: "Off-peak hours from {time}",
    next_hp: "Peak hours from {time}",
    tomorrow_at: "tomorrow {time}",
    remaining: "Days left: {bleu} blue · {blanc} white · {rouge} red",
    cost_2_days_ago: "2 days ago",
    cost_yesterday: "Yesterday",
    cost_today: "Today so far",
    history: "Cost per day",
    close: "Close",
    range: "{count} days",
    range_365: "1 year",
    running: "so far",
    average: "Average {amount}",
    loading: "Loading…",
    no_history: "No cost recorded over this period",
    history_error: "The history could not be loaded. Reload the page, or restart Home Assistant after an update.",
    device: "Contract",
    title: "Title",
    show_remaining: "Show the Tempo days left",
  },
  fr: {
    card_name: "Tarif électricité",
    card_description: "Le prix de votre contrat EDF : Base, heures pleines / creuses ou Tempo",
    no_entities: "Aucune entité Tarif électricité FR trouvée",
    per_kwh: "€/kWh",
    now: "en cours",
    hp: "Heures pleines",
    hc: "Heures creuses",
    hp_short: "HP",
    hc_short: "HC",
    bleu: "Bleu",
    blanc: "Blanc",
    rouge: "Rouge",
    today: "Aujourd'hui",
    tomorrow: "Demain",
    unknown: "pas encore connue",
    next_hc: "Heures creuses à {time}",
    next_hp: "Heures pleines à {time}",
    tomorrow_at: "demain {time}",
    remaining: "Jours restants : {bleu} bleus · {blanc} blancs · {rouge} rouges",
    cost_2_days_ago: "Avant-hier",
    cost_yesterday: "Hier",
    cost_today: "Aujourd'hui",
    history: "Coût par jour",
    close: "Fermer",
    range: "{count} jours",
    range_365: "1 an",
    running: "en cours",
    average: "Moyenne {amount}",
    loading: "Chargement…",
    no_history: "Aucun coût enregistré sur cette période",
    history_error: "L'historique n'a pas pu être chargé. Rechargez la page, ou redémarrez Home Assistant après une mise à jour.",
    device: "Contrat",
    title: "Titre",
    show_remaining: "Afficher les jours Tempo restants",
  },
};

const userLanguage = (hass) =>
  hass?.locale?.language || hass?.language || document.documentElement.lang || navigator.language || "en";

const translate = (hass, key, vars = {}) => {
  const language = String(userLanguage(hass)).toLowerCase();
  const strings = STRINGS[language] || STRINGS[language.split("-")[0]] || STRINGS.en;
  const text = strings[key] ?? STRINGS.en[key] ?? key;
  return text.replace(/\{(\w+)\}/g, (_, name) => String(vars[name] ?? ""));
};

const escapeHtml = (value) =>
  String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

const numberOrNull = (state) => {
  const n = Number(state?.state);
  return state && Number.isFinite(n) ? n : null;
};

// Entities of the integration, by translation key, for one device (the first
// one when the card names none)
const findEntities = (hass, deviceId) => {
  const registry = Object.values(hass?.entities || {}).filter((e) => e.platform === DOMAIN);
  const device = deviceId || registry.find((e) => e.device_id)?.device_id;
  const byKey = {};
  for (const e of registry) {
    if (device && e.device_id !== device) continue;
    if (e.translation_key) byKey[e.translation_key] = e.entity_id;
  }
  return { device, byKey };
};

class TarifElectriciteCard extends HTMLElement {
  static getConfigForm() {
    return {
      schema: [
        { name: "device_id", selector: { device: { integration: DOMAIN } } },
        { name: "title", selector: { text: {} } },
        { name: "show_remaining", selector: { boolean: {} } },
      ],
      computeLabel: (schema) => translate(null, schema.name === "device_id" ? "device" : schema.name),
    };
  }

  static getStubConfig() {
    return {};
  }

  setConfig(config) {
    this._config = config || {};
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  getCardSize() {
    return 3;
  }

  getGridOptions() {
    // The Tempo grid needs the room: full width in a sections view, half at least
    return { columns: 12, min_columns: 6, rows: "auto" };
  }

  _state(key) {
    const id = this._entities?.byKey[key];
    return id ? this._hass?.states?.[id] : undefined;
  }

  _price(value) {
    if (value === null) return "–";
    return value.toLocaleString(userLanguage(this._hass), { minimumFractionDigits: 4, maximumFractionDigits: 4 });
  }

  // "Heures creuses à 22:00", "Heures pleines à demain 06:00"
  _nextChange(offpeakOn) {
    const iso = this._state("offpeak")?.attributes?.next_change;
    if (!iso) return "";
    const at = new Date(iso);
    if (Number.isNaN(at.getTime())) return "";
    const lang = userLanguage(this._hass);
    let time = at.toLocaleTimeString(lang, { hour: "2-digit", minute: "2-digit" });
    if (at.toDateString() !== new Date().toDateString()) time = translate(this._hass, "tomorrow_at", { time });
    return translate(this._hass, offpeakOn ? "next_hp" : "next_hc", { time });
  }


  _money(value) {
    return value.toLocaleString(userLanguage(this._hass), { style: "currency", currency: "EUR" });
  }

  // Three tiles, hidden until the energy dashboard has a cost; a click opens the history
  _renderCost() {
    const tiles = ["cost_2_days_ago", "cost_yesterday", "cost_today"]
      .map((key) => [key, this._state(key)])
      .filter(([, state]) => numberOrNull(state) !== null)
      .map(([key, state]) => {
        const colour = state.attributes?.colour;
        return `
        <button type="button" class="cost ${COLOURS.includes(colour) ? colour : ""}" title="${escapeHtml(translate(this._hass, "history"))}">
          <span class="cost-label">${escapeHtml(translate(this._hass, key))}</span>
          <span class="cost-value">${escapeHtml(this._money(numberOrNull(state)))}</span>
        </button>`;
      });
    return tiles.length ? `<div class="costs">${tiles.join("")}</div>` : "";
  }

  async _openHistory(range = 30) {
    const dialog = this.shadowRoot.querySelector("dialog");
    if (!dialog.open) dialog.showModal();
    const request = (this._request = (this._request || 0) + 1);
    this._renderHistory(null, range);
    let result;
    try {
      result = await this._hass.callWS({ type: `${DOMAIN}/daily_costs`, device_id: this._entities.device, days: range });
    } catch (err) {
      console.warn("tarif_electricite_fr: daily costs unavailable", err);
      result = { error: true, days: [] };
    }
    // An answer for a range left meanwhile is dropped
    if (request === this._request) this._renderHistory(result, range);
  }

  _renderHistory(result, range) {
    const t = (k, v) => escapeHtml(translate(this._hass, k, v));
    const message = !result ? "loading" : result.error ? "history_error" : !result.days.length ? "no_history" : null;
    this.shadowRoot.querySelector("dialog").innerHTML = `
      <div class="history">
        <div class="history-head">
          <span class="title">${t("history")}</span>
          <button type="button" class="icon" data-close aria-label="${t("close")}">✕</button>
        </div>
        <div class="ranges">${[30, 90, 365].map((n) => `
          <button type="button" data-range="${n}" aria-pressed="${n === range}">${n === 365 ? t("range_365") : t("range", { count: n })}</button>`).join("")}
        </div>
        ${message ? `<p class="muted">${t(message)}</p>` : this._graph(result.days)}
        <div class="readout" aria-live="polite"></div>
      </div>`;
    if (!message) this._showPoint(result.days.length - 1);
  }

  // One point per day: its height is the cost of the day, its colour the day's
  _graph(days) {
    const lang = userLanguage(this._hass);
    // Drawn at the size it is shown, so the text keeps its size on a phone
    const W = Math.max(280, (this.shadowRoot.querySelector("dialog").clientWidth || 672) - 32);
    const H = W < 480 ? 240 : 300, left = 52, right = 14, top = 14, bottom = 30;
    const DAY = 86400000;
    const noon = (iso) => new Date(`${iso}T12:00:00`);
    const first = noon(days[0].date).getTime();
    // Rounded: a day is 23 or 25 hours long at a clock change
    const index = (d) => Math.round((noon(d.date).getTime() - first) / DAY);
    const span = Math.max(1, index(days[days.length - 1]));
    const highest = Math.max(...days.map((d) => d.cost), 0.01);
    // A round step giving at most five lines
    const unit = 10 ** Math.floor(Math.log10(highest / 4));
    const step = [1, 2, 2.5, 5, 10].map((n) => n * unit).find((n) => highest / n <= 5);
    const max = Math.ceil(highest / step) * step;
    const x = (d) => left + ((W - left - right) * index(d)) / span;
    const y = (value) => H - bottom - ((H - top - bottom) * Math.max(0, value)) / max;
    const points = (this._points = days.map((d) => ({ ...d, x: x(d), y: y(d.cost) })));
    const euros = (value) => value.toLocaleString(lang, { style: "currency", currency: "EUR", maximumFractionDigits: step < 1 ? 2 : step % 1 ? 1 : 0, minimumFractionDigits: 0 });
    let grid = "";
    for (let n = 0; n * step <= max * 1.001; n++) {
      grid += `<line class="gridline" x1="${left}" x2="${W - right}" y1="${y(n * step)}" y2="${y(n * step)}"/><text x="${left - 8}" y="${y(n * step) + 4}" text-anchor="end">${escapeHtml(euros(n * step))}</text>`;
    }
    const ticks = Math.min(W < 480 ? 2 : 4, span);
    for (let n = 0; n <= ticks; n++) {
      const at = Math.round((span * n) / ticks);
      const label = new Date(first + at * DAY).toLocaleDateString(lang, span > 100 ? { month: "short", year: "2-digit" } : { day: "numeric", month: "short" });
      const anchor = n === 0 ? "start" : n === ticks ? "end" : "middle";
      grid += `<text x="${left + ((W - left - right) * at) / span}" y="${H - 8}" text-anchor="${anchor}">${escapeHtml(label)}</text>`;
    }
    // The line breaks where days are missing
    const line = points.map((p, i) => `${i && index(p) - index(points[i - 1]) === 1 ? "L" : "M"}${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join("");
    const radius = Math.min(6, Math.max(2, (0.3 * (W - left - right)) / span));
    const tempo = days.some((d) => d.colour);
    const dots = points.map((p) => `<circle class="point ${COLOURS.includes(p.colour) ? p.colour : tempo ? "unknown" : ""} ${p.running ? "running" : ""}" cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="${radius}"/>`).join("");
    return `
      <svg class="graph" viewBox="0 0 ${W} ${H}" role="img" aria-label="${escapeHtml(translate(this._hass, "history"))}">
        ${grid}<path class="curve" d="${line}"/>${dots}${this._average(points, left, W - right, top, H - bottom, y)}<circle class="picked" r="${radius + 4}"/>
      </svg>`;
  }

  // Dashed line at the average cost of the whole days: the running one is left out
  _average(points, left, right, top, bottom, y) {
    const whole = points.filter((p) => !p.running);
    if (!whole.length) return "";
    const average = whole.reduce((sum, p) => sum + p.cost, 0) / whole.length;
    const at = y(average);
    const label = translate(this._hass, "average", { amount: this._money(average) });
    // The label goes where it hides the least of the points and curve, the right end
    // first; its width is an estimate, SVG only knows it once drawn
    const width = label.length * 7.5, height = 18;
    const marks = points.flatMap((p, i) => {
      const next = points[i + 1] || p;
      return [0, 0.2, 0.4, 0.6, 0.8].map((f) => [p.x + (next.x - p.x) * f, p.y + (next.y - p.y) * f]);
    });
    let best = null;
    for (const boxTop of [at - height - 2, at + 3]) {
      if (boxTop < top - 12 || boxTop + height > bottom) continue;
      const near = marks.filter(([, my]) => my > boxTop - 4 && my < boxTop + height + 4);
      for (let end = right; end - width >= left; end -= 6) {
        const hidden = near.filter(([mx]) => mx > end - width - 6 && mx < end + 6).length;
        if (!best || hidden < best.hidden) best = { hidden, end, boxTop };
      }
    }
    return `<line class="average" x1="${left}" x2="${right}" y1="${at.toFixed(1)}" y2="${at.toFixed(1)}"/>${best ? `<text class="average-label" x="${best.end.toFixed(1)}" y="${(best.boxTop + 14).toFixed(1)}" text-anchor="end">${escapeHtml(label)}</text>` : ""}`;
  }

  // The date, cost and colour of one point, under the graph
  _showPoint(i) {
    const p = this._points?.[i];
    const readout = this.shadowRoot.querySelector(".readout");
    const ring = this.shadowRoot.querySelector(".picked");
    if (!p || !readout || !ring) return;
    ring.setAttribute("cx", p.x);
    ring.setAttribute("cy", p.y);
    const day = new Date(`${p.date}T12:00:00`).toLocaleDateString(userLanguage(this._hass), { weekday: "long", day: "numeric", month: "long", year: "numeric" });
    const t = (k) => escapeHtml(translate(this._hass, k));
    readout.innerHTML = `<span>${escapeHtml(day)}</span>${COLOURS.includes(p.colour) ? `<span class="badge ${p.colour}">${t(p.colour)}</span>` : ""}<strong>${escapeHtml(this._money(p.cost))}</strong>${p.running ? `<span class="tag">${t("running")}</span>` : ""}`;
  }

  // Once: the dialog stays out of what _render replaces
  _build() {
    this.attachShadow({ mode: "open" });
    this.shadowRoot.innerHTML = `<style>${STYLE}</style><div id="card"></div><dialog></dialog>`;
    this.shadowRoot.getElementById("card").addEventListener("click", (ev) => {
      if (ev.target.closest(".cost")) this._openHistory();
    });
    const dialog = this.shadowRoot.querySelector("dialog");
    dialog.addEventListener("click", (ev) => {
      const button = ev.target.closest("button");
      // A click on the dialog itself, outside its content, is on the backdrop
      if (ev.target === dialog || button?.dataset.close !== undefined) dialog.close();
      else if (button?.dataset.range) this._openHistory(Number(button.dataset.range));
    });
    // Mouse or finger: the nearest day
    const pick = (ev) => {
      const svg = ev.target.closest?.("svg.graph");
      if (!svg || !this._points?.length) return;
      const box = svg.getBoundingClientRect();
      const at = ((ev.clientX - box.left) / box.width) * svg.viewBox.baseVal.width;
      let best = 0;
      this._points.forEach((p, i) => { if (Math.abs(p.x - at) < Math.abs(this._points[best].x - at)) best = i; });
      this._showPoint(best);
    };
    dialog.addEventListener("pointermove", pick);
    dialog.addEventListener("pointerdown", pick);
  }

  _renderBase() {
    const price = numberOrNull(this._state("price_now"));
    return `
      <div class="base">
        <span class="big">${this._price(price)}</span><span class="unit">${translate(this._hass, "per_kwh")}</span>
      </div>`;
  }

  _renderHpHc() {
    const t = (k, v) => translate(this._hass, k, v);
    const current = this._state("period_now")?.state;
    const offpeakOn = this._state("offpeak")?.state === "on";
    const cell = (slot) => {
      const active = current === slot;
      return `
        <div class="slot ${active ? "active" : ""}">
          <div class="slot-label">${escapeHtml(t(slot))}${active ? `<span class="now">${escapeHtml(t("now"))}</span>` : ""}</div>
          <div class="slot-price"><span class="mid">${this._price(numberOrNull(this._state(`price_${slot}`)))}</span><span class="unit">${t("per_kwh")}</span></div>
        </div>`;
    };
    const next = this._nextChange(offpeakOn);
    return `
      <div class="slots">${cell("hp")}${cell("hc")}</div>
      ${next ? `<div class="line"><ha-icon icon="mdi:clock-outline"></ha-icon>${escapeHtml(next)}</div>` : ""}`;
  }

  _renderTempo() {
    const t = (k, v) => translate(this._hass, k, v);
    const current = this._state("period_now")?.state || "";
    const today = this._state("colour_today")?.state;
    const tomorrow = this._state("colour_tomorrow")?.state;
    const offpeakOn = this._state("offpeak")?.state === "on";
    const badge = (labelKey, colour) => {
      const known = COLOURS.includes(colour);
      return `
        <div class="day">
          <span class="day-label">${escapeHtml(t(labelKey))}</span>
          <span class="badge ${known ? colour : "unknown"}">${escapeHtml(known ? t(colour) : t("unknown"))}</span>
        </div>`;
    };
    const rows = COLOURS.map((colour) => {
      const cells = SLOTS.map((slot) => {
        const key = `${colour}_${slot}`;
        const active = current === key;
        return `<td class="${active ? "active" : ""}">${this._price(numberOrNull(this._state(`price_${key}`)))}</td>`;
      }).join("");
      const tags = [];
      if (colour === tomorrow) tags.push(`<span class="tag">${escapeHtml(t("tomorrow"))}</span>`);
      return `
        <tr class="${current.startsWith(`${colour}_`) ? "current-row" : ""}">
          <th><span class="dot ${colour}"></span>${escapeHtml(t(colour))}${tags.join("")}</th>${cells}
        </tr>`;
    }).join("");
    const next = this._nextChange(offpeakOn);
    let remaining = "";
    if (this._config.show_remaining !== false) {
      const left = Object.fromEntries(COLOURS.map((c) => [c, numberOrNull(this._state(`remaining_${c}`))]));
      if (COLOURS.every((c) => left[c] !== null)) remaining = t("remaining", left);
    }
    return `
      <div class="days">${badge("today", today)}${badge("tomorrow", tomorrow)}</div>
      <table class="grid">
        <thead><tr><th></th><th>${escapeHtml(t("hc_short"))}</th><th>${escapeHtml(t("hp_short"))}</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>
      <div class="unit-note">${t("per_kwh")}</div>
      ${next ? `<div class="line"><ha-icon icon="mdi:clock-outline"></ha-icon>${escapeHtml(next)}</div>` : ""}
      ${remaining ? `<div class="line muted">${escapeHtml(remaining)}</div>` : ""}`;
  }

  _render() {
    if (!this._config || !this._hass) return;
    if (!this.shadowRoot) this._build();
    this._entities = findEntities(this._hass, this._config.device_id);
    const keys = this._entities.byKey;
    const deviceName = this._hass.devices?.[this._entities.device]?.name_by_user || this._hass.devices?.[this._entities.device]?.name;
    const title = this._config.title ?? deviceName ?? translate(this._hass, "card_name");

    let body;
    if (!keys.price_now) body = `<div class="line muted">${escapeHtml(translate(this._hass, "no_entities"))}</div>`;
    else if (keys.colour_today) body = this._renderTempo();
    else if (keys.price_hp) body = this._renderHpHc();
    else body = this._renderBase();

    const cost = keys.price_now ? this._renderCost() : "";
    const html = `
      <ha-card>
        <div class="content">
          ${title ? `<div class="title">${escapeHtml(title)}</div>` : ""}
          ${body}
          ${cost}
        </div>
      </ha-card>`;
    if (html !== this._lastHtml) {
      this._lastHtml = html;
      this.shadowRoot.getElementById("card").innerHTML = html;
    }
  }
}

const STYLE = `
  :host {
    --tarif-bleu: #2563eb;
    --tarif-blanc: #f4f4f5;
    --tarif-rouge: #dc2626;
    --tarif-active: var(--primary-color);
  }
  .content { padding: 16px; display: flex; flex-direction: column; gap: 12px; }
  .title { font-size: 1.1em; font-weight: 500; color: var(--primary-text-color); }
  .unit { margin-left: 4px; font-size: 0.85em; color: var(--secondary-text-color); }
  .base { display: flex; align-items: baseline; }
  .big { font-size: 2.6em; font-weight: 600; font-variant-numeric: tabular-nums; line-height: 1; }
  .slots { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  .slot {
    padding: 10px 12px; border-radius: 10px;
    background: var(--secondary-background-color, rgba(127,127,127,.12));
    color: var(--secondary-text-color);
  }
  .slot.active {
    color: var(--primary-text-color);
    background: color-mix(in srgb, var(--tarif-active) 16%, transparent);
    box-shadow: inset 0 0 0 2px var(--tarif-active);
  }
  .slot-label { display: flex; align-items: center; flex-wrap: wrap; gap: 4px 6px; font-size: 0.9em; }
  .slot-price { margin-top: 4px; }
  .mid { font-size: 1.6em; font-variant-numeric: tabular-nums; }
  .slot.active .mid { font-weight: 700; }
  .now {
    font-size: 0.75em; padding: 1px 6px; border-radius: 8px; white-space: nowrap;
    background: var(--tarif-active); color: var(--text-primary-color, #fff);
  }
  .days { display: flex; gap: 16px; flex-wrap: wrap; }
  .day { display: flex; align-items: center; gap: 8px; }
  .day-label { color: var(--secondary-text-color); font-size: 0.9em; }
  .badge {
    padding: 3px 10px; border-radius: 12px; font-weight: 600; font-size: 0.9em;
    border: 1px solid transparent;
  }
  .badge.bleu { background: var(--tarif-bleu); color: #fff; }
  .badge.blanc { background: var(--tarif-blanc); color: #18181b; border-color: #a1a1aa; }
  .badge.rouge { background: var(--tarif-rouge); color: #fff; }
  .badge.unknown { color: var(--secondary-text-color); border: 1px dashed var(--divider-color, #888); font-weight: 400; }
  .grid { width: 100%; border-collapse: separate; border-spacing: 0 4px; font-variant-numeric: tabular-nums; }
  .grid thead th { font-size: 0.8em; font-weight: 500; color: var(--secondary-text-color); text-align: right; padding: 0 10px; }
  .grid tbody th { text-align: left; font-weight: 400; padding: 6px 8px; white-space: nowrap; }
  .grid td { text-align: right; padding: 6px 10px; color: var(--secondary-text-color); border-radius: 8px; }
  .grid tr.current-row th { font-weight: 600; color: var(--primary-text-color); }
  .grid td.active {
    font-weight: 700; font-size: 1.15em; color: var(--primary-text-color);
    box-shadow: inset 0 0 0 2px var(--tarif-active);
    background: color-mix(in srgb, var(--tarif-active) 16%, transparent);
  }
  .dot { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 8px; vertical-align: middle; }
  .dot.bleu { background: var(--tarif-bleu); }
  .dot.blanc { background: var(--tarif-blanc); box-shadow: inset 0 0 0 1px #a1a1aa; }
  .dot.rouge { background: var(--tarif-rouge); }
  .tag {
    margin-left: 8px; font-size: 0.7em; padding: 1px 6px; border-radius: 8px; vertical-align: middle;
    color: var(--secondary-text-color); border: 1px solid var(--divider-color, #888); font-weight: 400;
  }
  .unit-note { margin-top: -8px; text-align: right; font-size: 0.75em; color: var(--secondary-text-color); padding-right: 10px; }
  .line { display: flex; align-items: center; gap: 6px; font-size: 0.9em; color: var(--primary-text-color); }
  .line ha-icon { --mdc-icon-size: 18px; color: var(--secondary-text-color); }
  .muted { color: var(--secondary-text-color); }
  .costs {
    display: grid; grid-template-columns: repeat(auto-fit, minmax(0, 1fr)); gap: 8px; padding-top: 12px;
    border-top: 1px solid var(--divider-color, rgba(127,127,127,.3));
  }
  button { font: inherit; cursor: pointer; }
  button:focus-visible { outline: 2px solid var(--tarif-active); outline-offset: 2px; }
  .cost {
    display: flex; flex-direction: column; align-items: center; gap: 2px; min-width: 0;
    padding: 8px 4px; border-radius: 10px; border: 1px solid transparent;
    background: var(--secondary-background-color, rgba(127,127,127,.12)); color: var(--primary-text-color);
  }
  .cost-label { font-size: 0.8em; opacity: .85; }
  .cost-value { font-weight: 600; font-variant-numeric: tabular-nums; white-space: nowrap; }
  .cost.bleu { background: var(--tarif-bleu); color: #fff; }
  .cost.blanc { background: var(--tarif-blanc); color: #18181b; border-color: #a1a1aa; }
  .cost.rouge { background: var(--tarif-rouge); color: #fff; }
  dialog {
    box-sizing: border-box; width: min(760px, calc(100vw - 24px)); max-height: calc(100vh - 48px); padding: 0;
    border: none; border-radius: 16px; overflow: hidden;
    background: var(--card-background-color, #fff); color: var(--primary-text-color, #212121);
  }
  dialog::backdrop { background: rgba(0,0,0,.5); }
  .history { display: flex; flex-direction: column; gap: 12px; padding: 16px; box-sizing: border-box; max-height: calc(100vh - 48px); }
  .history p { margin: 24px 0; text-align: center; }
  .history-head { display: flex; align-items: center; justify-content: space-between; }
  .icon {
    width: 40px; height: 40px; border: none; border-radius: 50%; background: none;
    color: inherit; font-size: 1.2em; line-height: 1;
  }
  .icon:hover { background: var(--secondary-background-color, rgba(127,127,127,.12)); }
  .ranges { display: flex; gap: 8px; }
  .ranges button {
    padding: 6px 12px; border-radius: 16px; background: none; color: inherit;
    border: 1px solid var(--divider-color, #888);
  }
  .ranges button[aria-pressed="true"] {
    border-color: var(--tarif-active); background: color-mix(in srgb, var(--tarif-active) 16%, transparent);
  }
  .graph { display: block; width: 100%; height: auto; touch-action: pan-y; }
  .graph text { font-size: 13px; fill: var(--secondary-text-color); }
  .gridline { stroke: var(--divider-color, rgba(127,127,127,.3)); stroke-width: 1; }
  .curve { fill: none; stroke: var(--secondary-text-color); stroke-width: 1.5; opacity: .5; }
  .point { fill: var(--tarif-active); }
  .point.bleu { fill: var(--tarif-bleu); }
  .point.blanc { fill: var(--tarif-blanc); stroke: #71717a; stroke-width: 1.5; }
  .point.rouge { fill: var(--tarif-rouge); }
  .point.unknown { fill: var(--secondary-text-color); }
  .point.running { opacity: .6; }
  .average { stroke: var(--primary-text-color); stroke-width: 1.5; stroke-dasharray: 6 4; pointer-events: none; }
  .graph .average-label {
    fill: var(--primary-text-color); font-weight: 600; pointer-events: none;
    paint-order: stroke; stroke: var(--card-background-color, #fff); stroke-width: 5; stroke-linejoin: round;
  }
  .picked { fill: none; stroke: var(--primary-text-color); stroke-width: 2; pointer-events: none; }
  .readout { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 10px; min-height: 32px; }
  .readout strong { font-size: 1.2em; font-variant-numeric: tabular-nums; }
`;

if (!customElements.get(CARD_TYPE)) customElements.define(CARD_TYPE, TarifElectriciteCard);

window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === CARD_TYPE)) {
  window.customCards.push({
    type: CARD_TYPE,
    name: translate(null, "card_name"),
    description: translate(null, "card_description"),
    preview: true,
    documentationURL: "https://github.com/Le-Syl21/tarif_electricite_fr",
  });
}
