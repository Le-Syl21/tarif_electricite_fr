// Tarif électricité FR card: the price of the current contract at a glance.
//
// Base shows the price. Heures pleines / heures creuses shows both prices, the
// current one first in weight, and when the next change comes. Tempo shows the
// six prices, the current one in bold, with the colours of today and tomorrow.
// Under the prices: what yesterday cost and what today costs so far (a day runs
// from midnight, from 06:00 with Tempo), when the energy dashboard prices the
// meter with this integration.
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
    cost_yesterday: "Yesterday",
    cost_today: "Today so far",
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
    cost_yesterday: "Hier",
    cost_today: "Aujourd'hui",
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

  // "Hier 4,12 €   Aujourd'hui 1,35 €": hidden until the energy dashboard has a cost
  _renderCost() {
    const cells = ["cost_yesterday", "cost_today"]
      .map((key) => [key, numberOrNull(this._state(key))])
      .filter(([, value]) => value !== null)
      .map(([key, value]) => `
        <div class="cost">
          <span class="cost-label">${escapeHtml(translate(this._hass, key))}</span>
          <span class="cost-value">${escapeHtml(this._money(value))}</span>
        </div>`);
    return cells.length ? `<div class="costs">${cells.join("")}</div>` : "";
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
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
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
      </ha-card>
      <style>${STYLE}</style>`;
    if (html !== this._lastHtml) {
      this._lastHtml = html;
      this.shadowRoot.innerHTML = html;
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
    display: flex; gap: 8px 24px; flex-wrap: wrap; padding-top: 10px;
    border-top: 1px solid var(--divider-color, rgba(127,127,127,.3));
  }
  .cost { display: flex; align-items: baseline; gap: 8px; }
  .cost-label { color: var(--secondary-text-color); font-size: 0.9em; }
  .cost-value { font-weight: 600; font-variant-numeric: tabular-nums; }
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
