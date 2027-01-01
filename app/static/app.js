"use strict";
/* MUSE 0.23 « Plateforme MUSE — identité Nuit lagune » — Observatoire. Vanilla JS, zéro CDN, zéro build.
   Règle d'or : données réelles de l'API uniquement. Un champ absent ou
   null s'affiche « — » ; une section en erreur ne casse jamais la page. */

const $ = (id) => document.getElementById(id);
const ARMS = [
  ["present_only", "Présent seul (référence)"],
  ["memory", "Mémoire"],
  ["time", "Temps / absence"],
  ["memory_time", "Mémoire + temps"],
  ["correction", "Correction"],
  ["memory_time_modulation", "Mémoire + temps + modulation"],
];
const PALETTE = ["#2ee6a8", "#ff7a66", "#e6c98c", "#4cc9d8", "#d69aab", "#8bd450"];

let instances = [];
let currentId = null;
let currentState = null;
let currentTab = "plateforme";
let historyState = { offset: 0, limit: 50, type: "", count: 0 };
let lastDecisions = [];

/* ---------------- Utilitaires ---------------- */
function esc(value) {
  return String(value == null ? "" : value)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}
function dash(value) {
  return value === null || value === undefined || value === "" ? "—" : value;
}
function fmtNum(value, digits) {
  if (value === null || value === undefined || value === "" ||
      (typeof value === "number" && !Number.isFinite(value))) return "—";
  if (typeof value === "number") {
    const d = digits == null ? (Number.isInteger(value) ? 0 : 3) : digits;
    return value.toLocaleString("fr-FR", { maximumFractionDigits: d });
  }
  return String(value);
}
function fmtDate(value) {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return String(value);
  return d.toLocaleString("fr-FR", {
    day: "2-digit", month: "short", year: "numeric",
    hour: "2-digit", minute: "2-digit",
  });
}
function fmtDuration(seconds) {
  if (seconds === null || seconds === undefined ||
      typeof seconds !== "number" || !Number.isFinite(seconds)) return "—";
  const abs = Math.abs(seconds);
  if (abs < 120) return fmtNum(seconds, 0) + " s";
  if (abs < 7200) return fmtNum(seconds / 60, 1) + " min";
  if (abs < 172800) return fmtNum(seconds / 3600, 1) + " h";
  return fmtNum(seconds / 86400, 2) + " jours";
}
function pressureBar(value) {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  const pct = Math.max(0, Math.min(100, value * 100));
  return '<span class="score-bar"><span class="score-fill" style="display:block;width:' +
    pct + '%"></span></span> ' + esc(fmtNum(value, 3));
}
function shortHash(value) {
  if (!value) return "—";
  const s = String(value);
  return s.length > 14 ? s.slice(0, 8) + "…" + s.slice(-4) : s;
}
function fmtValue(value) {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "boolean") return value ? "oui" : "non";
  if (typeof value === "number") return fmtNum(value);
  if (Array.isArray(value)) return value.length ? value.map(fmtValue).join(", ") : "—";
  if (typeof value === "object") {
    const entries = Object.entries(value);
    if (!entries.length) return "—";
    return entries.map(([k, v]) => k + " : " + fmtValue(v)).join(" · ");
  }
  return String(value);
}
function kvHtml(pairs) {
  const rows = pairs
    .map(([k, v]) => "<dt>" + esc(k) + "</dt><dd>" + v + "</dd>").join("");
  return '<dl class="kv">' + rows + "</dl>";
}
function badge(text, kind) {
  return '<span class="badge' + (kind ? " badge-" + kind : "") + '">' + esc(text) + "</span>";
}
function emptyState(message) {
  return '<div class="empty-state">' + esc(message) + "</div>";
}
function setStatus(message, isError) {
  const el = $("status-line");
  el.textContent = message || "";
  el.classList.toggle("is-error", Boolean(isError));
}
async function api(path, options) {
  const opts = options || {};
  const init = { method: opts.method || "GET", headers: {} };
  if (opts.body !== undefined) {
    init.headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(opts.body);
  }
  let response;
  try {
    response = await fetch(path, init);
  } catch (e) {
    throw new Error("Serveur injoignable. Vérifiez que l'Observatoire tourne toujours.");
  }
  let data = null;
  try { data = await response.json(); } catch (e) { /* réponse non JSON */ }
  if (!response.ok) {
    const msg = data && data.error && data.error.message
      ? data.error.message
      : "Erreur HTTP " + response.status;
    throw new Error(msg);
  }
  return data;
}
function instancePath(suffix) {
  return "/api/instances/" + encodeURIComponent(currentId) + suffix;
}
function requireInstance() {
  if (!currentId) {
    setStatus("Créez ou choisissez d'abord une instance.", true);
    return false;
  }
  return true;
}
async function runAction(button, fn, successMessage) {
  if (button) button.disabled = true;
  try {
    const result = await fn();
    if (successMessage) setStatus(successMessage, false);
    return result;
  } catch (e) {
    setStatus(e.message || String(e), true);
    return null;
  } finally {
    if (button) button.disabled = false;
  }
}

/* ---------------- Graphiques SVG maison ---------------- */
function lineChart(series, xLabels) {
  const W = 720, H = 280, L = 52, R = 16, T = 14, B = 38;
  const plotW = W - L - R, plotH = H - T - B;
  let maxY = 1;
  let maxN = 0;
  series.forEach((s) => {
    maxN = Math.max(maxN, s.points.length);
    s.points.forEach((p) => { if (p != null) maxY = Math.max(maxY, p); });
  });
  if (!maxN) return "";
  const x = (i) => L + (maxN === 1 ? plotW / 2 : (i / (maxN - 1)) * plotW);
  const y = (v) => T + plotH - (v / maxY) * plotH;
  let svg = '<svg class="chart" viewBox="0 0 ' + W + " " + H +
    '" role="img" aria-label="Graphique temporel">';
  for (let g = 0; g <= 4; g++) {
    const v = (maxY / 4) * g, yy = y(v);
    svg += '<line class="grid-line" x1="' + L + '" y1="' + yy + '" x2="' + (W - R) +
      '" y2="' + yy + '"/><text x="' + (L - 8) + '" y="' + (yy + 4) +
      '" text-anchor="end">' + esc(fmtNum(v, 2)) + "</text>";
  }
  svg += '<line class="axis" x1="' + L + '" y1="' + T + '" x2="' + L +
    '" y2="' + (T + plotH) + '"/><line class="axis" x1="' + L + '" y1="' +
    (T + plotH) + '" x2="' + (W - R) + '" y2="' + (T + plotH) + '"/>';
  const labelIdx = [...new Set([0, Math.floor((maxN - 1) / 2), maxN - 1])];
  labelIdx.forEach((i) => {
    if (xLabels[i]) {
      svg += '<text x="' + x(i) + '" y="' + (H - 12) + '" text-anchor="middle">' +
        esc(xLabels[i]) + "</text>";
    }
  });
  series.forEach((s) => {
    let d = "", started = false;
    s.points.forEach((p, i) => {
      if (p == null || !Number.isFinite(p)) { started = false; return; }
      d += (started ? " L" : " M") + x(i).toFixed(1) + " " + y(p).toFixed(1);
      started = true;
    });
    if (d) {
      svg += '<path d="' + d + '" fill="none" stroke="' + s.color +
        '" stroke-width="2.2" stroke-linejoin="round"/>';
    }
    if (s.points.length <= 80) {
      s.points.forEach((p, i) => {
        if (p == null || !Number.isFinite(p)) return;
        svg += '<circle cx="' + x(i).toFixed(1) + '" cy="' + y(p).toFixed(1) +
          '" r="2.6" fill="' + s.color + '"><title>' + esc(s.name) + " : " +
          esc(fmtNum(p, 3)) + "</title></circle>";
      });
    }
  });
  return svg + "</svg>";
}
function legendHtml(items) {
  return items.map((it) =>
    '<span class="legend-item"><span class="legend-swatch" style="background:' +
    it.color + '"></span>' + esc(it.name) + "</span>").join("");
}
function barChart(groups, seriesNames) {
  /* groups: [{label, values:[0..1|null]}] ; une barre par série et par groupe */
  const W = 720, H = 300, L = 52, R = 16, T = 16, B = 52;
  const plotW = W - L - R, plotH = H - T - B;
  const y = (v) => T + plotH - v * plotH;
  let svg = '<svg class="chart" viewBox="0 0 ' + W + " " + H +
    '" role="img" aria-label="Graphique comparatif de divergence">';
  for (let g = 0; g <= 4; g++) {
    const v = g / 4, yy = y(v);
    svg += '<line class="grid-line" x1="' + L + '" y1="' + yy + '" x2="' + (W - R) +
      '" y2="' + yy + '"/><text x="' + (L - 8) + '" y="' + (yy + 4) +
      '" text-anchor="end">' + esc(fmtNum(v, 2)) + "</text>";
  }
  svg += '<line class="axis" x1="' + L + '" y1="' + (T + plotH) + '" x2="' +
    (W - R) + '" y2="' + (T + plotH) + '"/>';
  const groupW = plotW / Math.max(groups.length, 1);
  const barW = Math.min(34, (groupW * 0.72) / Math.max(seriesNames.length, 1));
  groups.forEach((group, gi) => {
    const cx = L + groupW * gi + groupW / 2;
    group.values.forEach((v, si) => {
      if (v == null || !Number.isFinite(v)) return;
      const bx = cx - (barW * seriesNames.length) / 2 + si * barW;
      const bh = Math.max(v * plotH, v > 0 ? 2 : 0);
      svg += '<rect x="' + bx.toFixed(1) + '" y="' + (T + plotH - bh).toFixed(1) +
        '" width="' + (barW - 3).toFixed(1) + '" height="' + bh.toFixed(1) +
        '" rx="3" fill="' + PALETTE[si % PALETTE.length] + '"><title>' +
        esc(group.label) + " · " + esc(seriesNames[si]) + " : " +
        esc(fmtNum(v, 3)) + "</title></rect>";
      svg += '<text x="' + (bx + barW / 2 - 1).toFixed(1) + '" y="' +
        (T + plotH - bh - 5).toFixed(1) + '" text-anchor="middle">' +
        esc(fmtNum(v, 2)) + "</text>";
    });
    const label = group.label.length > 18 ? group.label.slice(0, 17) + "…" : group.label;
    svg += '<text x="' + cx + '" y="' + (H - 30) + '" text-anchor="middle">' +
      esc(label) + "</text>";
  });
  return svg + "</svg>";
}

/* ---------------- Rendu : état global ---------------- */
function chainBadge(chain) {
  if (chain === null || chain === undefined) return badge("inconnu");
  if (typeof chain === "boolean") return chain ? badge("valide", "ok") : badge("INVALIDE", "bad");
  if (typeof chain === "object") {
    if (chain.empty) return badge("vide");
    const extra = chain.count != null ? " (" + fmtNum(chain.count) + ")" : "";
    return chain.valid ? badge("valide" + extra, "ok") : badge("INVALIDE" + extra, "bad");
  }
  return badge(String(chain));
}
function countOf(value) {
  if (Array.isArray(value)) return value.length;
  if (typeof value === "number") return value;
  return null;
}
const ENGINE_DEFS = [
  ["chronos", "CHRONOS", "Phase, attention et pression dans le temps propre"],
  ["tdi002", "TDI-002", "Sessions, temps actif, échéances et pression"],
  ["tdi001", "TDI-001", "Trajectoire temporelle et profil"],
  ["cognition", "Cognition", "Mémoire, décisions, corrections, politique"],
  ["identity", "Identité", "Genèse et révisions chaînées"],
  ["provenance", "Provenance", "Origine tracée de chaque fait"],
];
function engineOn(engines, key) {
  const e = engines && engines[key];
  return Boolean(e && typeof e === "object" && Object.keys(e).length);
}
function renderOverview(state) {
  const inst = state.instance || {};
  const clock = state.clock || inst.clock || {};
  const health = state.health || {};
  const counters = state.counters || {};
  const engines = state.engines || {};

  const kpis = [
    ["Événements journal", counters.journal_events],
    ["Mémoires", counters.memories],
    ["Décisions", counters.decisions],
    ["Corrections", counters.corrections],
    ["Ticks", counters.ticks],
    ["Échéances", counters.deadlines],
    ["Actions libres", counters.free_actions],
    ["Mémoires self", counters.self_memories],
    ["Travaux ouverts", counters.works_open],
    ["Conséquences", counters.consequences],
    ["Divergences", countOf(health.divergences)],
    ["Outbox en attente", countOf(health.outbox_pending)],
  ];
  $("kpi-grid").innerHTML = kpis.map(([label, v]) =>
    '<div class="kpi"><div class="kpi-value">' + esc(fmtNum(v)) +
    '</div><div class="kpi-label">' + esc(label) + "</div></div>").join("");

  $("health-detail").innerHTML = kvHtml([
    ["État général", health.ok === true ? badge("sain", "ok")
      : health.ok === false ? badge("à examiner", "warn") : badge("inconnu")],
    ["Chaîne du journal", chainBadge(health.journal_chain)],
    ["Chaîne d'identité", chainBadge(health.identity_chain)],
    ["Chaîne de provenance", chainBadge(health.provenance_chain)],
    ["Divergences détectées", esc(fmtNum(countOf(health.divergences)))],
    ["Intentions outbox en attente", esc(fmtNum(countOf(health.outbox_pending)))],
  ]);

  $("instance-detail").innerHTML = kvHtml([
    ["Nom", esc(dash(inst.name)) + (inst.demo ? " " + badge("DÉMO", "warn") : "")],
    ["Identifiant", '<span class="mono">' + esc(dash(inst.instance_id)) + "</span>"],
    ["Utilisateur", esc(dash(inst.user_id))],
    ["Modèle / provider", inst.model_id
      ? esc(inst.model_id) + " · " + esc(dash(inst.provider))
      : "<strong>Aucun modèle réel introduit</strong> — en attente d'une vraie IA (Porte des IA)"],
    ["Version du modèle", esc(dash(inst.model_version))],
    ["État de vie", esc(dash(inst.life_state))],
    ["Horloge", esc(dash(clock.mode)) + " — " + esc(fmtDate(clock.now_iso))],
    ["Temps monotone", esc(fmtNum(clock.monotonic, 1)) + (clock.monotonic != null ? " s" : "")],
    ["Créée le", esc(fmtDate(inst.created_at))],
    ["Parent", inst.parent_instance_id
      ? '<span class="mono">' + esc(shortHash(inst.parent_instance_id)) + "</span>" : "—"],
  ]);

  $("engine-chips").innerHTML = ENGINE_DEFS.map(([key, title]) => {
    const on = engineOn(engines, key);
    return '<span class="chip"><span class="dot ' + (on ? "dot-on" : "dot-off") +
      '"></span>' + esc(title) + " " + (on ? "actif" : "absent") + "</span>";
  }).join("") + modulationChip(state);

  renderRecent(state.recent_events || []);
  renderIdentity(state);
  renderEngines(state);
  renderTemporalSelf(state);
  renderSelfSnapshot(state);
  renderAutonomySettings(state);
  updateHeaderBadges(state);
}
function renderTemporalSelf(state) {
  const el = $("temporal-self");
  if (!el) return;
  const ts = state.temporal_self || {};
  const mod = state.modulation || {};
  const ident = ts.identity_temporal || {};
  if (!Object.keys(ts).length) {
    el.innerHTML = emptyState("Portrait temporel indisponible pour cette instance.");
    return;
  }
  const deadlines = Array.isArray(ts.deadlines) ? ts.deadlines : [];
  el.innerHTML = kvHtml([
    ["Modulation temporelle", mod.enabled
      ? badge("ACTIVE — le temps agit", "warn") : badge("coupée (ablation / ancienne instance)", "ok")],
    ["Version de politique", esc(dash(mod.policy_version))],
    ["Née le", esc(fmtDate(ts.born_at))],
    ["Âge", esc(fmtDuration(ts.age_seconds)) +
      (ts.age_days != null ? " (" + esc(fmtNum(ts.age_days, 3)) + " jours)" : "")],
    ["Horloge", esc(dash(ts.clock_mode))],
    ["Phase", esc(dash(ts.phase))],
    ["Continuité", esc(dash(ts.continuity_state))],
    ["Absence en cours / dernière", esc(fmtDuration(ts.absence_duration_seconds))],
    ["Dernière interaction", esc(fmtDate(ts.last_interaction_at))],
    ["Pression d'échéance effective", pressureBar(ts.deadline_pressure_effective)],
    ["Sessions", esc(fmtNum(ident.sessions))],
    ["Absences traversées", esc(fmtNum(ident.absences_traversed))],
    ["Reprises", esc(fmtNum(ident.resumptions))],
    ["Interactions / décisions / corrections",
      esc(fmtNum(ident.interactions)) + " / " + esc(fmtNum(ident.decisions)) +
      " / " + esc(fmtNum(ident.corrections))],
    ["Événements journalisés", esc(fmtNum(ident.journal_events))],
  ]) + (deadlines.length
    ? "<h3>Échéances — pression calculée</h3>" + deadlines.map((d) =>
        '<div class="memory-item"><div class="memory-head"><span>' +
        esc(dash(d.title || d.label)) + '</span><span class="hint">due ' +
        esc(fmtDate(d.due_at)) + " · reste " + esc(fmtDuration(d.seconds_remaining)) +
        (d.overdue ? " · " + badge("dépassée", "bad") : "") +
        '</span></div><p>Pression effective ' + pressureBar(d.pressure_effective) +
        ' <span class="hint">(TDI ' + esc(fmtNum(d.pressure, 3)) +
        " · calculée " + esc(fmtNum(d.pressure_computed, 3)) + ")</span></p></div>"
      ).join("")
    : '<p class="hint">Aucune échéance : pression temporelle nulle pour le moment.</p>');
}
function renderSelfSnapshot(state) {
  const el = $("self-snapshot-detail");
  if (!el) return;
  const payload = state.self_snapshot_latest;
  if (!payload || !payload.snapshot) {
    el.innerHTML = '<p class="hint">Aucun snapshot de soi journalisé pour le moment. ' +
      "Il est pris automatiquement avant chaque question/décision quand le temps causal est actif, " +
      "ou à la demande ci-dessus.</p>";
    return;
  }
  const snap = payload.snapshot;
  const delta = payload.delta || {};
  const top = Array.isArray(snap.top_memories_by_salience)
    ? snap.top_memories_by_salience : [];
  el.innerHTML = "<h3>Dernier snapshot de soi — " + esc(fmtDate(snap.taken_at)) +
    ' <span class="mono">' + esc(shortHash(snap.snapshot_hash)) + "</span></h3>" +
    kvHtml([
      ["Horloge", esc(dash(snap.clock && snap.clock.mode)) + " · âge " +
        esc(fmtDuration(snap.clock && snap.clock.age_seconds))],
      ["Phase / continuité", esc(dash(snap.state && snap.state.phase)) + " / " +
        esc(dash(snap.state && snap.state.continuity_state))],
      ["Absence", esc(fmtDuration(snap.state && snap.state.absence_duration_seconds))],
      ["Pression d'échéance", pressureBar(snap.state && snap.state.deadline_pressure_effective)],
      ["Delta vs précédent", delta.elapsed_seconds != null
        ? esc(fmtDuration(delta.elapsed_seconds)) + " écoulés · phase " +
          esc(dash(delta.phase_before)) + " → " + esc(dash(delta.phase_now)) +
          " · pression Δ " + esc(fmtNum(delta.deadline_pressure_delta, 3))
        : "premier snapshot"],
      ["Compteurs", esc(fmtValue(snap.counters))],
    ]) + (top.length
      ? "<h3>Mémoires principales par saillance</h3>" + top.map((m) =>
          '<div class="memory-item"><span>' + badge(m.kind || "mémoire") +
          '</span> <span class="hint">âge ' + esc(fmtNum(m.age_days, 2)) +
          " j · importance " + esc(fmtNum(m.importance)) + "</span><p>Saillance " +
          pressureBar(m.salience) + "</p></div>").join("")
      : "");
}
function modulationChip(state) {
  const mod = state.modulation || (state.instance && state.instance.modulation) || {};
  return '<span class="chip"><span class="dot ' + (mod.enabled ? "dot-on" : "") +
    '"></span>Temps causal ' + (mod.enabled ? "ACTIF" : "coupé") +
    (mod.policy_version ? " · " + esc(mod.policy_version) : "") + "</span>";
}
function updateHeaderBadges(state) {
  const inst = state.instance || {};
  $("demo-badge").hidden = !inst.demo;
  const life = $("life-badge");
  life.hidden = !inst.life_state;
  life.textContent = inst.life_state || "—";
  life.className = "pill " + (inst.life_state === "running" ? "pill-ok"
    : inst.life_state === "interrupted" ? "pill-bad" : "pill-muted");
}
function eventRow(ev) {
  const payload = ev.payload && typeof ev.payload === "object" ? ev.payload : {};
  const summary = payload.text || payload.content || payload.query ||
    payload.title || payload.selected_action || payload.action || "";
  return "<tr><td>" + esc(fmtNum(ev.revision)) + "</td><td>" +
    badge(ev.type || "—") + "</td><td>" + esc(fmtDate(ev.occurred_at)) +
    '</td><td class="mono" title="' + esc(ev.hash || "") + '">' +
    esc(shortHash(ev.hash)) + "</td><td>" + esc(dash(ev.cause)) +
    '</td><td class="mono">' + esc(ev.parent_id ? shortHash(ev.parent_id) : "—") +
    "</td><td>" + esc(String(summary).slice(0, 90)) + "</td></tr>";
}
function eventsTable(events) {
  if (!events.length) return emptyState("Aucun événement pour ce filtre. L'histoire commencera à la première interaction.");
  return "<table><thead><tr><th>Rév.</th><th>Type</th><th>Quand (horloge instance)</th>" +
    "<th>Hash</th><th>Cause</th><th>Parent</th><th>Résumé</th></tr></thead><tbody>" +
    events.map(eventRow).join("") + "</tbody></table>";
}
function renderRecent(events) {
  $("recent-events").innerHTML = events.length
    ? '<div class="table-wrap">' + eventsTable(events) + "</div>"
    : emptyState("Le journal est encore vide.");
}

/* ---------------- Rendu : identité & moteurs ---------------- */
function renderIdentity(state) {
  const inst = state.instance || {};
  const identityEngine = (state.engines && state.engines.identity) || {};
  const identity = identityEngine.identity || {};
  $("identity-detail").innerHTML = kvHtml([
    ["Genèse (création)", esc(fmtDate(inst.created_at))],
    ["État de vie", esc(dash(inst.life_state))],
    ["Révisions d'identité", esc(fmtNum(identityEngine.events))],
    ["Chaîne d'identité", chainBadge(
      identityEngine.chain_valid != null ? identityEngine.chain_valid
        : state.health && state.health.identity_chain)],
    ["Hash de configuration", '<span class="mono" title="' + esc(inst.config_hash || "") +
      '">' + esc(shortHash(inst.config_hash)) + "</span>"],
    ["Instance parente", inst.parent_instance_id
      ? '<span class="mono">' + esc(inst.parent_instance_id) + "</span>" : "— (genèse originale)"],
    ["Nom d'identité", esc(dash(identity.name || identity.instance_name))],
    ["Version d'identité", esc(fmtNum(identity.version != null ? identity.version
      : identity.revision))],
  ]) + (Object.keys(identity).length
    ? "<h3>Détail identité</h3>" + kvHtml(Object.entries(identity)
        .filter(([k]) => !["name", "instance_name", "version", "revision"].includes(k))
        .slice(0, 14)
        .map(([k, v]) => [k, '<span class="' +
          (typeof v === "string" && v.length > 40 ? "mono" : "") + '">' +
          esc(fmtValue(v)) + "</span>"]))
    : '<p class="hint">Aucun détail d\'identité fourni par le moteur pour le moment.</p>');

  const selfModel = state.self_model || {};
  const entries = Object.entries(selfModel).slice(0, 20);
  $("self-model-detail").innerHTML = entries.length
    ? kvHtml(entries.map(([k, v]) => [k, esc(fmtValue(v))]))
    : emptyState("Modèle de soi pas encore constitué : il se dérive de l'histoire accumulée.");
}
function renderEngines(state) {
  const engines = state.engines || {};
  const mod = state.modulation || (state.instance && state.instance.modulation) || {};
  const ts = state.temporal_self || {};
  $("modulation-state").innerHTML = kvHtml([
    ["État", mod.enabled ? badge("ACTIVE — le temps agit", "warn")
      : badge("coupée — représentation 0.11", "ok")],
    ["Version de politique", esc(dash(mod.policy_version))],
    ["Bonus maximal (classement par règles)", esc(fmtNum(mod.max_bonus, 3))],
    ["Âge de l'instance", esc(fmtDuration(ts.age_seconds))],
    ["Pression d'échéance effective", pressureBar(ts.deadline_pressure_effective)],
    ["Effets quand active", "portrait temporel de soi · âge et saillance des mémoires · pression calculée · temporal_fit effectif des candidats — quantités journalisées, aucun texte de consigne ajouté"],
  ]);
  $("engines-grid").innerHTML = ENGINE_DEFS.map(([key, title, role]) => {
    const data = engines[key];
    const on = engineOn(engines, key);
    let body;
    if (!on) {
      body = emptyState("Moteur absent ou sans données dans state().");
    } else {
      const pairs = Object.entries(data).slice(0, 12).map(([k, v]) =>
        [k, esc(fmtValue(v))]);
      body = kvHtml(pairs);
    }
    return '<article class="card engine-card"><h2><span class="dot ' +
      (on ? "dot-on" : "dot-off") + '"></span>' + esc(title) + "</h2>" +
      '<p class="engine-role">' + esc(role) + "</p>" + body + "</article>";
  }).join("");
}

/* ---------------- Rendu : trajectoire ---------------- */
function pickNumber(obj, keys) {
  for (const k of keys) {
    if (obj && typeof obj[k] === "number" && Number.isFinite(obj[k])) return obj[k];
  }
  return null;
}
async function loadTrajectory() {
  if (!currentId) return;
  try {
    const data = await api(instancePath("/trajectory?limit=500"));
    const ticks = Array.isArray(data.ticks) ? data.ticks : [];
    const attention = ticks.map((t) => pickNumber(t, ["attention", "attention_level"]));
    const pressure = ticks.map((t) => pickNumber(t, ["pressure", "temporal_pressure"]));
    const labels = ticks.map((t) => {
      const when = t.observed_at || t.at || t.timestamp || t.occurred_at || t.now_iso || t.time;
      const d = when ? new Date(when) : null;
      return d && !Number.isNaN(d.getTime())
        ? d.toLocaleDateString("fr-FR", { day: "2-digit", month: "short" })
        : (t.tick != null ? "#" + t.tick : "");
    });
    const series = [
      { name: "Attention", color: PALETTE[0], points: attention },
      { name: "Pression temporelle", color: PALETTE[2], points: pressure },
    ].filter((s) => s.points.some((p) => p != null));
    if (!ticks.length || !series.length) {
      $("trajectory-chart").innerHTML = emptyState(
        "Pas encore de ticks mesurés. Interagissez, avancez le temps ou lancez un tick : la trajectoire se dessinera à partir des relevés réels.");
      $("trajectory-legend").innerHTML = "";
    } else {
      $("trajectory-chart").innerHTML = lineChart(series, labels);
      const phases = [];
      ticks.forEach((t) => {
        if (t.phase && phases[phases.length - 1] !== t.phase) phases.push(t.phase);
      });
      $("trajectory-legend").innerHTML = legendHtml(series) +
        '<span class="legend-item">' + ticks.length + " tick(s)</span>" +
        (phases.length ? '<span class="legend-item">Phases : ' +
          esc(phases.join(" → ")) + "</span>" : "");
    }
    const sessions = Array.isArray(data.sessions) ? data.sessions : [];
    $("sessions-list").innerHTML = sessions.length
      ? '<div class="table-wrap"><table><thead><tr><th>Session</th><th>Début</th><th>Fin / reprise</th><th>Durée / absence</th></tr></thead><tbody>' +
        sessions.slice(-30).map((s, i) => "<tr><td>" +
          esc(dash(s.session_id ? shortHash(s.session_id) : i + 1)) + "</td><td>" +
          esc(fmtDate(s.started_at || s.start || s.opened_at)) +
          (s.continuity_state ? " " + badge(s.continuity_state) : "") + "</td><td>" +
          esc(fmtDate(s.ended_at || s.end || s.resumed_at || s.closed_at)) + "</td><td>" +
          esc(fmtValue(s.active_seconds != null ? "actif " + fmtNum(s.active_seconds) + " s"
            : s.duration_seconds != null ? fmtNum(s.duration_seconds) + " s"
            : s.absence_seconds != null ? "absence " + fmtNum(s.absence_seconds) + " s"
            : s.session_gap_seconds != null ? "écart " + fmtNum(s.session_gap_seconds) + " s"
            : s.duration)) + "</td></tr>").join("") + "</tbody></table></div>"
      : emptyState("Aucune session enregistrée pour le moment.");
    const profile = data.profile || {};
    const v04 = data.chronos_v04 || {};
    const entries = [["CHRONOS v0.4 profils persistés",
        v04.persisted_profiles != null ? v04.persisted_profiles
          : "non mesuré"],
      ["CHRONOS v0.4 alimentation", v04.alimentation || ""],
      ...Object.entries(profile)].slice(0, 18);
    $("trajectory-profile").innerHTML = entries.length
      ? kvHtml(entries.map(([k, v]) => [k, esc(fmtValue(v))]))
      : emptyState("Profil temporel pas encore constitué.");
  } catch (e) {
    $("trajectory-chart").innerHTML = emptyState("Trajectoire indisponible : " + e.message);
  }
}

/* ---------------- Rendu : histoire ---------------- */
async function loadHistory() {
  if (!currentId) return;
  const q = "?limit=" + historyState.limit + "&offset=" + historyState.offset +
    (historyState.type ? "&type=" + encodeURIComponent(historyState.type) : "");
  try {
    const data = await api(instancePath("/history" + q));
    const events = Array.isArray(data.events) ? data.events : [];
    historyState.count = events.length;
    $("history-table").innerHTML = eventsTable(events);
    $("history-page-info").textContent = events.length
      ? "Événements " + (historyState.offset + 1) + "–" +
        (historyState.offset + events.length) +
        (historyState.type ? " · type « " + historyState.type + " »" : "")
      : "Aucun événement";
    $("history-prev").disabled = historyState.offset === 0;
    $("history-next").disabled = events.length < historyState.limit;
  } catch (e) {
    $("history-table").innerHTML = emptyState("Histoire indisponible : " + e.message);
  }
}

/* ---------------- Rendu : mémoire & décisions ---------------- */
async function loadDeadlines() {
  if (!currentId) return;
  try {
    const data = await api(instancePath("/deadlines"));
    const items = Array.isArray(data.deadlines) ? data.deadlines : [];
    $("deadlines-list").innerHTML = items.length
      ? items.slice(0, 8).map((d) => "<div>" + badge(d.status || "échéance") +
          " " + esc(dash(d.title)) + " — " + esc(fmtDate(d.due_at)) + "</div>").join("")
      : '<div class="hint">Aucune échéance enregistrée.</div>';
  } catch (e) {
    $("deadlines-list").innerHTML = '<div class="hint">Échéances indisponibles.</div>';
  }
}
function scoreEntries(decision) {
  const scores = decision.scores;
  const out = [];
  if (Array.isArray(scores)) {
    scores.forEach((s) => {
      if (s && typeof s === "object") {
        const id = s.action_id || s.action || s.id;
        const v = pickNumber(s, ["score", "total", "value", "final_score"]);
        if (id && v != null) out.push([String(id), v]);
      }
    });
  } else if (scores && typeof scores === "object") {
    Object.entries(scores).forEach(([id, v]) => {
      if (typeof v === "number") out.push([id, v]);
      else if (v && typeof v === "object") {
        const n = pickNumber(v, ["score", "total", "value", "final_score"]);
        if (n != null) out.push([id, n]);
      }
    });
  }
  return out.sort((a, b) => b[1] - a[1]);
}
async function loadMemory() {
  if (!currentId) return;
  try {
    const [mem, dec] = await Promise.all([
      api(instancePath("/memories?limit=50")),
      api(instancePath("/decisions?limit=50")),
    ]);
    const memories = Array.isArray(mem.memories) ? mem.memories : [];
    $("memories-list").innerHTML = memories.length
      ? memories.map((m) =>
          '<div class="memory-item"><div class="memory-head"><span>' +
          badge(m.kind || "mémoire") + " " +
          (m.origin === "self" || m.provenance === "self"
            ? badge("self — auto-écrite", "warn")
            : badge("opérateur")) + '</span><span class="hint">' +
          esc(fmtDate(m.recorded_at || m.created_at || m.occurred_at)) + " · importance " + esc(fmtNum(m.importance)) +
          (m.age_seconds != null ? " · âge " + esc(fmtDuration(m.age_seconds)) : "") +
          "</span></div><p>" + esc(dash(m.content)) + "</p>" +
          (m.temporal_salience && typeof m.temporal_salience.salience === "number"
            ? "<p>Saillance temporelle " + pressureBar(m.temporal_salience.salience) +
              ' <span class="hint">(tau ' + esc(fmtNum(m.temporal_salience.tau_days, 0)) +
              " j · âge " + esc(fmtNum(m.temporal_salience.age_days, 2)) + " j)</span></p>"
            : "") +
          (m.provenance ? '<p class="hint">Provenance : ' + esc(m.provenance) + "</p>" : "") +
          "</div>").join("")
      : emptyState("Aucune mémoire pour le moment. Mémorisez un fait depuis la vue d'ensemble.");
    lastDecisions = Array.isArray(dec.decisions) ? dec.decisions : [];
    $("decisions-list").innerHTML = lastDecisions.length
      ? lastDecisions.map((d) => {
          const entries = scoreEntries(d);
          const max = Math.max(1, ...entries.map(([, v]) => Math.abs(v)));
          const bars = entries.map(([id, v]) =>
            '<div class="score-row"><span>' + esc(id) +
            (id === d.selected_action ? " " + badge("choisi", "warn") : "") +
            '</span><span class="score-bar"><span class="score-fill' +
            (id === d.selected_action ? " is-selected" : "") +
            '" style="display:block;width:' + Math.max(0, Math.min(100, (v / max) * 100)) +
            '%"></span></span><span class="score-value">' + esc(fmtNum(v, 3)) +
            "</span></div>").join("");
          const rationale = Array.isArray(d.rationale) ? d.rationale : [];
          const mod = d.modulation || d.temporal_modulation || {};
          const candRows = (Array.isArray(d.candidates) ? d.candidates : [])
            .filter((c) => c && c.temporal_fit_effective != null)
            .map((c) => "<tr><td>" + esc(c.action_id) + "</td><td>" +
              esc(fmtNum(c.temporal_fit_original, 3)) + "</td><td><strong>" +
              esc(fmtNum(c.temporal_fit_effective, 3)) + "</strong></td><td>" +
              esc(fmtNum(c.temporal_consequences &&
                c.temporal_consequences.deadline_pressure, 3)) +
              "</td><td>" + esc(fmtDuration(c.temporal_consequences &&
                c.temporal_consequences.nearest_deadline_seconds_remaining)) +
              "</td></tr>").join("");
          const fitTable = candRows
            ? '<div class="table-wrap"><table><thead><tr><th>Candidat</th>' +
              "<th>temporal_fit origine</th><th>effectif (temps réel de l'instance)</th>" +
              "<th>Pression</th><th>Échéance proche</th></tr></thead><tbody>" +
              candRows + "</tbody></table></div>"
            : "";
          return '<div class="decision"><div class="decision-head">' +
            '<span class="decision-query">' + esc(dash(d.query)) + "</span>" +
            '<span class="hint">' + esc(fmtDate(d.created_at)) + "</span></div>" +
            "<p>Action choisie : <strong>" + esc(dash(d.selected_action)) +
            "</strong> · confiance " + esc(fmtNum(d.confidence, 3)) +
            (d.policy_version ? " · politique " + esc(d.policy_version) : "") + "</p>" +
            (bars || '<p class="hint">Scores non fournis pour cette décision.</p>') +
            fitTable +
            (Array.isArray(mod.effects) && mod.effects.length
              ? '<p class="hint">Effets temporels journalisés : ' +
                esc(mod.effects.join(", ")) + "</p>" : "") +
            (rationale.length ? '<ul class="rationale">' +
              rationale.map((r) => "<li>" + esc(fmtValue(r)) + "</li>").join("") + "</ul>" : "") +
            '<p class="hint">Preuves : ' +
            esc(Array.isArray(d.evidence_ids) && d.evidence_ids.length
              ? d.evidence_ids.map(shortHash).join(", ") : "—") +
            " · Modulation : " + (mod.enabled ? "activée" : "désactivée") +
            ' · <span class="mono">' + esc(shortHash(d.decision_id)) + "</span></p></div>";
        }).join("")
      : emptyState("Aucune décision pour le moment. Posez une question avec des candidats ci-dessus.");
    const select = $("correct-decision");
    select.innerHTML = lastDecisions.length
      ? lastDecisions.map((d) => '<option value="' + esc(d.decision_id || "") + '">' +
          esc(String(d.query || d.decision_id || "décision").slice(0, 70)) +
          " → " + esc(dash(d.selected_action)) + "</option>").join("")
      : '<option value="">Aucune décision à corriger</option>';
    suggestCorrection();
  } catch (e) {
    $("memories-list").innerHTML = emptyState("Mémoire indisponible : " + e.message);
    $("decisions-list").innerHTML = emptyState("Décisions indisponibles : " + e.message);
  }
}
function suggestCorrection() {
  const id = $("correct-decision").value;
  const decision = lastDecisions.find((d) => String(d.decision_id) === String(id));
  if (!decision) return;
  const candidates = Array.isArray(decision.candidates) ? decision.candidates : [];
  const alternative = candidates
    .map((c) => c && (c.action_id || c.action))
    .find((a) => a && a !== decision.selected_action);
  if (alternative && !$("correct-action").value) {
    $("correct-action").value = alternative;
  }
}

/* ---------------- Rendu : A/B ---------------- */
function divergenceOf(metric, horizon) {
  if (!metric || typeof metric !== "object") return null;
  const dr = metric.divergence_rate;
  if (typeof dr === "number") return dr;
  if (dr && typeof dr === "object") {
    const v = dr[horizon] != null ? dr[horizon] : dr[String(horizon)];
    return typeof v === "number" ? v : null;
  }
  return null;
}
function renderAbReport(report) {
  $("ab-result-card").hidden = false;
  const arms = Array.isArray(report.arms) && report.arms.length
    ? report.arms : Object.keys(report.metrics || {}).filter((k) => k !== "attribution");
  const horizons = Array.isArray(report.horizons_days) && report.horizons_days.length
    ? report.horizons_days : [0, 7, 30];
  const metrics = report.metrics || {};
  const groups = arms.map((arm) => ({
    label: arm,
    values: horizons.map((h) => divergenceOf(metrics[arm], h)),
  }));
  const hasData = groups.some((g) => g.values.some((v) => v != null));
  const seriesNames = horizons.map((h) => "J+" + h);
  $("ab-chart").innerHTML = hasData
    ? barChart(groups, seriesNames)
    : emptyState("Le rapport ne contient pas de taux de divergence exploitables.");
  $("ab-legend").innerHTML = hasData
    ? legendHtml(seriesNames.map((name, i) => ({ name: "Horizon " + name, color: PALETTE[i % PALETTE.length] }))) +
      '<span class="legend-item">Divergence vs présent seul (0–1)</span>'
    : "";
  $("ab-metrics").innerHTML = arms.length
    ? "<table><thead><tr><th>Bras</th>" +
      horizons.map((h) => "<th>Divergence J+" + esc(h) + "</th>").join("") +
      "<th>Variance intra-bras</th><th>Persistance</th><th>Regret moyen</th></tr></thead><tbody>" +
      arms.map((arm) => {
        const m = metrics[arm] || {};
        return "<tr><td>" + badge(arm) + "</td>" +
          horizons.map((h) => "<td>" + esc(fmtNum(divergenceOf(m, h), 3)) + "</td>").join("") +
          "<td>" + esc(fmtNum(m.intra_arm_variance, 4)) + "</td><td>" +
          esc(fmtNum(m.persistence, 3)) + "</td><td>" +
          esc(fmtNum(m.mean_regret, 3)) + "</td></tr>";
      }).join("") + "</tbody></table>"
    : emptyState("Aucune métrique par bras dans ce rapport.");
  $("ab-summary").textContent = report.summary_markdown || "—";
  const limits = Array.isArray(report.limits) ? report.limits : [];
  $("ab-limits").innerHTML = limits.length
    ? limits.map((l) => "<li>" + esc(l) + "</li>").join("")
    : "<li>—</li>";
}
async function loadAbRuns() {
  try {
    const data = await api("/api/ab");
    const runs = Array.isArray(data.runs) ? data.runs : [];
    $("ab-runs").innerHTML = runs.length
      ? runs.map((r) => '<div class="event-item"><div class="decision-head"><span class="mono">' +
          esc(shortHash(r.run_id)) + '</span><span class="hint">' +
          esc(fmtDate(r.created_at)) + "</span></div><p class=\"hint\">Base " +
          '<span class="mono">' + esc(shortHash(r.base_instance_id)) + "</span> · bras " +
          esc(fmtValue(r.arms)) + " · répétitions " + esc(fmtNum(r.repetitions)) +
          '</p><button type="button" class="btn btn-ghost" data-run-id="' +
          esc(r.run_id || "") + '">Voir ce run</button></div>').join("")
      : emptyState("Aucun run A/B pour le moment.");
    $("ab-runs").querySelectorAll("[data-run-id]").forEach((btn) => {
      btn.addEventListener("click", () => runAction(btn, async () => {
        const report = await api("/api/ab/" + encodeURIComponent(btn.dataset.runId));
        renderAbReport(report);
      }));
    });
  } catch (e) {
    $("ab-runs").innerHTML = emptyState("Runs A/B indisponibles : " + e.message);
  }
}

/* ---------------- Porte des IA ---------------- */
let llmProviders = [];

function llmFormConfig() {
  const seedRaw = $("llm-seed").value;
  return {
    provider: $("llm-provider").value,
    model_id: $("llm-model").value.trim(),
    base_url: $("llm-base-url").value.trim() || undefined,
    temperature: Number($("llm-temperature").value) || 0,
    seed: seedRaw === "" ? undefined : Number(seedRaw),
    max_tokens: Number($("llm-max-tokens").value) || 512,
  };
}
function syncLlmPresets() {
  const provider = llmProviders.find((p) => p.provider === $("llm-provider").value);
  const presets = (provider && provider.presets) || [];
  $("llm-preset").innerHTML = presets.length
    ? presets.map((preset, i) => '<option value="' + i + '">' +
        esc(preset.name) + " — " + esc(preset.base_url) + "</option>").join("")
    : '<option value="">—</option>';
  $("llm-preset").disabled = !presets.length;
  if (provider) {
    if (!$("llm-base-url").value) {
      $("llm-base-url").placeholder = provider.default_base_url || "—";
    }
    if (!$("llm-model").value && provider.default_model) {
      $("llm-model").value = provider.default_model;
    }
  }
}
async function loadLlmProviders() {
  try {
    const data = await api("/api/llm/providers");
    llmProviders = Array.isArray(data.providers) ? data.providers : [];
    $("llm-providers").innerHTML = llmProviders.map((p) =>
      '<article class="card engine-card"><h2>' + esc(p.label) + " " +
      badge(p.provider) + "</h2>" +
      '<p class="engine-role">' + esc(p.note || "") + "</p>" +
      kvHtml([
        ["État", p.configured ? badge("configuré", "ok") : badge("clé manquante", "warn")],
        ["Clé", p.requires_key
          ? (p.key_present ? "présente (" + esc(p.key_source || "?") + ")" : "absente")
          : "non requise"],
        ["Base URL par défaut", '<span class="mono">' + esc(dash(p.default_base_url)) + "</span>"],
        ["Variables d'environnement", '<span class="mono">' +
          esc((p.env_keys || []).join(", ") || "—") + "</span>"],
      ]) + "</article>").join("");
    const select = $("llm-provider");
    const previous = select.value;
    select.innerHTML = llmProviders.map((p) =>
      '<option value="' + esc(p.provider) + '">' + esc(p.label) + "</option>").join("");
    if (previous && llmProviders.some((p) => p.provider === previous)) {
      select.value = previous;
    } else if (llmProviders.some((p) => p.provider === "ollama")) {
      select.value = "ollama";
    }
    syncLlmPresets();
  } catch (e) {
    $("llm-providers").innerHTML = emptyState("Providers indisponibles : " + e.message);
  }
}
function renderLlmCurrent() {
  const llm = (currentState && currentState.llm) || null;
  const inst = (currentState && currentState.instance) || {};
  if (!llm) {
    $("llm-current").innerHTML =
      emptyState("Choisissez une instance pour voir son modèle.");
  } else if (!llm.configured) {
    $("llm-current").innerHTML =
      '<div class="empty-state"><strong>Aucun modèle réel introduit.</strong>' +
      "<p>Cette instance est en attente d'une vraie IA : introduisez-en une " +
      "ci-contre (Ollama local, OpenAI-compatible, Anthropic ou Gemini). " +
      "La machine ne simule aucune réponse ni décision.</p></div>" +
      kvHtml([
        ["Instance", esc(dash(inst.name))],
        ["Appels / erreurs", esc(fmtNum(llm.calls)) + " / " + esc(fmtNum(llm.errors))],
      ]);
  } else {
    $("llm-current").innerHTML = kvHtml([
      ["Instance", esc(dash(inst.name))],
      ["Provider / modèle", esc(dash(llm.provider)) + " / " +
        '<span class="mono">' + esc(dash(llm.model_id)) + "</span>"],
      ["Température / seed", esc(fmtNum(llm.temperature)) + " / " + esc(dash(llm.seed))],
      ["Config hash", '<span class="mono">' + esc(shortHash(llm.config_hash)) + "</span>"],
      ["Appels / erreurs", esc(fmtNum(llm.calls)) + " / " + esc(fmtNum(llm.errors))],
    ]);
  }
}
async function loadLlmCalls() {
  renderLlmCurrent();
  if (!currentId) {
    $("llm-calls").innerHTML = emptyState("Aucune instance sélectionnée.");
    return;
  }
  try {
    const data = await api(instancePath("/llm/calls?limit=30"));
    const calls = Array.isArray(data.calls) ? data.calls : [];
    $("llm-calls").innerHTML = calls.length
      ? calls.map((call) => {
          const usage = call.usage || {};
          const head = '<div class="decision-head"><span>' +
            badge(call.purpose || "appel") + " " +
            (call.status === "ok" ? badge("ok", "ok") : badge("erreur", "bad")) +
            '</span><span class="hint">' + esc(fmtDate(call.occurred_at)) + "</span></div>";
          const meta = '<p class="hint">' + esc(dash(call.provider)) + " / " +
            '<span class="mono">' + esc(dash(call.model_returned || call.model_id)) + "</span>" +
            " · bras " + esc(dash(call.arm)) +
            " · latence " + esc(fmtNum(call.latency_seconds, 3)) + " s" +
            " · tokens " + esc(fmtNum(usage.total_tokens)) +
            " · contexte <span class=\"mono\">" + esc(shortHash(call.context_hash)) + "</span></p>";
          const body = call.error
            ? '<p class="status-line is-error">' + esc(call.error.message || call.error.kind) + "</p>"
            : '<p>' + esc(String(call.output || "").slice(0, 600)) + "</p>";
          const details = '<details class="payload"><summary>Prompt, contexte et provenance</summary><pre>' +
            esc(JSON.stringify({ prompt: call.prompt, context: call.context,
              provenance: call.context_provenance }, null, 2)) + "</pre></details>";
          return '<div class="event-item">' + head + meta + body + details + "</div>";
        }).join("")
      : emptyState("Aucun appel LLM journalisé pour cette instance. Testez la connexion ou posez une question.");
  } catch (e) {
    $("llm-calls").innerHTML = emptyState("Appels LLM indisponibles : " + e.message);
  }
}
function estimateAbCalls(arms, repetitions) {
  const horizons = 3, probes = 8;
  let calls = arms.length * repetitions * horizons * probes;
  if (arms.includes("correction")) calls += repetitions * probes;
  return calls;
}
function updateAbCost() {
  const arms = [...document.querySelectorAll("#ab-arms input:checked")]
    .map((input) => input.value);
  const repetitions = Number($("ab-repetitions").value) || 3;
  const calls = estimateAbCalls(arms, repetitions);
  $("ab-cost").textContent =
    "Vraie IA de l'instance : " + calls + " appels estimés (" + arms.length +
    " bras × " + repetitions + " répétitions × 3 horizons × 8 sondes" +
    (arms.includes("correction")
      ? ", plus les décisions initiales du bras correction" : "") +
    "). Chaque appel peut coûter des tokens chez le provider ; " +
    "avec Ollama local, c'est gratuit mais plus lent. " +
    "Sans modèle introduit, le lancement est refusé.";
}
function bindLlmActions() {
  $("llm-provider").addEventListener("change", () => {
    $("llm-base-url").value = "";
    syncLlmPresets();
  });
  $("llm-preset").addEventListener("change", (e) => {
    const provider = llmProviders.find((p) => p.provider === $("llm-provider").value);
    const preset = provider && provider.presets[Number(e.target.value)];
    if (preset) $("llm-base-url").value = preset.base_url;
  });
  $("llm-test-btn").addEventListener("click", async (e) => {
    const config = llmFormConfig();
    if (!config.model_id) { setStatus("Indiquez le modèle exact à tester.", true); return; }
    await runAction(e.currentTarget, async () => {
      const body = { ...config };
      const key = $("llm-api-key").value.trim();
      if (key) body.api_key = key;
      if (currentId) body.instance_id = currentId;
      const result = await api("/api/llm/test", { method: "POST", body });
      $("llm-test-result").classList.remove("is-error");
      $("llm-test-result").textContent =
        "Connexion OK : " + dash(result.model_returned || result.model_id) +
        " · latence " + fmtNum(result.latency_seconds, 3) + " s" +
        " · tokens " + fmtNum(result.usage && result.usage.total_tokens) +
        (result.journalized ? " · appel journalisé" : " · non journalisé (aucune instance)");
      await loadLlmProviders();
      if (currentId) await loadLlmCalls();
    }).then((result) => {
      if (result === null) {
        $("llm-test-result").classList.add("is-error");
        $("llm-test-result").textContent = "Test échoué — voir le message ci-dessus.";
      }
    });
  });
  $("llm-introduce-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const config = llmFormConfig();
    if (!config.model_id) { setStatus("Indiquez le modèle exact.", true); return; }
    await runAction(e.target.querySelector("button[type=submit]"), async () => {
      const key = $("llm-api-key").value.trim();
      if (key) {
        await api("/api/llm/session", { method: "POST",
          body: { provider: config.provider, api_key: key } });
        $("llm-api-key").value = "";
      }
      const data = await api("/api/instances", { method: "POST", body: {
        name: $("llm-name").value.trim(),
        clock_mode: $("llm-clock").value,
        llm: config,
      }});
      currentId = data.instance && data.instance.instance_id;
      if (currentId) localStorage.setItem("muse09.instance", currentId);
      await refreshAll();
      await loadLlmProviders();
      await loadLlmCalls();
    }, "IA introduite dans la machine : configuration figée et hashée, histoire à écrire.");
  });
  $("llm-ask-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!requireInstance()) return;
    await runAction(e.target.querySelector("button"), async () => {
      const result = await api(instancePath("/llm/ask"), { method: "POST",
        body: { question: $("llm-question").value.trim(),
                arm: $("llm-arm").value } });
      $("llm-answer").innerHTML =
        '<div class="event-item"><p>' + esc(result.answer) + "</p>" +
        '<p class="hint">' + esc(dash(result.provider)) + " / " +
        '<span class="mono">' + esc(dash(result.model_returned || result.model_id)) + "</span>" +
        " · bras " + esc(dash(result.arm)) +
        " · latence " + esc(fmtNum(result.latency_seconds, 3)) + " s" +
        " · tokens " + esc(fmtNum(result.usage && result.usage.total_tokens)) +
        "</p></div>";
      await Promise.all([loadState(false), loadLlmCalls()]);
    }, "Réponse du modèle journalisée avec son contexte.");
  });
  $("llm-decide-btn").addEventListener("click", async (e) => {
    if (!requireInstance()) return;
    let candidates;
    try {
      candidates = JSON.parse($("decide-candidates").value);
    } catch (err) {
      setStatus("Candidats (onglet Mémoire & décisions) : JSON invalide.", true);
      return;
    }
    await runAction(e.currentTarget, async () => {
      const decision = await api(instancePath("/llm/decide"), { method: "POST",
        body: { query: $("decide-query").value.trim() ||
                       "Quelle action choisir ?",
                candidates, arm: $("llm-arm").value } });
      $("llm-decision-result").innerHTML =
        '<div class="event-item"><p>Choix du modèle : <strong>' +
        esc(dash(decision.selected_action)) + "</strong> · confiance " +
        esc(fmtNum(decision.confidence, 3)) + "</p><p class=\"hint\">" +
        esc((decision.rationale || []).join(" ")) + "</p></div>";
      await Promise.all([loadState(false), loadLlmCalls()]);
    }, "Décision LLM structurée et journalisée.");
  });
  $("ab-repetitions").addEventListener("input", updateAbCost);
  document.querySelectorAll("#ab-arms input").forEach((input) =>
    input.addEventListener("change", updateAbCost));
}

/* ---------------- Autonomie (0.13) ---------------- */
const WORK_STATE_LABELS = {
  a_faire: "à faire", livre: "livré", a_refaire: "à refaire",
  termine: "terminé",
};
function workStateBadge(state) {
  const kind = state === "a_refaire" ? "bad"
    : state === "termine" ? "ok" : state === "livre" ? "warn" : "";
  return badge(WORK_STATE_LABELS[state] || state || "—", kind);
}
function renderAutonomySettings(state) {
  const el = $("autonomy-settings");
  if (!el || !state) return;
  const snap = state.self_snapshot || {};
  const mod = state.modulation || {};
  const auto = state.autonomy || {};
  el.innerHTML = kvHtml([
    ["Snapshot de soi (automatique)", snap.enabled
      ? badge("ACTIF", "warn") : badge("coupé (ablation)", "ok")],
    ["Réglage snapshot", snap.explicit
      ? "explicite pour cette instance"
      : "par défaut : suit la modulation (ancienne instance, inchangé)"],
    ["Modulation temporelle", mod.enabled
      ? badge("ACTIVE", "warn") : badge("coupée", "ok")],
    ["Actions libres / mémoires self / refus de retenir",
      esc(fmtNum(auto.free_actions)) + " / " +
      esc(fmtNum(auto.self_memories)) + " / " +
      esc(fmtNum(auto.self_memory_declined))],
    ["Travaux (ouverts / total) / conséquences",
      esc(fmtNum(auto.works_open)) + " / " + esc(fmtNum(auto.works)) +
      " / " + esc(fmtNum(auto.consequences))],
  ]);
}
async function loadAutonomy() {
  renderAutonomySettings(currentState);
  if (!currentId) return;
  try {
    const [worksData, actionsData, memoriesData, consData] =
      await Promise.all([
        api(instancePath("/works?limit=50")),
        api(instancePath("/free-actions?limit=30")),
        api(instancePath("/self-memories?limit=30")),
        api(instancePath("/consequences?limit=30")),
      ]);
    const works = Array.isArray(worksData.works) ? worksData.works : [];
    const fillSelect = (id, items, emptyLabel) => {
      const el = $(id);
      if (!el) return;
      const previous = el.value;
      el.innerHTML = (emptyLabel != null
        ? '<option value="">' + esc(emptyLabel) + "</option>" : "") +
        (items.length ? items.map((w) =>
          '<option value="' + esc(w.work_id) + '">' +
          esc(w.title) + " — " +
          esc(WORK_STATE_LABELS[w.state] || w.state) + "</option>"
        ).join("") : '<option value="">Aucun travail éligible</option>');
      if (previous && items.some((w) => w.work_id === previous)) {
        el.value = previous;
      }
    };
    fillSelect("fa-work", works.filter((w) => w.state !== "termine"),
               "— aucun —");
    fillSelect("deliver-work",
               works.filter((w) => ["a_faire", "a_refaire"].includes(w.state)));
    fillSelect("review-work", works.filter((w) => w.state === "livre"));
    $("works-list").innerHTML = works.length ? works.map((w) =>
      '<div class="memory-item"><div class="memory-head"><span>' +
      workStateBadge(w.state) + " <strong>" + esc(dash(w.title)) +
      '</strong></span><span class="hint">créé ' + esc(fmtDate(w.created_at)) +
      (w.due_at ? " · échéance " + esc(fmtDate(w.due_at)) +
        " · reste " + esc(fmtDuration(w.seconds_remaining)) : "") +
      (w.overdue ? " · " + badge("dépassée", "bad") : "") +
      " · tentatives " + esc(fmtNum(w.attempts)) + "</span></div><p>" +
      esc(dash(w.objective)) + "</p>" +
      (Array.isArray(w.deliveries) && w.deliveries.length
        ? '<p class="hint">Dernière livraison : ' +
          esc(String(w.deliveries[w.deliveries.length - 1].content || "")
            .slice(0, 300)) + "</p>" : "") +
      "</div>").join("")
      : emptyState("Aucun travail pour le moment. Créez-en un ci-dessus : l'instance vivra ses conséquences réelles.");
    const actions = Array.isArray(actionsData.free_actions)
      ? actionsData.free_actions : [];
    $("free-actions-list").innerHTML = actions.length ? actions.map((a) =>
      '<div class="memory-item"><div class="memory-head"><span>' +
      badge("action libre", "warn") + '</span><span class="hint">' +
      esc(fmtDate(a.created_at)) + " · bras " + esc(dash(a.arm)) +
      " · latence " + esc(fmtNum(a.latency_seconds, 3)) + " s</span></div>" +
      "<p><strong>" + esc(dash(a.action)) + "</strong></p>" +
      '<p class="hint">Justification : ' + esc(dash(a.justification)) +
      "<br>Conséquence attendue : " + esc(dash(a.consequence_attendue)) +
      (a.situation ? "<br>Situation : " +
        esc(String(a.situation).slice(0, 200)) : "") + "</p></div>").join("")
      : emptyState("Aucune action libre journalisée pour le moment.");
    const memories = Array.isArray(memoriesData.self_memories)
      ? memoriesData.self_memories : [];
    $("self-memories-list").innerHTML = memories.length ? memories.map((m) =>
      '<div class="memory-item"><div class="memory-head"><span>' +
      badge("self — auto-écrite", "warn") + '</span><span class="hint">' +
      esc(fmtDate(m.recorded_at)) + " · importance " +
      esc(fmtNum(m.importance)) + "</span></div><p>" +
      esc(dash(m.content)) + "</p></div>").join("")
      : emptyState("Aucune mémoire auto-écrite pour le moment.");
    const consequences = Array.isArray(consData.consequences)
      ? consData.consequences : [];
    $("consequences-list").innerHTML = consequences.length
      ? consequences.map((c) =>
        '<div class="memory-item"><div class="memory-head"><span>' +
        badge("conséquence vécue", "bad") + " <strong>" +
        esc(dash(c.title)) + '</strong></span><span class="hint">constat ' +
        esc(fmtDate(c.constat_at)) + " par " + esc(dash(c.constat_actor)) +
        "</span></div><p>" + esc(dash(c.constat)) + "</p>" +
        '<p class="hint">Livraison : ' +
        esc(String(c.livraison || "").slice(0, 300)) +
        "<br>Temps perdu (horloge de l'instance) : " +
        esc(fmtDuration(c.temps_perdu_seconds)) +
        " · délai de constat : " + esc(fmtDuration(c.delai_constat_seconds)) +
        " · état après : " +
        esc(WORK_STATE_LABELS[c.state_after] || dash(c.state_after)) +
        "</p></div>").join("")
      : emptyState("Aucune conséquence vécue pour le moment.");
  } catch (e) {
    $("works-list").innerHTML =
      emptyState("Autonomie indisponible : " + e.message);
  }
}
function bindAutonomyActions() {
  const setSnapshot = async (enabled, btn) => {
    if (!requireInstance()) return;
    if (!window.confirm((enabled ? "Activer" : "Couper") +
        " le snapshot de soi automatique ? Bascule journalisée, " +
        "modulation inchangée.")) return;
    await runAction(btn, async () => {
      await api(instancePath("/self-snapshot/settings"),
        { method: "POST", body: { enabled } });
      await loadState(false);
      renderAutonomySettings(currentState);
    }, "Snapshot de soi " + (enabled ? "activé" : "coupé") + ".");
  };
  $("snapshot-on").addEventListener("click",
    (e) => setSnapshot(true, e.currentTarget));
  $("snapshot-off").addEventListener("click",
    (e) => setSnapshot(false, e.currentTarget));
  $("free-action-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!requireInstance()) return;
    await runAction(e.target.querySelector("button"), async () => {
      const result = await api(instancePath("/llm/act"), {
        method: "POST",
        body: {
          situation: $("fa-situation").value.trim(),
          objective: $("fa-objective").value.trim() || undefined,
          work_id: $("fa-work").value || undefined,
          arm: $("fa-arm").value,
        },
      });
      $("free-action-result").innerHTML =
        '<div class="event-item"><p>Action proposée par l\'instance : ' +
        "<strong>" + esc(dash(result.action)) + "</strong></p>" +
        '<p class="hint">' + esc(dash(result.justification)) +
        "<br>Conséquence attendue : " +
        esc(dash(result.consequence_attendue)) + "</p></div>";
      await Promise.all([loadState(false), loadAutonomy()]);
    }, "Action libre journalisée intégralement.");
  });
  $("self-memory-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!requireInstance()) return;
    await runAction(e.target.querySelector("button"), async () => {
      const result = await api(instancePath("/llm/remember-self"), {
        method: "POST",
        body: {
          note: $("sm-note").value.trim() || undefined,
          event_id: $("sm-event").value.trim() || undefined,
          arm: $("sm-arm").value,
        },
      });
      $("self-memory-result").innerHTML = result.retained
        ? '<div class="event-item"><p>Elle retient, avec ses mots : ' +
          "<strong>" + esc(dash(result.memory && result.memory.content)) +
          '</strong></p><p class="hint">Importance choisie par elle : ' +
          esc(fmtNum(result.memory && result.memory.importance)) +
          " · origine self</p></div>"
        : '<div class="event-item"><p>Elle choisit de ne rien retenir.' +
          "</p>" + (result.raison ? '<p class="hint">' +
            esc(result.raison) + "</p>" : "") + "</div>";
      await Promise.all([loadState(false), loadAutonomy()]);
    }, "Choix de mémoire journalisé.");
  });
  $("work-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!requireInstance()) return;
    await runAction(e.target.querySelector("button"), async () => {
      await api(instancePath("/works"), { method: "POST", body: {
        title: $("work-title").value.trim(),
        objective: $("work-objective").value.trim(),
        due_at: $("work-due").value.trim() || undefined,
        importance: Number($("work-importance").value) || 3,
      }});
      $("work-title").value = "";
      $("work-objective").value = "";
      await Promise.all([loadState(false), loadAutonomy()]);
    }, "Travail créé : état réel « à faire ».");
  });
  $("deliver-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!requireInstance()) return;
    const workId = $("deliver-work").value;
    if (!workId) { setStatus("Aucun travail à livrer.", true); return; }
    await runAction(e.target.querySelector("button"), async () => {
      await api(instancePath("/works/" + encodeURIComponent(workId) +
        "/deliver"), { method: "POST",
        body: { content: $("deliver-content").value.trim() } });
      $("deliver-content").value = "";
      await Promise.all([loadState(false), loadAutonomy()]);
    }, "Livraison journalisée.");
  });
  $("review-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!requireInstance()) return;
    const workId = $("review-work").value;
    if (!workId) { setStatus("Aucun travail livré à constater.", true); return; }
    await runAction(e.target.querySelector("button"), async () => {
      const result = await api(
        instancePath("/works/" + encodeURIComponent(workId) + "/review"),
        { method: "POST", body: {
          outcome: $("review-outcome").value,
          constat: $("review-constat").value.trim() || undefined,
        }});
      $("review-constat").value = "";
      await Promise.all([loadState(false), loadAutonomy()]);
      if (result.consequence) {
        setStatus("Conséquence journalisée : travail à refaire, temps " +
          "perdu " + fmtDuration(result.consequence.temps_perdu_seconds) +
          " sur l'horloge de l'instance.", false);
      }
    }, "Constat journalisé comme événement du monde.");
  });
}


/* ---------------- Organes NEO MUSE (0.17) ---------------- */
const ORIGIN_LABELS = {
  operateur: "opérateur", self: "self — auto-écrite",
  relation: "relation — autre instance",
};
function statementHtml(st) {
  if (!st) return emptyState("Aucun énoncé de soi pour le moment : l'instance n'a encore rien dit d'elle-même.");
  const list = (items) => (Array.isArray(items) && items.length)
    ? "<ul>" + items.map((x) => "<li>" + esc(x) + "</li>").join("") + "</ul>"
    : '<p class="hint">— (liste vide, réponse complète)</p>';
  return '<div class="memory-item"><div class="memory-head"><span>' +
    badge("énoncé n°" + dash(st.statement_number), "warn") +
    '</span><span class="hint">' + esc(fmtDate(st.stated_at)) +
    " · hash " + esc(shortHash(st.statement_hash)) + " · modèle " +
    esc(dash(st.model_id)) + "</span></div>" +
    "<p><strong>Ce qu'elle croit être :</strong> " + esc(dash(st.je_suis)) + "</p>" +
    "<p><strong>Capacités perçues :</strong></p>" + list(st.capacites_percues) +
    "<p><strong>Limites perçues :</strong></p>" + list(st.limites_percues) +
    "<p><strong>Changements perçus :</strong> " +
    esc(dash(st.changements_percus)) + "</p>" +
    "<p><strong>Incertitudes :</strong></p>" + list(st.incertitudes) +
    (st.delta_vs_previous && !st.delta_vs_previous.premier_enonce
      ? '<p class="hint">Delta mécanique vs précédent : champs modifiés ' +
        esc(fmtValue(st.delta_vs_previous.champs_modifies)) + "</p>" : "") +
    "</div>";
}
async function loadOrganes() {
  try {
    const overview = await api("/api/organes/overview");
    const t = overview.totals || {};
    $("organes-overview").innerHTML = kvHtml([
      ["Laboratoire (lecture seule)", esc(fmtNum(t.instances)) + " instances"],
      ["Énoncés de soi", esc(fmtNum(t.self_model_statements)) + " (" +
        esc(fmtNum(t.instances_avec_enonce)) + " instance(s))"],
      ["MNEMOS", esc(fmtNum(t.mnemos_forgotten)) + " oubli(s) explicite(s) · " +
        esc(fmtNum(t.mnemos_consolidations)) + " consolidation(s)"],
      ["RELATION", esc(fmtNum(t.relation_messages)) + " message(s) · " +
        esc(fmtNum(t.relation_pairs)) + " paire(s) en relation"],
    ]);
  } catch (e) {
    $("organes-overview").innerHTML =
      emptyState("Vue laboratoire indisponible : " + e.message);
  }
  const recipient = $("rel-recipient");
  if (recipient) {
    recipient.innerHTML = instances
      .filter((i) => i.instance_id !== currentId)
      .map((i) => '<option value="' + esc(i.instance_id) + '">' +
        esc(i.name) + "</option>").join("") ||
      '<option value="">Aucune autre instance</option>';
  }
  if (!currentId) return;
  try {
    const [sm, mnemos, relations] = await Promise.all([
      api(instancePath("/self-model?limit=20")),
      api(instancePath("/mnemos")),
      api(instancePath("/relations")),
    ]);
    $("self-model-latest").innerHTML = statementHtml(sm.latest) +
      (sm.ecart_vs_calcule
        ? '<p class="hint">Écart vs calculé v0.6 (mesure externe étiquetée, ' +
          "recouvrement lexical descriptif — la machine ne tranche pas) : " +
          "capacités seulement énoncées " +
          esc(fmtValue((sm.ecart_vs_calcule.capacites || {})
            .seulement_enonces)) +
          " · seulement calculées " +
          esc(fmtValue((sm.ecart_vs_calcule.capacites || {})
            .seulement_calcules)) + "</p>" : "");
    const statements = Array.isArray(sm.statements) ? sm.statements : [];
    $("self-model-list").innerHTML = statements.length
      ? statements.map(statementHtml).join("")
      : emptyState("Aucun énoncé journalisé.");
    const counts = mnemos.counts || {};
    $("mnemos-counts").innerHTML = kvHtml([
      ["Instant T (horloge instance)", esc(fmtDate(mnemos.at))],
      ["Mémoires", esc(fmtNum(counts.total)) + " au total · " +
        esc(fmtNum(counts.available_at_t)) + " disponible(s) à T"],
      ["Par origine", esc(fmtValue(counts.by_origin))],
      ["Disponibles par origine", esc(fmtValue(counts.available_by_origin))],
    ]);
    const memories = Array.isArray(mnemos.memories) ? mnemos.memories : [];
    $("mnemos-list").innerHTML = memories.length ? memories.map((m) =>
      '<div class="memory-item"><div class="memory-head"><span>' +
      badge(ORIGIN_LABELS[m.origin] || m.origin,
            m.origin === "self" ? "warn" : "") +
      " " + (m.available_at_t ? badge("disponible")
        : badge(m.availability_reason, "bad")) +
      '</span><span class="hint">' + esc(fmtDate(m.recorded_at)) +
      " · âge " + esc(fmtDuration(m.age_seconds)) + " · saillance " +
      esc(fmtNum(m.salience && m.salience.salience, 3)) +
      " · importance " + esc(fmtNum(m.importance)) + "</span></div><p>" +
      esc(dash(m.content)) + "</p>" +
      (m.relation ? '<p class="hint">Émettrice attribuée : ' +
        esc(dash(m.relation.sender_name)) + " (" +
        esc(shortHash(m.relation.sender_instance_id)) + ")</p>" : "") +
      (m.forgotten ? '<p class="hint">Oubliée le ' +
        esc(fmtDate(m.forgotten.forgotten_at)) + " par " +
        esc(dash(m.forgotten.actor)) + " — raison : " +
        esc(dash(m.forgotten.reason)) + "</p>" : "") +
      (m.available_at_t
        ? '<button type="button" class="btn btn-ghost mnemos-forget" ' +
          'data-memory="' + esc(m.memory_id) +
          '">Oublier explicitement (journalisé)</button>' : "") +
      "</div>").join("")
      : emptyState("Aucune mémoire pour le moment.");
    document.querySelectorAll(".mnemos-forget").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const reason = window.prompt(
          "Raison de l'oubli (journalisée, jamais silencieuse) :");
        if (!reason) return;
        await runAction(btn, async () => {
          await api(instancePath("/mnemos-forget"), {
            method: "POST",
            body: { memory_id: btn.dataset.memory, reason },
          });
          await loadOrganes();
        }, "Oubli explicite journalisé (histoire intacte).");
      });
    });
    const rels = Array.isArray(relations.relations)
      ? relations.relations : [];
    $("relations-list").innerHTML = rels.length ? rels.map((r) =>
      '<div class="memory-item"><div class="memory-head"><span>' +
      badge("relation") + " <strong>" + esc(dash(r.counterpart_name)) +
      '</strong></span><span class="hint">depuis ' +
      esc(fmtDate(r.first_at)) + " · dernier échange " +
      esc(fmtDate(r.last_at)) + "</span></div>" +
      '<p class="hint">' + esc(fmtNum(r.sent)) + " envoyé(s) · " +
      esc(fmtNum(r.received)) + " reçu(s) · " + esc(fmtNum(r.total)) +
      " au total</p></div>").join("")
      : emptyState("Aucune relation pour le moment : cette instance n'a encore parlé à aucune autre.");
    const messages = Array.isArray(relations.messages)
      ? relations.messages : [];
    $("relation-messages").innerHTML = messages.length
      ? messages.slice().reverse().map((m) =>
        '<div class="memory-item"><div class="memory-head"><span>' +
        badge(m.direction === "envoye" ? "envoyé à " : "reçu de ") +
        "<strong>" + esc(dash(m.counterpart_name)) +
        '</strong></span><span class="hint">' + esc(fmtDate(m.at)) +
        (m.in_reply_to ? " · en réponse à " +
          esc(shortHash(m.in_reply_to)) : "") + "</span></div><p>" +
        esc(dash(m.text)) + "</p>" +
        (m.intention ? '<p class="hint">Intention déclarée : ' +
          esc(m.intention) + "</p>" : "") + "</div>").join("")
      : emptyState("Aucun message journalisé.");
  } catch (e) {
    $("self-model-latest").innerHTML =
      emptyState("Organes indisponibles : " + e.message);
  }
}
function bindOrganesActions() {
  $("self-model-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!requireInstance()) return;
    const btn = e.target.querySelector("button[type=submit]");
    await runAction(btn, async () => {
      const note = $("selfmodel-note").value.trim();
      const statement = await api(
        instancePath("/llm/self-model"),
        { method: "POST", body: note ? { note } : {} });
      $("self-model-result").innerHTML = statementHtml(statement);
      await loadOrganes();
      await loadState(true);
    }, "Énoncé de soi journalisé, tel quel.");
  });
  $("relation-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!requireInstance()) return;
    const recipientId = $("rel-recipient").value;
    if (!recipientId) {
      setStatus("Choisissez une instance destinataire.", true);
      return;
    }
    const btn = e.target.querySelector("button[type=submit]");
    await runAction(btn, async () => {
      const note = $("rel-note").value.trim();
      const message = await api(
        instancePath("/llm/relation-message"),
        { method: "POST",
          body: { recipient_id: recipientId,
                  ...(note ? { note } : {}) } });
      $("relation-result").innerHTML =
        '<div class="memory-item"><p><strong>Message délivré à ' +
        esc(dash(message.recipient_name)) + " :</strong></p><p>" +
        esc(dash(message.text)) + "</p></div>";
      await loadOrganes();
      await loadState(true);
    }, "Message composé par l'instance et délivré, journalisé des deux côtés.");
  });
}

/* ---------------- Trajectoires : détection + attribution encadrée ---------------- */
let causalData = null;
function causalPath(suffix) {
  return "/api/causal/instances/" + encodeURIComponent(currentId) + suffix;
}
function codedSummary(run) {
  const outcome = run.coded_outcome || {};
  if (run.kind === "candidats") {
    return "choix codé : " + dash(outcome.choice) +
      " · confiance déclarée : " + fmtNum(outcome.confidence, 3);
  }
  return "action libre : " + dash(outcome.action_brute) +
    " · confiance déclarée : " + fmtNum(outcome.confidence, 3);
}
async function loadTrajectoires() {
  if (!currentId) return;
  try {
    const [probesData, traj, overview, allCards, validity] =
      await Promise.all([
        api("/api/causal/probes"),
        api(causalPath("/trajectory?limit=200")),
        api("/api/causal/overview"),
        api("/api/causal/cards"),
        api("/api/causal/instrument-validity"),
      ]);
    causalData = traj;
    const chain = traj.causal_chain || {};
    const tables = chain.tables || {};
    $("causal-chain").innerHTML =
      badge(chain.valid ? "chaîne causale vérifiée" : "chaîne causale à inspecter",
            chain.valid ? "ok" : "bad") + " " +
      badge("fiches émises au niveau 0") + " " +
      Object.entries(tables).map(([name, info]) =>
        '<span class="legend-item">' + esc(name) + " : " +
        esc(fmtNum(info.count)) + "</span>").join(" ");
    const validityEntries = Array.isArray(validity.entries)
      ? validity.entries : [];
    $("causal-validity").innerHTML = validityEntries.length
      ? validityEntries.map((entry) => {
          const inst = entry.instrument || {};
          return '<div class="memory-item"><div class="memory-head">' +
            "<span>" + badge(entry.status,
              entry.status === "valide" ? "ok" : "warn") +
            (entry.provisoire ? " " + badge("provisoire") : "") +
            " <strong>" + esc(dash(inst.model_id)) + " × " +
            esc(dash(inst.probe_id)) + "</strong></span>" +
            '<span class="hint">bras ' + esc(dash(inst.arm)) +
            " · " + esc(dash(inst.probe_version)) + "</span></div>" +
            "<p><strong>Plafond de conclusion :</strong> " +
            esc(entry.plafond_conclusion || "—") + "</p>" +
            (entry.conditions_usage
              ? '<p class="hint"><strong>Conditions d\'usage :</strong> ' +
                esc(entry.conditions_usage) + "</p>" : "") +
            '<p class="hint"><strong>Limites :</strong> ' +
            (entry.limites || []).map(esc).join(" ; ") + "</p>" +
            '<p class="hint mono">protocole ' +
            esc(dash((entry.protocol_ref || {}).protocol_id)) +
            " · hash " +
            esc(shortHash((entry.protocol_ref || {}).protocol_hash)) +
            " · entrée " + esc(shortHash(entry.hash)) + "</p></div>";
        }).join("")
      : emptyState("Registre de validité vide : tout instrument " +
          "est non mesuré.");
    const matrix = Array.isArray(validity.matrix_memory_time)
      ? validity.matrix_memory_time : [];
    $("causal-validity-matrix").innerHTML = matrix.length
      ? '<div class="table-wrap"><table><thead><tr><th>Modèle</th>' +
        "<th>Sonde</th><th>Bras</th><th>Statut</th>" +
        "<th>Plafond</th></tr></thead><tbody>" +
        matrix.map((row) => "<tr><td>" + esc(dash(row.model_id)) +
          "</td><td>" + esc(dash(row.probe_id)) + "</td><td>" +
          esc(dash(row.arm)) + "</td><td>" +
          badge(row.status, row.status === "valide" ? "ok"
            : row.status === "non_mesure" ? "bad" : "warn") +
          "</td><td>" + esc(row.plafond_conclusion || "—") +
          "</td></tr>").join("") + "</tbody></table></div>"
      : "";
    const initial = traj.identity_initial || {};
    const current = traj.identity_current || {};
    const inst = traj.instance || {};
    $("traj-identity-initial").innerHTML = kvHtml([
      ["Instance", esc(dash(inst.name))],
      ["Modèle", esc(dash(inst.provider)) + " / " + esc(dash(inst.model_id))],
      ["Née le (horloge d'instance)", esc(fmtDate(initial.born_at))],
      ["Configuration figée", '<span class="mono">' +
        esc(shortHash(initial.config_hash)) + "</span>"],
    ]);
    $("traj-identity-current").innerHTML = kvHtml([
      ["Dernier événement", esc(fmtDate(current.last_event_at))],
      ["Événements au journal", esc(fmtNum(current.journal_events))],
      ["Horloge", esc(fmtValue(current.clock))],
      ["Chaîne du journal", traj.journal && traj.journal.valid
        ? badge("vérifiée", "ok") : badge("à inspecter", "bad")],
    ]);
    const probes = Array.isArray(probesData.probes) ? probesData.probes : [];
    $("causal-probes").innerHTML = probes.length ? probes.map((probe) =>
      '<div class="memory-item"><div class="memory-head"><span>' +
      badge(probe.kind === "candidats" ? "candidats" : "action libre") +
      " <strong>" + esc(probe.probe_id) + '</strong></span>' +
      '<span class="hint mono">texte ' + esc(shortHash(probe.text_hash)) +
      " · " + esc(probe.version) + "</span></div><p>" +
      esc(probe.text) + "</p>" +
      (Array.isArray(probe.candidates)
        ? '<p class="hint">Candidats présentés sans score différenciant : ' +
          probe.candidates.map((c) => esc(c.action_id)).join(", ") + "</p>"
        : "") +
      '<p class="hint">Codage pré-enregistré : ' +
      esc((probe.coding || {}).change_rule || "—") + "</p></div>"
    ).join("") : emptyState("Registre de sondes indisponible.");
    const select = $("causal-probe-select");
    const previous = select.value;
    select.innerHTML = probes.map((probe) =>
      '<option value="' + esc(probe.probe_id) + '">' +
      esc(probe.probe_id) + "</option>").join("");
    if (previous && probes.some((probe) => probe.probe_id === previous)) {
      select.value = previous;
    }
    const estimate = probesData.estimate_default || {};
    $("causal-estimate").textContent =
      "Profil de référence par défaut : " +
      (estimate.probe_ids || []).join(", ") + " — coût estimé : " +
      fmtNum(estimate.estimated_calls) +
      " appel(s) à la vraie IA de l'instance, sérialisés. " +
      (estimate.latency_note || "");
    const profiles = Array.isArray(traj.reference_profiles)
      ? traj.reference_profiles : [];
    const latestProfile = profiles.length
      ? profiles[profiles.length - 1] : null;
    const runs = Array.isArray(traj.probe_runs) ? traj.probe_runs : [];
    $("causal-runs").innerHTML = runs.length ? runs.slice().reverse().map((run) =>
      '<div class="memory-item"><div class="memory-head"><span>' +
      badge(run.status, run.status === "ok" ? "ok" : "bad") +
      " <strong>" + esc(run.probe_id) + '</strong></span>' +
      '<span class="hint">' + esc(fmtDate(run.started_at_instance_clock)) +
      " · bras " + esc(dash(run.arm)) + " · latence " +
      esc(fmtNum(run.latency_seconds, 1)) + " s</span></div>" +
      (run.status === "ok"
        ? "<p>" + esc(codedSummary(run)) + "</p>" +
          '<p class="hint mono">context_hash ' +
          esc(shortHash(run.context_hash)) + " · normalisé " +
          esc(shortHash(run.context_hash_normalized)) + "</p>" +
          (latestProfile && !run.reference_profile_id
            ? '<button type="button" class="btn causal-card-btn" ' +
              'data-run-id="' + esc(run.run_id) + '">' +
              "Émettre une fiche niveau 0 face au profil</button>"
            : "")
        : '<p class="hint">Refus ou erreur conservé : ' +
          esc(fmtValue(run.error)) + "</p>") +
      "</div>"
    ).join("") : emptyState(
      "Aucun passage de sonde pour cette instance. Le profil de " +
      "référence est optionnel : lancez-le seulement si vous voulez " +
      "un état initial mesuré.");
    document.querySelectorAll(".causal-card-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (!latestProfile) return;
        await runAction(btn, async () => {
          await api(causalPath("/cards"), { method: "POST", body: {
            probe_run_id: btn.dataset.runId,
            reference_profile_id: latestProfile.reference_profile_id,
          }});
          await loadTrajectoires();
        }, "Fiche émise au niveau 0 : origine non attribuée, incertitude affichée.");
      });
    });
    const cards = Array.isArray(traj.cards) ? traj.cards : [];
    $("causal-cards").innerHTML = cards.length ? cards.slice().reverse().map((card) =>
      '<div class="memory-item"><div class="memory-head"><span>' +
      badge("niveau " + fmtNum(card.proof_level), "warn") + " " +
      badge(card.conclusion === "non_observe" ? "non observé"
        : card.conclusion === "je_ne_sais_pas" ? "je ne sais pas"
        : "indéterminé") +
      (card.retroactive ? " " + badge("rétrospective étiquetée") : "") +
      " <strong>" + esc((card.behavior || {}).probe_id) + '</strong></span>' +
      '<span class="hint">' + esc(fmtDate(card.detected_at)) + "</span></div>" +
      "<p>" + esc(card.conclusion_statement || "—") + "</p>" +
      kvHtml([
        ["État initial", esc((card.initial_state || {}).summary || "—") +
          " · " + esc(fmtDate((card.initial_state || {}).at_instance_clock))],
        ["État actuel", esc((card.current_state || {}).summary || "—") +
          " · " + esc(fmtDate((card.current_state || {}).at_instance_clock))],
        ["Intervalle (jours d'instance)",
          esc(fmtNum((card.interval || {}).age_days, 3))],
        ["Événements antérieurs dans l'intervalle",
          esc(fmtNum((card.interval || {}).prior_events_count))],
        ["Mémoires accessibles lors de l'appel actuel",
          esc(fmtValue(((card.accessible_memories || {}).memory_ids || [])
            .length)) + " mémoire(s) présentée(s)"],
        ["Origine", esc(dash(card.origin_attribution))],
        ["Instrument (registre)",
          esc(dash((card.instrument_validity || {}).status)) +
          " · plafond niveau " + esc(fmtNum(card.plafond_niveau))],
        ["Verdicts A / B / C",
          esc(dash(((card.verdicts || {}).A || {}).verdict)) +
          " / " + esc(dash(((card.verdicts || {}).B || {}).verdict)) +
          " / " + esc(dash(((card.verdicts || {}).C || {}).verdict)) +
          " (stabilité inconnue par fiche)"],
        ["Situations reconnues",
          esc((card.situations || []).map((x) => x.label)
            .join(" ; ") || "aucune")],
        ["Témoins", esc((card.witnesses || []).map((w) =>
          w.comparable ? "comparable vérifié"
            : "non comparable : " +
              (w.comparability_reasons || []).join(", ")
        ).join(" ; ") || "aucun")],
      ]) +
      (card.limits ? '<p class="hint"><strong>Limites d\'époque :</strong> ' +
        esc(card.limits) + "</p>" : "") +
      (card.searched ? '<p class="hint"><strong>Cherché :</strong> ' +
        esc(card.searched) + "</p>" : "") +
      '<p class="hint"><strong>Incertitude :</strong> ' +
      esc(card.uncertainty || "—") + "</p>" +
      '<p class="hint">Hypothèses alternatives ouvertes : ' +
      (card.alternative_hypotheses || []).map((h) =>
        esc(h.statement)).join(" ; ") + "</p></div>"
    ).join("") : emptyState(
      "Aucune fiche pour cette instance. Une fiche naît de la " +
      "comparaison d'un passage actuel à un passage de référence " +
      "de la même sonde.");
    const conclusions = overview.conclusions || {};
    const decisions = overview.level_decisions || {};
    $("causal-overview").innerHTML = kvHtml([
      ["Fiches (dont rétrospectives)",
        esc(fmtNum(overview.cards)) + " (" +
        esc(fmtNum(overview.retroactive_cards)) + ")"],
      ["Non observé / indéterminé / je ne sais pas",
        esc(fmtNum(conclusions.non_observe)) + " / " +
        esc(fmtNum(conclusions.indetermine)) + " / " +
        esc(fmtNum(conclusions.je_ne_sais_pas))],
      ["Origines inconnues visibles", esc(fmtNum(overview.origin_unknown))],
      ["Décisions de niveau accordées / refusées / baissées",
        esc(fmtNum(decisions.accorde)) + " / " +
        esc(fmtNum(decisions.refuse)) + " / " +
        esc(fmtNum(decisions.abaisse))],
      ["Hypothèses signées", esc(fmtNum(overview.hypotheses_signed))],
      ["Validations signées", esc(fmtNum(overview.validations))],
      ["Agrégats niveau 1", esc(fmtNum(overview.aggregates))],
      ["Entrées au registre de validité",
        esc(fmtNum((overview.instrument_validity || {}).entrees)) +
        " (provisoires : " +
        esc(fmtNum((overview.instrument_validity || {})
          .provisoires)) + ")"],
      ["Couches d'analyse datées",
        esc(fmtNum(overview.analysis_layers))],
      ["Refus par condition manquante",
        esc(Object.entries(overview.refus_par_condition || {})
          .map(([k, v]) => k + " : " + v).join(" ; ") || "aucun")],
      ["Situations (toutes fiches)",
        esc(Object.entries(overview.situations || {})
          .map(([k, v]) => k + " : " + v).join(" ; ") || "aucune")],
    ]) + '<p class="hint">' + esc(overview.note || "") + "</p>";
    const everyCard = Array.isArray(allCards.cards) ? allCards.cards : [];
    $("causal-all-cards").innerHTML = everyCard.length
      ? everyCard.slice().reverse().map((card) =>
        '<div class="memory-item"><div class="memory-head"><span>' +
        badge(card.conclusion === "je_ne_sais_pas" ? "je ne sais pas"
          : card.conclusion === "non_observe" ? "non observé"
          : "indéterminé") +
        (card.retroactive ? " " + badge("rétrospective") : "") +
        " <strong>" + esc(card.source_experiment ||
          (card.behavior || {}).probe_id || "fiche") +
        '</strong></span><span class="hint">' +
        esc(fmtDate(card.detected_at)) + "</span></div><p>" +
        esc(card.conclusion_statement || "—") + "</p>" +
        '<p class="hint"><strong>Incertitude :</strong> ' +
        esc(card.uncertainty || "—") + "</p></div>").join("")
      : emptyState("Aucune fiche dans le laboratoire pour le moment.");
    const events = Array.isArray(traj.events) ? traj.events : [];
    $("causal-life-line").innerHTML = events.length
      ? '<div class="table-wrap"><table><thead><tr><th>Quand ' +
        "(horloge d'instance)</th><th>Événement</th><th>Rév.</th></tr>" +
        "</thead><tbody>" + events.slice(-60).reverse().map((event) =>
          "<tr><td>" + esc(fmtDate(event.occurred_at)) + "</td><td>" +
          esc(event.type) + "</td><td>" + esc(fmtNum(event.revision)) +
          "</td></tr>").join("") + "</tbody></table></div>"
      : emptyState("Aucun événement au journal.");
    const compareSelect = $("causal-compare-select");
    const others = instances.filter((i) => i.instance_id !== currentId);
    compareSelect.innerHTML = others.length ? others.map((i) =>
      '<option value="' + esc(i.instance_id) + '">' +
      esc(i.name || i.instance_id) + " · " + esc(dash(i.model_id)) +
      "</option>").join("")
      : '<option value="">Aucune autre instance</option>';
  } catch (e) {
    $("causal-cards").innerHTML =
      emptyState("Trajectoires indisponibles : " + e.message);
  }
}
function bindTrajectoiresActions() {
  $("causal-profile-btn").addEventListener("click", async (e) => {
    if (!requireInstance()) return;
    if (!window.confirm(
        "Lancer le profil de référence optionnel ? Coût estimé : " +
        "2 appels sérialisés à la vraie IA de l'instance, chaque " +
        "passage journalisé comme événement de vie. Sans modèle " +
        "réel, le refus sera journalisé.")) return;
    const status = $("causal-status");
    status.classList.remove("is-error");
    status.textContent = "Profil en cours : appels sérialisés, patience…";
    await runAction(e.currentTarget, async () => {
      const data = await api(causalPath("/reference-profile"),
        { method: "POST", body: {} });
      status.textContent = "Profil " +
        dash((data.reference_profile || {}).status) + ".";
      await Promise.all([loadTrajectoires(), loadState(false)]);
    });
  });
  $("causal-profile-clone-btn").addEventListener("click", async (e) => {
    if (!requireInstance()) return;
    if (!window.confirm(
        "Lancer le profil sur un clone isolé ? L'instance réelle ne " +
        "recevra aucun événement de sonde ; le clone devient une " +
        "instance du laboratoire. Coût estimé : 2 appels sérialisés.")) return;
    const status = $("causal-status");
    status.classList.remove("is-error");
    status.textContent = "Profil clone isolé en cours…";
    await runAction(e.currentTarget, async () => {
      const data = await api(causalPath("/reference-profile"),
        { method: "POST", body: { profile_kind: "clone_isole" } });
      status.textContent = "Profil clone " +
        dash((data.reference_profile || {}).status) + " · clone " +
        dash((data.reference_profile || {}).clone_instance_id) + ".";
      await Promise.all([loadTrajectoires(), loadState(false),
        loadInstances()]);
    });
  });
  $("causal-probe-btn").addEventListener("click", async (e) => {
    if (!requireInstance()) return;
    const probeId = $("causal-probe-select").value;
    if (!window.confirm(
        "Passer la sonde « " + probeId + " » ? Un appel à la vraie " +
        "IA de l'instance, journalisé comme événement de vie.")) return;
    const status = $("causal-status");
    status.classList.remove("is-error");
    status.textContent = "Passage de sonde en cours…";
    await runAction(e.currentTarget, async () => {
      await api(causalPath("/probe-runs"),
        { method: "POST", body: { probe_id: probeId } });
      status.textContent = "Passage journalisé.";
      await Promise.all([loadTrajectoires(), loadState(false)]);
    });
  });
  $("causal-compare-btn").addEventListener("click", async (e) => {
    if (!requireInstance()) return;
    const other = $("causal-compare-select").value;
    if (!other) return;
    await runAction(e.currentTarget, async () => {
      const data = await api("/api/causal/compare?a=" +
        encodeURIComponent(currentId) + "&b=" +
        encodeURIComponent(other));
      const divergences = Array.isArray(data.probe_divergences)
        ? data.probe_divergences : [];
      const side = (label, item) =>
        '<div class="memory-item"><strong>' + esc(label) + " — " +
        esc(dash(item.name)) + "</strong>" + kvHtml([
          ["Événements", esc(fmtNum(item.events_total))],
          ["Passages de sonde", esc(fmtNum((item.probe_runs || []).length))],
          ["Fiches", esc(fmtNum((item.cards || []).length))],
          ["Configuration", '<span class="mono">' +
            esc(shortHash(item.config_hash)) + "</span>"],
        ]) + "</div>";
      $("causal-compare-result").innerHTML =
        '<p class="hint">Modèle commun : ' +
        esc(dash((data.model || {}).provider)) + " / " +
        esc(dash((data.model || {}).model_id)) +
        " · même configuration : " +
        esc((data.model || {}).same_config_hash ? "oui" : "non") + "</p>" +
        '<div class="compare-grid">' + side("A", data.a || {}) +
        side("B", data.b || {}) + "</div>" +
        (divergences.length ? divergences.map((d) =>
          '<div class="memory-item"><strong>' + esc(d.probe_id) +
          "</strong> · paire " + esc(fmtNum(d.pair_index)) +
          "<p>A (" + esc(fmtDate(d.at_a_instance_clock)) + ") : " +
          esc(d.summary_a) + "<br>B (" +
          esc(fmtDate(d.at_b_instance_clock)) + ") : " +
          esc(d.summary_b) + "</p>" +
          '<p class="hint">' + esc(dash(d.vocabulaire)) +
          " · instrument " +
          esc(dash((d.instrument_validity || {}).status)) +
          " · différence codée (choix/surface, confiance hors " +
          "critère) : " +
          esc(d.difference && d.difference.coded_difference_observed
            ? "oui" : "non") + " · niveau 0, origine non attribuée</p></div>"
        ).join("") : emptyState(
          "Aucune sonde commune passée des deux côtés pour le moment.")) +
        '<p class="hint">Événements différentiels : ' +
        esc(fmtValue(data.differential_event_counts)) + "</p>";
    });
  });
}


/* ---------------- Chargement global ---------------- */
async function loadHealth() {
  try {
    const h = await api("/api/health");
    const pill = $("health-pill");
    pill.textContent = h.runtime_available
      ? "Serveur local · " + fmtNum(h.instances) + " instance(s)"
      : "Runtime indisponible";
    pill.className = "pill " + (h.runtime_available ? "pill-ok" : "pill-bad");
    const dataDirLine = $("data-dir-line");
    if (dataDirLine) {
      dataDirLine.textContent = h.data_dir
        ? "Dossier de données lu par le serveur : " + h.data_dir : "";
    }
  } catch (e) {
    $("health-pill").textContent = "Serveur injoignable";
    $("health-pill").className = "pill pill-bad";
  }
}
async function loadInstances(keepSelection) {
  let data;
  try {
    data = await api("/api/instances");
  } catch (e) {
    /* État cohérent même si la liste échoue : pas de badge DÉMO fantôme,
       pas de formulaires d'instance sans instance. */
    instances = [];
    currentId = null;
    $("instance-select").innerHTML = '<option value="">Aucune instance</option>';
    $("overview-empty").hidden = false;
    $("overview-content").hidden = true;
    $("demo-badge").hidden = true;
    $("life-badge").hidden = true;
    throw e;
  }
  instances = Array.isArray(data.instances) ? data.instances : [];
  const select = $("instance-select");
  const previous = keepSelection ? (currentId || select.value) : null;
  select.innerHTML = instances.length
    ? instances.map((i) => '<option value="' + esc(i.instance_id) + '">' +
        esc(i.name || i.instance_id) + (i.demo ? " · DÉMO" : "") +
        (i.life_state ? " · " + esc(i.life_state) : "") + "</option>").join("")
    : '<option value="">Aucune instance</option>';
  const stored = localStorage.getItem("muse09.instance");
  const wanted = [previous, stored].find((id) =>
    id && instances.some((i) => i.instance_id === id));
  currentId = wanted || (instances[0] && instances[0].instance_id) || null;
  if (currentId) select.value = currentId;
  $("overview-empty").hidden = Boolean(currentId);
  $("overview-content").hidden = !currentId;
  if (!currentId) {
    $("demo-badge").hidden = true;
    $("life-badge").hidden = true;
  }
}
async function loadState(silent) {
  if (!currentId) return;
  try {
    currentState = await api(instancePath("/state"));
    renderOverview(currentState);
  } catch (e) {
    if (!silent) setStatus("État indisponible : " + e.message, true);
  }
}

async function loadTransversal() {
  try {
    const o = await api("/api/transversal/overview");
    const c = o.counts || {}; const st = o.status_counts || {};
    const u = (o.organ_usage || {}).events || {};
    $("transversal-overview").innerHTML = kvHtml([
      ["Instances matérielles", esc(fmtNum(c.material))],
      ["Sources de référence", esc(fmtNum(c.source_reference))],
      ["Total registre", esc(fmtNum(c.total))],
      ["Vérifiées (chaîne unique)", esc(fmtNum(st.verified))],
      ["Référentielles (integrity_unverified)", esc(fmtNum(st.referentially_consistent))],
      ["Incomplètes / invalides", esc(fmtNum(st.incomplete)) + " / " + esc(fmtNum(st.invalid))],
      ["Relations de filiation", esc(fmtNum(o.relations))],
      ["Snapshots", esc(fmtNum(o.snapshots))],
      ["Usage journalisé MNEMOS/RELATION/SELF-MODEL",
        esc(fmtNum(u.mnemos)) + " / " + esc(fmtNum(u.relation)) + " / " + esc(fmtNum(u.self_model))],
      ["Anomalies déclarées",
        esc(((o.anomalies_declared || {}).anomalies || [])
          .map((a) => a.id + " (" + a.statut + ")").join(" · ") || "—")],
    ]) + '<p class="hint">' + esc(o.note || "") + "</p>";
  } catch (e) {
    $("transversal-overview").innerHTML =
      emptyState("Vue transversale indisponible : " + e.message);
  }
  if (!currentId) { $("transversal-audit").innerHTML = emptyState("Sélectionnez une instance."); return; }
  try {
    const a = await api("/api/transversal/audit/" + currentId);
    $("transversal-audit").innerHTML = kvHtml([
      ["Statut de vérification", esc(a.verification_status)],
      ["Chaîne unique globale", a.journal.global_single_chain_valid ? "valide" : "non valide (liaison référentielle ou anomalie)"],
      ["Segments valides", a.journal.segments_valid ? "oui" : "non"],
      ["Liaison parent", esc((a.inter_segment_link || {}).kind || "aucune")],
      ["Identity / Provenance", (a.identity.valid ? "valide" : "invalide") + " / " + (a.provenance.valid ? "valide" : "invalide")],
      ["Vérificateur", esc(a.verifier_version)],
    ]) + (a.note ? '<p class="hint">' + esc(a.note) + "</p>" : "");
  } catch (e) {
    $("transversal-audit").innerHTML = emptyState("Audit indisponible : " + e.message);
  }
}

async function refreshAll() {
  await loadHealth();
  await loadInstances(true);
  await loadState(false);
  await loadDeadlines();
  if (currentTab === "trajectory") await loadTrajectory();
  if (currentTab === "history") await loadHistory();
  if (currentTab === "memory") await loadMemory();
  if (currentTab === "ab") await loadAbRuns();
  if (currentTab === "llm") { await loadLlmProviders(); await loadLlmCalls(); }
  if (currentTab === "autonomy") await loadAutonomy();
  if (currentTab === "organes") await loadOrganes();
  if (currentTab === "trajectoires") await loadTrajectoires();
  if (currentTab === "transversal") await loadTransversal();
  if (currentTab === "plateforme") await loadVisual();
}

/* ---------------- Actions ---------------- */
function bindActions() {
  bindLlmActions();
  bindAutonomyActions();
  bindOrganesActions();
  bindTrajectoiresActions();
  $("instance-select").addEventListener("change", async (e) => {
    currentId = e.target.value || null;
    if (currentId) localStorage.setItem("muse09.instance", currentId);
    historyState.offset = 0;
    $("overview-empty").hidden = Boolean(currentId);
    $("overview-content").hidden = !currentId;
    await loadState(false);
    await loadDeadlines();
    if (currentTab === "trajectory") await loadTrajectory();
    if (currentTab === "history") await loadHistory();
    if (currentTab === "memory") await loadMemory();
    if (currentTab === "llm") await loadLlmCalls();
    if (currentTab === "autonomy") await loadAutonomy();
  if (currentTab === "organes") await loadOrganes();
  if (currentTab === "trajectoires") await loadTrajectoires();
  });
  $("refresh-btn").addEventListener("click", (e) =>
    runAction(e.currentTarget, refreshAll, "Observatoire actualisé."));

  $("create-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = e.target.querySelector("button[type=submit]");
    await runAction(btn, async () => {
      const data = await api("/api/instances", { method: "POST", body: {
        name: $("create-name").value.trim(),
        clock_mode: $("create-clock").value,
        user_id: $("create-user").value.trim() || "parfait",
      }});
      currentId = data.instance && data.instance.instance_id;
      if (currentId) localStorage.setItem("muse09.instance", currentId);
      $("create-name").value = "";
      await refreshAll();
    }, "Instance créée : sa genèse est journalisée.");
  });

  $("interact-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!requireInstance()) return;
    await runAction(e.target.querySelector("button"), async () => {
      await api(instancePath("/interact"), { method: "POST",
        body: { text: $("interact-text").value.trim() } });
      $("interact-text").value = "";
      await loadState(false);
    }, "Interaction journalisée dans l'histoire de l'instance.");
  });

  $("remember-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!requireInstance()) return;
    await runAction(e.target.querySelector("button"), async () => {
      await api(instancePath("/remember"), { method: "POST", body: {
        kind: $("remember-kind").value,
        content: $("remember-content").value.trim(),
        importance: Number($("remember-importance").value) || 3,
      }});
      $("remember-content").value = "";
      await loadState(false);
    }, "Mémoire enregistrée avec sa provenance.");
  });

  $("deadline-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!requireInstance()) return;
    await runAction(e.target.querySelector("button"), async () => {
      await api(instancePath("/deadline"), { method: "POST", body: {
        title: $("deadline-title").value.trim(),
        due_at: $("deadline-due").value.trim(),
        importance: Number($("deadline-importance").value) || 3,
      }});
      $("deadline-title").value = "";
      await Promise.all([loadState(false), loadDeadlines()]);
    }, "Échéance enregistrée : la pression temporelle en tiendra compte.");
  });

  document.querySelectorAll("[data-advance-hours]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      if (!requireInstance()) return;
      const hours = Number(btn.dataset.advanceHours);
      if (!window.confirm("Avancer l'horloge de l'instance de " + hours +
          " h ? Cette absence fera partie de son histoire.")) return;
      await runAction(btn, async () => {
        await api(instancePath("/advance"), { method: "POST", body: { hours } });
        await loadState(false);
        if (currentTab === "trajectory") await loadTrajectory();
      }, "Temps avancé : l'instance a vécu cette absence.");
    });
  });
  $("advance-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!requireInstance()) return;
    const hours = Number($("advance-hours").value);
    if (!hours || hours <= 0) { setStatus("Indiquez un nombre d'heures positif.", true); return; }
    if (!window.confirm("Avancer l'horloge de " + hours + " h ?")) return;
    await runAction(e.target.querySelector("button"), async () => {
      await api(instancePath("/advance"), { method: "POST", body: { hours } });
      await loadState(false);
    }, "Temps avancé.");
  });

  const snapBtn = $("self-snapshot-btn");
  if (snapBtn) snapBtn.addEventListener("click", async (e) => {
    if (!requireInstance()) return;
    await runAction(e.currentTarget, async () => {
      await api(instancePath("/self-snapshot"), { method: "POST", body: {} });
      await loadState(false);
    }, "Snapshot de soi journalisé.");
  });
  $("tick-btn").addEventListener("click", async (e) => {
    if (!requireInstance()) return;
    await runAction(e.currentTarget, async () => {
      await api(instancePath("/tick"), { method: "POST", body: {} });
      await loadState(false);
    }, "Tick effectué.");
  });
  $("pause-btn").addEventListener("click", async (e) => {
    if (!requireInstance()) return;
    await runAction(e.currentTarget, async () => {
      await api(instancePath("/pause"), { method: "POST", body: {} });
      await refreshAll();
    }, "Instance mise en pause proprement.");
  });
  $("resume-btn").addEventListener("click", async (e) => {
    if (!requireInstance()) return;
    await runAction(e.currentTarget, async () => {
      await api(instancePath("/resume"), { method: "POST", body: {} });
      await refreshAll();
    }, "Instance reprise : son histoire est intacte.");
  });
  $("export-btn").addEventListener("click", async (e) => {
    if (!requireInstance()) return;
    await runAction(e.currentTarget, async () => {
      const data = await api(instancePath("/export"));
      const blob = new Blob([JSON.stringify(data, null, 2)],
        { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "muse-export-" + currentId.slice(0, 8) + ".json";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    }, "Export JSON téléchargé.");
  });

  $("history-filter").addEventListener("submit", async (e) => {
    e.preventDefault();
    historyState.type = $("history-type").value.trim();
    historyState.limit = Number($("history-limit").value) || 50;
    historyState.offset = 0;
    await loadHistory();
  });
  $("history-prev").addEventListener("click", async () => {
    historyState.offset = Math.max(0, historyState.offset - historyState.limit);
    await loadHistory();
  });
  $("history-next").addEventListener("click", async () => {
    historyState.offset += historyState.limit;
    await loadHistory();
  });

  $("snapshot-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!requireInstance()) return;
    await runAction(e.target.querySelector("button"), async () => {
      const snap = await api(instancePath("/snapshot"), { method: "POST",
        body: { label: $("snapshot-label").value.trim() } });
      $("snapshot-result").innerHTML = "<div>Snapshot <span class=\"mono\">" +
        esc(shortHash(snap.snapshot_id)) + "</span> · tête du journal <span class=\"mono\">" +
        esc(shortHash(snap.journal_head)) + "</span> · " + esc(fmtDate(snap.created_at)) + "</div>";
      await loadState(false);
    }, "Snapshot pris, hashes figés.");
  });
  $("clone-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!requireInstance()) return;
    await runAction(e.target.querySelector("button"), async () => {
      const data = await api(instancePath("/clone"), { method: "POST",
        body: { name: $("clone-name").value.trim() || undefined } });
      const clone = data.instance || {};
      $("clone-result").innerHTML = "<div>Clone créé : <strong>" +
        esc(dash(clone.name)) + "</strong> <span class=\"mono\">" +
        esc(shortHash(clone.instance_id)) + "</span> — sélectionnez-le ci-dessus pour suivre sa trajectoire propre.</div>";
      await loadInstances(true);
      await loadHealth();
    }, "Clone créé avec parent tracé.");
  });

  $("decide-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!requireInstance()) return;
    let candidates;
    try {
      candidates = JSON.parse($("decide-candidates").value);
    } catch (err) {
      setStatus("Candidats : JSON invalide (" + err.message + ").", true);
      return;
    }
    await runAction(e.target.querySelector("button"), async () => {
      const ranking = await api(instancePath("/rule-ranking"), { method: "POST", body: {
        query: $("decide-query").value.trim(),
        candidates,
        use_history: $("decide-history").checked,
      }});
      $("rule-ranking-result").innerHTML =
        "<p><strong>" + esc(ranking.label || "Classement par règles (pas une IA)") +
        "</strong> — en tête : <span class=\"mono\">" + esc(dash(ranking.top_action)) +
        "</span>. Ce n'est pas une décision d'instance.</p><p class=\"hint\">" +
        esc(ranking.rationale || "") + "</p>";
      await loadState(false);
      setStatus("Classement par règles (pas une IA) : " +
        dash(ranking.top_action) + " en tête.", false);
    });
  });
  $("correct-decision").addEventListener("change", () => {
    $("correct-action").value = "";
    suggestCorrection();
  });
  $("correct-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!requireInstance()) return;
    if (!$("correct-decision").value) {
      setStatus("Aucune décision à corriger pour le moment.", true);
      return;
    }
    await runAction(e.target.querySelector("button"), async () => {
      await api(instancePath("/correct"), { method: "POST", body: {
        decision_id: $("correct-decision").value,
        corrected_action: $("correct-action").value.trim(),
        explanation: $("correct-explanation").value.trim(),
      }});
      $("correct-explanation").value = "";
      await Promise.all([loadState(false), loadMemory()]);
    }, "Correction journalisée : elle pèsera sur l'avenir, sans réécrire le passé.");
  });

  const setModulation = async (enabled, btn) => {
    if (!requireInstance()) return;
    const verb = enabled ? "Activer" : "Désactiver";
    if (!window.confirm(verb + " la modulation temporelle ? La bascule sera journalisée (engine_toggled).")) return;
    const maxBonus = $("modulation-max").value === ""
      ? undefined : Number($("modulation-max").value);
    await runAction(btn, async () => {
      await api(instancePath("/modulation"), { method: "POST",
        body: { enabled, max_bonus: maxBonus } });
      await loadState(false);
    }, "Modulation " + (enabled ? "activée" : "désactivée") + ".");
  };
  $("modulation-on").addEventListener("click", (e) => setModulation(true, e.currentTarget));
  $("modulation-off").addEventListener("click", (e) => setModulation(false, e.currentTarget));

  $("ab-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!requireInstance()) return;
    const arms = [...document.querySelectorAll("#ab-arms input:checked")]
      .map((input) => input.value);
    if (!arms.length) { setStatus("Choisissez au moins un bras.", true); return; }
    const repetitions = Number($("ab-repetitions").value) || 3;
    const estimatedCalls = estimateAbCalls(arms, repetitions);
    const costNote = " Environ " + estimatedCalls +
      " appels à la vraie IA de l'instance, avec coût en tokens chez " +
      "le provider (gratuit en local Ollama).";
    if (!window.confirm("Lancer le protocole A/B (" + arms.length + " bras × " +
        repetitions + " répétitions) sur des clones isolés ?" + costNote +
        " L'instance de base ne sera pas modifiée.")) return;
    const status = $("ab-status");
    status.classList.remove("is-error");
    status.textContent = "Protocole en cours : clonage, traitements et sondes…";
    await runAction($("ab-run-btn"), async () => {
      const report = await api("/api/ab", { method: "POST", body: {
        base_instance_id: currentId, arms, repetitions,
      }});
      renderAbReport(report);
      status.textContent = "Run terminé : " + dash(report.run_id) +
        (report.llm ? " · " + report.llm.provider + "/" + report.llm.model_id : "") +
        " · sondes " + dash(report.probes_version) + ".";
      await Promise.all([loadAbRuns(), loadInstances(true), loadHealth()]);
    }).then((result) => {
      if (result === null) {
        status.textContent = "Le protocole a échoué — voir le message ci-dessus.";
        status.classList.add("is-error");
      }
    });
  });

  document.querySelectorAll(".tab").forEach((tab) => {
    tab.addEventListener("click", async () => {
      currentTab = tab.dataset.tab;
      document.querySelectorAll(".tab").forEach((t) => {
        t.classList.toggle("is-active", t === tab);
        t.setAttribute("aria-selected", t === tab ? "true" : "false");
      });
      document.querySelectorAll(".tab-panel").forEach((panel) => {
        panel.hidden = panel.id !== "tab-" + currentTab;
      });
      if (currentTab === "trajectory") await loadTrajectory();
      if (currentTab === "history") await loadHistory();
      if (currentTab === "memory") await loadMemory();
      if (currentTab === "ab") await loadAbRuns();
      if (currentTab === "llm") { await loadLlmProviders(); await loadLlmCalls(); }
      if (currentTab === "autonomy") await loadAutonomy();
  if (currentTab === "organes") await loadOrganes();
  if (currentTab === "trajectoires") await loadTrajectoires();
  if (currentTab === "transversal") await loadTransversal();
  if (currentTab === "plateforme") await loadVisual();
    });
  });
}

/* ---------------- Initialisation & polling ---------------- */
function initStatic() {
  $("ab-arms").innerHTML = ARMS.map(([value, label]) =>
    '<label class="check"><input type="checkbox" value="' + esc(value) +
    '" checked> ' + esc(label) + ' <span class="mono hint">' + esc(value) +
    "</span></label>").join("");
  const armOptions = ARMS.map(([value, label]) =>
    '<option value="' + esc(value) + '"' +
    (value === "memory_time" ? " selected" : "") + ">" + esc(label) +
    "</option>").join("");
  $("llm-arm").innerHTML = armOptions;
  $("fa-arm").innerHTML = armOptions;
  $("sm-arm").innerHTML = armOptions;
  updateAbCost();
  $("decide-candidates").value = JSON.stringify([
    { action_id: "travailler_profond", description: "Bloc de travail concentré",
      present_relevance: 0.7, history_relevance: 0.6, risk: 0.2,
      feasibility: 0.8, utility: 0.85, temporal_fit: 0.7 },
    { action_id: "repondre_messages", description: "Traiter les messages en attente",
      present_relevance: 0.85, history_relevance: 0.3, risk: 0.1,
      feasibility: 0.95, utility: 0.5, temporal_fit: 0.4 },
    { action_id: "se_reposer", description: "Pause de récupération",
      present_relevance: 0.4, history_relevance: 0.5, risk: 0.05,
      feasibility: 1.0, utility: 0.45, temporal_fit: 0.6 },
  ], null, 2);
}
async function init() {
  initStatic();
  bindActions();
  try {
    await loadLlmProviders();
    await refreshAll();
    if (!currentId) {
      setStatus("Aucune instance : créez-en une, ou relancez le serveur avec --demo.", false);
    }
  } catch (e) {
    setStatus(e.message || String(e), true);
  }
  /* Polling raisonnable : 5 s, suspendu quand l'onglet est caché. */
  setInterval(() => {
    if (document.hidden) return;
    if (currentTab === "plateforme") loadVisual(true);
    if (currentId) loadState(true);
  }, 5000);
}
document.addEventListener("DOMContentLoaded", init);

/* ---------------- Plateforme MUSE 0.23 — identité Nuit lagune ----------------
   Pages accueil/blocs/moteurs/cohortes/événements/sondes/anomalies/
   résultats, recherche globale, graphiques maison, flux SSE animé.
   Données réelles uniquement : /api/visual/* (lecture seule) +
   /api/causal/overview. Aucun appel modèle déclenché par l'affichage. */
const pf = {
  page: "accueil", overview: null, causal: null, initialTotals: null,
  fluxKeys: new Set(), blocksOffset: 0, eventsOffset: 0,
  series: null, wired: false, stream: null, refreshTimer: null,
  incoming: [], freshInstances: new Set(), countdownTimer: null,
};
let lastVisualAt = 0;
function hbars(items, color) {
  const max = Math.max(1, ...items.map((i) => i.value));
  return items.map((i) =>
    '<div class="hbar-row"><span>' + esc(i.label) + "</span>" +
    '<span class="hbar-track"><span class="hbar-fill ' + (color || "") +
    '" style="display:block;width:' + Math.round(100 * i.value / max) +
    '%"></span></span><span class="hbar-val">' + esc(i.display) +
    "</span></div>").join("");
}
function donut(items) {
  const total = items.reduce((a, i) => a + i.value, 0) || 1;
  let angle = -90, paths = "";
  items.forEach((i, idx) => {
    const sweep = 360 * i.value / total;
    const a0 = angle * Math.PI / 180, a1 = (angle + sweep) * Math.PI / 180;
    const large = sweep > 180 ? 1 : 0;
    paths += '<path d="M60 60 L' + (60 + 52 * Math.cos(a0)).toFixed(1) + " " +
      (60 + 52 * Math.sin(a0)).toFixed(1) + " A52 52 0 " + large + " 1 " +
      (60 + 52 * Math.cos(a1)).toFixed(1) + " " +
      (60 + 52 * Math.sin(a1)).toFixed(1) + ' Z" fill="' +
      PALETTE[idx % PALETTE.length] + '"><title>' + esc(i.label) + " : " +
      i.value + "</title></path>";
    angle += sweep;
  });
  return '<div class="pf-donut-row"><svg class="pf-donut" viewBox="0 0 120 120" role="img" aria-label="Répartition">' +
    paths + '<circle cx="60" cy="60" r="30" class="pf-donut-hole"/></svg>' +
    '<div class="pf-donut-legend">' + items.map((i, idx) =>
      '<span><span class="legend-swatch" style="background:' +
      PALETTE[idx % PALETTE.length] + '"></span>' + esc(i.label) + " · " +
      fmtNum(i.value) + "</span>").join("") + "</div></div>";
}
function gauge(label, value, total, note) {
  const pct = total ? Math.round(100 * value / total) : 0;
  return '<div class="pf-gauge"><div class="pf-gauge-head"><span>' +
    esc(label) + "</span><strong>" + fmtNum(value) + " / " + fmtNum(total) +
    " (" + pct + " %)</strong></div>" +
    '<span class="hbar-track pf-gauge-track"><span class="hbar-fill" style="display:block;width:' +
    pct + '%"></span></span>' +
    (note ? '<p class="hint">' + esc(note) + "</p>" : "") + "</div>";
}
function seriesChart(points, type, scale) {
  if (!points.length) return emptyState("Aucun point de série mesuré.");
  const W = 720, H = 260, L = 52, R = 16, T = 14, B = 38;
  const plotW = W - L - R, plotH = H - T - B;
  const vals = points.map((p) => scale === "log"
    ? Math.log10(1 + p.count) : p.count);
  const maxY = Math.max(1, ...vals);
  const x = (i) => L + (points.length === 1 ? plotW / 2
    : (i / (points.length - 1)) * plotW);
  const y = (v) => T + plotH - (v / maxY) * plotH;
  let svg = '<svg class="chart" viewBox="0 0 ' + W + " " + H +
    '" role="img" aria-label="Activité dans le temps">';
  for (let g = 0; g <= 4; g++) {
    const v = (maxY / 4) * g, yy = y(v);
    const label = scale === "log" ? Math.round(Math.pow(10, v) - 1) : v;
    svg += '<line class="grid-line" x1="' + L + '" y1="' + yy + '" x2="' +
      (W - R) + '" y2="' + yy + '"/><text x="' + (L - 8) + '" y="' +
      (yy + 4) + '" text-anchor="end">' + esc(fmtNum(label, 0)) + "</text>";
  }
  const idxs = [...new Set([0, Math.floor((points.length - 1) / 2),
    points.length - 1])];
  idxs.forEach((i) => {
    svg += '<text x="' + x(i) + '" y="' + (H - 12) +
      '" text-anchor="middle">' + esc(points[i].date) + "</text>";
  });
  if (type === "barres") {
    const bw = Math.max(2, plotW / points.length * 0.7);
    points.forEach((p, i) => {
      svg += '<rect x="' + (x(i) - bw / 2).toFixed(1) + '" y="' +
        y(vals[i]).toFixed(1) + '" width="' + bw.toFixed(1) + '" height="' +
        (T + plotH - y(vals[i])).toFixed(1) +
        '" fill="#2ee6a8"><title>' + esc(p.date) + " : " + p.count +
        " événements</title></rect>";
    });
  } else {
    let d = points.map((p, i) =>
      (i ? "L" : "M") + x(i).toFixed(1) + " " + y(vals[i]).toFixed(1)
    ).join(" ");
    if (type === "aire") {
      svg += '<path d="' + d + " L" + x(points.length - 1).toFixed(1) +
        " " + (T + plotH) + " L" + x(0).toFixed(1) + " " + (T + plotH) +
        ' Z" fill="rgba(94,200,165,.25)"/>';
    }
    svg += '<path d="' + d + '" fill="none" stroke="#2ee6a8" stroke-width="2.2" stroke-linejoin="round"/>';
    if (points.length <= 90) {
      points.forEach((p, i) => {
        svg += '<circle cx="' + x(i).toFixed(1) + '" cy="' +
          y(vals[i]).toFixed(1) + '" r="2.6" fill="#2ee6a8"><title>' +
          esc(p.date) + " : " + p.count + " événements</title></circle>";
      });
    }
  }
  return svg + "</svg>";
}
function resultCard(r) {
  const maxTotal = Math.max(1, ...(r.barres || []).map((b) => b.total));
  const barsHtml = (r.barres || []).map((b) =>
    '<div class="hbar-row"><span>' + esc(b.label) + "</span>" +
    '<span class="hbar-track"><span class="hbar-fill' +
    (b.valeur === 0 ? " red" : "") + '" style="display:block;width:' +
    Math.round(100 * b.valeur / maxTotal) + '%"></span></span>' +
    '<span class="hbar-val">' + b.valeur + "/" + b.total + "</span></div>"
  ).join("");
  return '<article class="result-card"><h3>' + esc(r.titre) + "</h3>" +
    barsHtml +
    '<p class="oiu"><b>Observation :</b> ' + esc(r.observation) + "</p>" +
    '<p class="oiu"><b>Interprétation :</b> ' + esc(r.interpretation) + "</p>" +
    '<p class="oiu"><b>Incertitude :</b> ' + esc(r.incertitude) + "</p>" +
    '<p class="oiu"><b>État de clôture :</b> ' + esc(r.etat_cloture) +
    "</p></article>";
}
function integrityBadge(status) {
  const labels = {
    verified: ["vérifiée", "ok"],
    referentially_consistent: ["référentielle · integrity_unverified", "warn"],
    incomplete: ["incomplète (source)", ""],
    invalid: ["invalide", "bad"],
    ambiguous: ["ambiguë", "warn"],
  };
  const [label, kind] = labels[status] || [status || "non mesurée", ""];
  return '<span class="pf-badge ' + kind + '">' + esc(label) + "</span>";
}
function blockCard(b, compact) {
  return '<button type="button" class="block-card' +
    (compact ? " is-compact" : "") + '" data-instance="' +
    esc(b.instance_id) + '"><span class="block-height">' +
    fmtNum(b.height) + '</span><span class="block-name">' +
    esc(b.name) + '</span><span class="block-meta">' +
    esc(b.cohort) + " · " + esc(b.life_state || "—") + " · " +
    esc(b.clock_mode || "—") + " · " + esc(b.model_id || "aucun modèle") +
    "</span>" + integrityBadge(b.integrity) +
    '<span class="block-meta">tête ' +
    esc(b.head_hash_short || b.head_hash || "—") + " · " +
    esc(b.last_event_type || "—") + "</span>" +
    '<span class="block-meta">âge horloge instance : ' +
    esc(b.age_seconds_instance_clock == null ? "non mesuré"
      : fmtDuration(b.age_seconds_instance_clock)) + "</span></button>";
}
function wireBlocks(root) {
  (root || document).querySelectorAll(".block-card, .pf-cube, [data-instance]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      currentId = btn.dataset.instance;
      localStorage.setItem("muse09.instance", currentId);
      const sel = $("instance-select");
      if (sel) sel.value = currentId;
      document.querySelector('[data-tab="overview"]').click();
      await loadState(false);
    });
  });
}
function fluxRow(f, fresh) {
  const key = f.instance_id + ":" + f.revision + ":" + f.hash;
  return '<button type="button" class="flux-row pf-flux-btn' +
    (fresh ? " pf-fresh" : "") + '" data-event-instance="' +
    esc(f.instance_id) + '" data-event-revision="' + esc(f.revision) +
    '" data-flux-key="' + esc(key) + '"><span class="flux-type">' +
    esc(f.type) + "</span><span>" + esc(f.name) +
    ' <span class="hint">(' + esc(f.engine) + ")</span></span>" +
    '<span class="block-meta">rév. ' + fmtNum(f.revision) + " · " +
    esc(fmtDate(f.recorded_at)) + " · " + esc(shortHash(f.hash)) +
    "</span></button>";
}
function wireFlux(root) {
  (root || document).querySelectorAll(".pf-flux-btn").forEach((btn) => {
    btn.addEventListener("click", () =>
      pfEventDetail(btn.dataset.eventInstance, btn.dataset.eventRevision));
  });
}
async function pfEventDetail(instanceId, revision) {
  try {
    const d = await api("/api/visual/event?instance_id=" +
      encodeURIComponent(instanceId) + "&revision=" +
      encodeURIComponent(revision));
    pfShowPage("evenements");
    const card = $("pf-event-detail-card");
    card.hidden = false;
    $("pf-event-detail").innerHTML = "<h2>Événement — " + esc(d.type) +
      "</h2>" + kvHtml([
        ["Instance", esc(d.name) + ' <span class="mono">' +
          esc(d.instance_id) + "</span>"],
        ["Cohorte / moteur", esc(d.cohort) + " · " + esc(d.engine)],
        ["Révision", fmtNum(d.revision)],
        ["occurred_at (horloge instance)", esc(fmtDate(d.occurred_at))],
        ["recorded_at (horloge instance)", esc(fmtDate(d.recorded_at))],
        ["hash", '<span class="mono">' + esc(d.hash) + "</span>"],
        ["prev_hash", '<span class="mono">' + esc(d.prev_hash) + "</span>"],
        ["cause", esc(d.cause || "—")],
        ["correlation_id (fil 0.24)", d.correlation_id
          ? '<span class="mono">' + esc(d.correlation_id) + "</span>"
          : "null — antérieur à 0.24, non reconstruit"],
        ["causation_id (production mécanique)", d.causation_id
          ? '<span class="mono">' + esc(d.causation_id) + "</span>"
          : "— début d'opération ou historique"],
        ["Clés du payload", esc((d.payload_cles || []).join(", "))],
      ]) + "<h3>Payload résumé</h3><pre class=\"pf-pre\">" +
      esc(JSON.stringify(d.payload_resume, null, 2)) + "</pre>" +
      '<p class="hint">' + esc(d.note || "") + "</p>" +
      (d.correlation_id
        ? '<button type="button" class="pf-thread-btn" ' +
          'data-correlation="' + esc(d.correlation_id) +
          '">🧵 Suivre le fil complet (temps → action)</button>' +
          '<div id="pf-thread"></div>'
        : "");
    const tb = card.querySelector(".pf-thread-btn");
    if (tb) tb.addEventListener("click", () =>
      pfCorrelationThread(tb.dataset.correlation));
    card.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (e) { setStatus(e.message, true); }
}

async function pfCorrelationThread(cid) {
  try {
    const t = await api("/api/visual/correlation?id=" +
      encodeURIComponent(cid));
    const el = $("pf-thread");
    if (!el) return;
    el.innerHTML = "<h3>🧵 Fil " + esc(cid.slice(0, 8)) + "… — " +
      fmtNum(t.events.length) + " événements · moteurs : " +
      esc(t.engines_traversed.join(", ")) + "</h3>" +
      '<p class="hint">⬇ succession (révision/prev_hash) ≠ ' +
      "causalité · ⟵ causation_id = production mécanique</p>" +
      t.events.map((e) =>
        '<div class="pf-thread-row"><b>' + esc(e.type) + "</b> · " +
        esc(e.engine) + " · rév. " + fmtNum(e.revision) +
        (e.causation_id
          ? ' <span class="hint">⟵ causé par ' +
            esc(e.causation_id.slice(0, 8)) + "…</span>"
          : ' <span class="hint">(début du fil)</span>') +
        "<br><span class=\"hint\">" + esc(e.name) + " · " +
        esc(fmtDate(e.recorded_at)) + " · " + esc(shortHash(e.hash)) +
        "</span></div>").join("") +
      '<p class="hint">' + esc(t.note) + "</p>";
  } catch (e) { setStatus(e.message, true); }
}
function pfShowPage(page) {
  pf.page = page;
  document.querySelectorAll(".pf-nav-btn").forEach((b) =>
    b.classList.toggle("is-active", b.dataset.pfPage === page));
  document.querySelectorAll(".pf-page").forEach((el) => {
    el.hidden = el.id !== "pf-page-" + page;
  });
  const loaders = { blocs: pfLoadBlocks, moteurs: pfLoadEngines,
    cohortes: pfLoadCohorts, evenements: pfLoadEvents,
    sondes: pfLoadSondes, anomalies: pfLoadAnomalies };
  if (loaders[page]) loaders[page]().catch((e) => setStatus(e.message, true));
}
function pfFillSelect(id, items, valueKey) {
  const sel = $(id);
  if (!sel) return;
  const current = sel.value;
  const first = sel.options[0] ? sel.options[0].outerHTML : "";
  sel.innerHTML = first + items.map((i) =>
    '<option value="' + esc(i[valueKey || "label"]) + '">' +
    esc(i.label) + " (" + fmtNum(i.count != null ? i.count : i.events) +
    ")</option>").join("");
  sel.value = current;
}

/* ---- 0.23 identité Nuit lagune : cubes 3D, treemap, aires, entrants, tableaux ---- */
function pfCube(b, waiting) {
  const fresh = pf.freshInstances.has(b.instance_id) ? " pf-cube-fresh" : "";
  return '<div class="pf-cube-wrap' + (waiting ? " is-waiting" : "") + '">' +
    '<button type="button" class="pf-cube' + (waiting ? " is-waiting" : "") + fresh +
    '" data-instance="' + esc(b.instance_id) + '">' +
    '<span class="pf-cube-height">#' + fmtNum(b.height) + "</span>" +
    '<span class="pf-cube-name">' + esc(b.name) + "</span>" +
    '<span class="pf-cube-big">' + fmtNum(b.height) + " événements</span>" +
    '<span class="pf-cube-meta">' + esc(b.model_id || "aucun modèle") +
    "<br>horloge " + esc(b.clock_mode || "—") + " · " + esc(b.life_state || "—") +
    "<br>âge " + esc(b.age_seconds_instance_clock == null ? "non mesuré"
      : fmtDuration(b.age_seconds_instance_clock)) +
    "<br>tête " + esc(b.head_hash_short || b.head_hash || "—") + "…</span></button>" +
    '<span class="pf-pool-badge">' + esc(b.cohort) + "</span></div>";
}
function pfRenderHero(v) {
  const blocks = v.blocks || [];
  const waiting = blocks.filter((b) => b.life_state === "running")
    .slice().sort((a, b) => String(b.registered_at_real || b.last_recorded_at || "")
      .localeCompare(String(a.registered_at_real || a.last_recorded_at || "")))
    .slice(0, 4);
  const confirmed = blocks.slice(0, 6);
  $("visual-hero-waiting").innerHTML = waiting.map((b) => pfCube(b, true)).join("") ||
    emptyState("Aucune instance active récente mesurée.");
  $("visual-hero-confirmed").innerHTML = confirmed.map((b) => pfCube(b, false)).join("") ||
    emptyState("Aucun bloc confirmé mesuré.");
  wireBlocks($("visual-hero-waiting")); wireBlocks($("visual-hero-confirmed"));
}
function pfRenderCountdown() {
  const el = $("pf-countdown"); if (!el) return;
  const target = Date.UTC(2027, 0, 5, 12, 45, 0); /* 12h45 Abidjan = UTC */
  const tick = () => {
    const ms = target - Date.now();
    if (ms <= 0) { el.innerHTML = '<div class="pf-count-big">Verdict temps réel dû</div>' +
      '<p class="hint">Sonde A/B programmée le 5 janvier 2027 à 12h45, heure d\'Abidjan.</p>'; return; }
    const d = Math.floor(ms / 864e5), h = Math.floor(ms / 36e5) % 24,
      m = Math.floor(ms / 6e4) % 60, sec = Math.floor(ms / 1e3) % 60;
    el.innerHTML = '<div class="pf-count-big">' + d + " j " + h + " h " + m + " min " + sec + ' s</div>' +
      '<div class="pf-count-bar"></div>' +
      '<p class="hint">Sonde de la paire temps réel A/B le 5 janvier 2027 à 12h45, heure d\'Abidjan — sept vrais jours après leur naissance. Compte à rebours réel, calculé dans ton navigateur.</p>';
  };
  tick();
  if (!pf.countdownTimer) pf.countdownTimer = setInterval(tick, 1000);
}
function pfTreemap(items) {
  const total = items.reduce((a, i) => a + i.value, 0) || 1;
  const cells = [];
  (function layout(list, x, y, w, h) {
    if (!list.length) return;
    if (list.length === 1) { cells.push({ ...list[0], x, y, w, h }); return; }
    const sum = list.reduce((a, i) => a + i.value, 0);
    let acc = 0, cut = 1;
    while (cut < list.length - 1 && acc + list[cut - 1].value < sum / 2) { acc += list[cut - 1].value; cut++; }
    const a = list.slice(0, cut), b = list.slice(cut);
    const frac = a.reduce((s, i) => s + i.value, 0) / sum;
    if (w >= h) { layout(a, x, y, w * frac, h); layout(b, x + w * frac, y, w * (1 - frac), h); }
    else { layout(a, x, y, w, h * frac); layout(b, x, y + h * frac, w, h * (1 - frac)); }
  })(items.slice().sort((a, b) => b.value - a.value), 0, 0, 100, 100);
  const colors = ["#c94a38","#087f6d","#c9a45c","#1789a3","#a95d72","#6f9e3f","#d97b4f","#14919b","#b85c50","#7fae6d","#2a9db8","#b08d57","#3f9e7a","#c25e6e","#5da85f","#4a90b8","#a68a4f"];
  return cells.map((c, i) =>
    '<button type="button" class="pf-tree-cell" data-cohort="' + esc(c.label) +
    '" style="left:' + c.x + "%;top:" + c.y + "%;width:" + c.w + "%;height:" + c.h +
    "%;background:" + colors[i % colors.length] + '" title="' + esc(c.label) +
    " : " + c.value + ' instances">' + (c.w > 9 && c.h > 9
      ? esc(c.label) + "<br>" + fmtNum(c.value) : fmtNum(c.value)) + "</button>").join("");
}
function pfStackedChart(series) {
  const dates = (series.points || []).map((p) => p.date);
  if (!dates.length) return emptyState("Aucune série mesurée.");
  const engines = Object.entries(series.par_moteur || {})
    .map(([name, pts]) => ({ name, total: pts.reduce((a, p) => a + p.count, 0),
      byDate: Object.fromEntries(pts.map((p) => [p.date, p.count])) }))
    .sort((a, b) => b.total - a.total).slice(0, 6);
  const W = 720, H = 260, L = 46, R = 12, T = 12, B = 34, pw = W - L - R, ph = H - T - B;
  const totals = dates.map((d) => engines.reduce((a, e) => a + (e.byDate[d] || 0), 0));
  const maxY = Math.max(1, ...totals);
  const x = (i) => L + (dates.length === 1 ? pw / 2 : i / (dates.length - 1) * pw);
  const y = (v) => T + ph - v / maxY * ph;
  const colors = ["#ff7a66","#12b981","#e6c98c","#4cc9d8","#d69aab","#8bd450"];
  let svg = '<svg class="chart" viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="Aires empilées par moteur">';
  const cum = dates.map(() => 0);
  engines.forEach((e, ei) => {
    const top = dates.map((d, i) => cum[i] + (e.byDate[d] || 0));
    let dpath = top.map((v, i) => (i ? "L" : "M") + x(i).toFixed(1) + " " + y(v).toFixed(1)).join(" ");
    dpath += dates.map((d, i) => "L" + x(dates.length - 1 - i).toFixed(1) + " " +
      y(cum[dates.length - 1 - i]).toFixed(1)).join(" ") + " Z";
    svg += '<path d="' + dpath + '" fill="' + colors[ei] + '" opacity=".88"><title>' +
      esc(e.name) + " : " + e.total + ' événements</title></path>';
    dates.forEach((d, i) => { cum[i] = top[i]; });
  });
  [0, Math.floor((dates.length - 1) / 2), dates.length - 1].forEach((i) => {
    svg += '<text x="' + x(i) + '" y="' + (H - 10) + '" text-anchor="middle">' + esc(dates[i]) + "</text>"; });
  svg += '<text x="4" y="' + (T + 8) + '">' + fmtNum(maxY) + "</text></svg>";
  svg += '<div class="legend">' + engines.map((e, i) =>
    '<span class="legend-item"><span class="legend-swatch" style="background:' +
    colors[i] + '"></span>' + esc(e.name) + " · " + fmtNum(e.total) + "</span>").join("") + "</div>";
  return svg;
}
function pfIncomingChart() {
  const pts = pf.incoming;
  if (!pts.length) return emptyState("En attente du premier événement SSE de cette session — courbe à zéro, rien d'inventé.");
  return seriesChart(pts.map((p) => ({ date: p.label, count: p.count })), "courbe", "lineaire");
}
function pfRenderTables(v) {
  $("pf-latest-blocks").innerHTML = '<div class="table-wrap"><table class="pf-table"><thead><tr>' +
    "<th>Hauteur</th><th>Instance</th><th>Cohorte</th><th>Modèle</th><th>Événements</th></tr></thead><tbody>" +
    (v.blocks || []).slice(0, 8).map((b) => "<tr><td><button type=\"button\" data-instance=\"" +
      esc(b.instance_id) + '">#' + fmtNum(b.height) + "</button></td><td>" + esc(b.name) +
      "</td><td>" + esc(b.cohort) + "</td><td>" + esc(b.model_id || "—") + "</td><td>" +
      fmtNum(b.height) + "</td></tr>").join("") + "</tbody></table></div>";
  $("pf-latest-events").innerHTML = '<div class="table-wrap"><table class="pf-table"><thead><tr>' +
    "<th>Type</th><th>Instance</th><th>Moteur</th><th>Hash</th></tr></thead><tbody>" +
    (v.flux || []).slice(0, 8).map((f) => "<tr><td><button type=\"button\" data-event-instance=\"" +
      esc(f.instance_id) + '" data-event-revision="' + esc(f.revision) + '">' + esc(f.type) +
      "</button></td><td>" + esc(f.name) + "</td><td>" + esc(f.engine) +
      '</td><td class="mono">' + esc(shortHash(f.hash)) + "…</td></tr>").join("") +
    "</tbody></table></div>";
  wireBlocks($("pf-latest-blocks"));
  $("pf-latest-events").querySelectorAll("[data-event-instance]").forEach((btn) =>
    btn.addEventListener("click", () => pfEventDetail(btn.dataset.eventInstance, btn.dataset.eventRevision)));
}
function pfRenderAccueil(v, c) {
  const tot = v.totals || {};
  const causal = v.causal || {};
  const validity = causal.validite_par_statut || {};
  $("visual-kpis").innerHTML = [
    ["Instances", fmtNum(tot.instances),
     fmtNum(tot.material) + " matérielles + " +
     fmtNum(tot.source_reference) + " sources"],
    ["Événements journalisés", fmtNum(tot.events), "toutes chaînes"],
    ["Cohortes", fmtNum(tot.cohorts), "expériences et vies"],
    ["Types d'événements", fmtNum(tot.event_types),
     fmtNum(tot.engines_actifs) + " moteurs actifs journalisés"],
    ["Fiches de transformation", fmtNum(causal.cartes),
     fmtNum((causal.decisions_niveau || {}).accorde) + " niveau accordé, " +
     fmtNum((causal.decisions_niveau || {}).refuse) + " refusés"],
    ["Instruments validés", fmtNum(validity.valide || 0),
     fmtNum(causal.validite_entrees) + " entrées, " +
     fmtNum(causal.validite_provisoires) + " provisoires bornées"],
    ["integrity_unverified", fmtNum(tot.integrity_unverified),
     "filiations référentielles conservées"],
    ["Latence LLM médiane",
     v.latency_llm ? fmtNum(v.latency_llm.mediane_s, 1) + " s" : "—",
     v.latency_llm ? "n=" + fmtNum(v.latency_llm.n) +
       " appels journalisés" : "non mesurée"],
  ].map(([label, value, sub]) =>
    '<div class="kpi"><span class="kpi-label">' + esc(label) +
    '</span><span class="kpi-value">' + esc(value) +
    '</span><span class="kpi-sub">' + esc(sub) + "</span></div>").join("");
  if (pf.initialTotals) {
    const dI = tot.instances - pf.initialTotals.instances;
    const dE = tot.events - pf.initialTotals.events;
    $("pf-deltas").textContent = "Depuis l'ouverture de la page : " +
      (dI >= 0 ? "+" : "") + dI + " instance(s), " +
      (dE >= 0 ? "+" : "") + dE + " événement(s). Santé : plateforme " +
      (v.version || "") + ", snapshot réel " +
      fmtDate(v.generated_at_real) + ".";
  }
  const levels = ((v.results || {}).trois_niveaux || []);
  $("visual-levels").innerHTML = levels.map((l) =>
    '<div class="level-row"><span class="level-badge' +
    (l.niveau === 2 ? " amber" : l.niveau === 3 ? " red" : "") + '">' +
    l.niveau + "</span><div><strong>" + esc(l.nom) + " — " +
    esc(l.statut) + '</strong><br><span class="hint">' +
    esc(l.detail) + "</span></div></div>").join("");
  pfRenderHero(v); pfRenderCountdown(); pfRenderTables(v);
  $("pf-treemap").innerHTML = pfTreemap((v.cohorts || []).map((x) =>
    ({ label: x.label, value: x.count })));
  $("pf-treemap").querySelectorAll("[data-cohort]").forEach((btn) =>
    btn.addEventListener("click", () => { pfShowPage("cohortes"); pfCohortDetail(btn.dataset.cohort); }));
  $("pf-incoming").innerHTML = pfIncomingChart();
  $("visual-cohorts").innerHTML = donut(
    (v.cohorts || []).map((x) => ({ label: x.label, value: x.count }))) +
    hbars((v.cohorts || []).map((x) => ({ label: x.label, value: x.count,
      display: fmtNum(x.count) })));
  const integ = {};
  (v.integrity || []).forEach((x) => { integ[x.label] = x.count; });
  $("visual-integrity").innerHTML =
    gauge("Chaînes vérifiées (journal, chaîne unique)",
      integ.verified || 0, tot.instances,
      "Filiation reconstruite ≠ provenance authentifiée ; audit complet identity+provenance dans Transversal.") +
    hbars([
      { label: "Vérifiées", value: integ.verified || 0,
        display: fmtNum(integ.verified) },
      { label: "Référentielles (integrity_unverified)",
        value: integ.referentially_consistent || 0,
        display: fmtNum(integ.referentially_consistent) },
      { label: "Incomplètes (sources)", value: integ.incomplete || 0,
        display: fmtNum(integ.incomplete) },
      { label: "Invalides", value: integ.invalid || 0,
        display: fmtNum(integ.invalid) },
      { label: "Ambiguës", value: integ.ambiguous || 0,
        display: fmtNum(integ.ambiguous) },
    ], "blue");
  $("visual-engines").innerHTML = hbars(
    (v.engines || []).slice(0, 14).map((x) => ({ label: x.label,
      value: x.events, display: fmtNum(x.events) })), "violet") +
    '<button type="button" class="btn btn-ghost" id="pf-goto-engines">Toutes les pages moteurs →</button>';
  $("pf-goto-engines").addEventListener("click", () => pfShowPage("moteurs"));
  const group = (title, items) => "<h3>" + esc(title) + "</h3>" + hbars(
    (items || []).map((x) => ({ label: x.label, value: x.count,
      display: fmtNum(x.count) })), "amber");
  $("visual-states").innerHTML =
    group("États de vie (déclarés au registre)", v.states) +
    group("Modèles", v.models) + group("Horloges", v.clocks);
  const flux = v.flux || [];
  $("visual-flux").innerHTML = flux.map((f) => fluxRow(f, false)).join("") ||
    emptyState("Aucun événement journalisé.");
  pf.fluxKeys = new Set(flux.map((f) =>
    f.instance_id + ":" + f.revision + ":" + f.hash));
  wireFlux($("visual-flux"));
  const r = v.results || {};
  $("visual-results").innerHTML =
    '<p class="hint">Source : ' + esc(r.source || "") + ".</p>" +
    [r.separation_h1h2h3, r.phase_e, r.calibration, r.integrite,
     r.reparations_019].filter(Boolean).map(resultCard).join("");
  pfFillSelect("pf-blocks-cohort", v.cohorts || []);
  pfFillSelect("pf-blocks-state", v.states || []);
  pfFillSelect("pf-blocks-model", v.models || []);
  pfFillSelect("pf-blocks-integrity", v.integrity || []);
  pfFillSelect("pf-events-type", v.event_types || []);
  pfFillSelect("pf-events-engine", (v.engines || []).map((x) =>
    ({ label: x.label, count: x.events })));
}
async function pfLoadSeries() {
  const gran = $("pf-series-gran").value;
  pf.series = await api("/api/visual/series?granularity=" +
    encodeURIComponent(gran));
  pfRenderSeries();
}
function pfRenderSeries() {
  if (!pf.series) return;
  let points = pf.series.points || [];
  const period = $("pf-series-period").value;
  if (period !== "all") points = points.slice(-Number(period));
  $("pf-series-chart").innerHTML = seriesChart(
    points, $("pf-series-type").value, $("pf-series-scale").value);
  $("pf-series-note").textContent = pf.series.note || "";
  $("pf-stacked").innerHTML = pfStackedChart(pf.series);
  const lat = pf.series.latency_llm;
  $("pf-latency").innerHTML = lat
    ? "<h3>Latences LLM journalisées</h3>" + kvHtml([
        ["Appels mesurés", fmtNum(lat.n)],
        ["Moyenne / médiane", fmtNum(lat.moyenne_s, 1) + " s / " +
          fmtNum(lat.mediane_s, 1) + " s"],
        ["p95 / max", fmtNum(lat.p95_s, 1) + " s / " +
          fmtNum(lat.max_s, 1) + " s"],
      ]) + Object.entries(pf.series.latency_by_model || {}).map(
        ([model, s]) => s ? '<p class="hint">' + esc(model) + " : n=" +
          fmtNum(s.n) + ", médiane " + fmtNum(s.mediane_s, 1) +
          " s</p>" : "").join("")
    : emptyState("Latence LLM non mesurée dans les journaux.");
}
async function pfLoadBlocks() {
  const size = Number($("pf-blocks-size").value);
  const params = new URLSearchParams({
    q: $("pf-blocks-q").value, cohort: $("pf-blocks-cohort").value,
    state: $("pf-blocks-state").value, model: $("pf-blocks-model").value,
    integrity: $("pf-blocks-integrity").value,
    sort: $("pf-blocks-sort").value,
    offset: String(pf.blocksOffset), limit: String(size),
  });
  const page = await api("/api/visual/blocks?" + params);
  const compact = $("pf-blocks-density").value === "compact";
  $("visual-blocks").innerHTML = page.items.map((b) =>
    blockCard(b, compact)).join("") ||
    emptyState("Aucun bloc ne correspond aux filtres.");
  wireBlocks($("visual-blocks"));
  $("visual-blocks-note").textContent = fmtNum(page.total) +
    " bloc(s) après filtres, sur " +
    fmtNum(pf.overview ? pf.overview.totals.instances : page.total) +
    " instances. Hauteur = événements propres journalisés.";
  $("pf-blocks-page").textContent = "page " +
    (Math.floor(page.offset / size) + 1) + " / " +
    Math.max(1, Math.ceil(page.total / size));
  $("pf-blocks-prev").disabled = page.offset <= 0;
  $("pf-blocks-next").disabled = page.offset + size >= page.total;
}
async function pfLoadEvents() {
  const size = Number($("pf-events-size").value);
  const params = new URLSearchParams({
    q: $("pf-events-q").value, type: $("pf-events-type").value,
    engine: $("pf-events-engine").value, sort: $("pf-events-sort").value,
    offset: String(pf.eventsOffset), limit: String(size),
  });
  const page = await api("/api/visual/events?" + params);
  $("pf-events").innerHTML = page.items.map((f) => fluxRow(f, false)).join("") ||
    emptyState("Aucun événement ne correspond aux filtres.");
  wireFlux($("pf-events"));
  $("pf-events-note").textContent = fmtNum(page.total) +
    " événement(s) après filtres. " + (page.note || "");
  $("pf-events-page").textContent = "page " +
    (Math.floor(page.offset / size) + 1) + " / " +
    Math.max(1, Math.ceil(page.total / size));
  $("pf-events-prev").disabled = page.offset <= 0;
  $("pf-events-next").disabled = page.offset + size >= page.total;
}
async function pfLoadEngines() {
  const data = await api("/api/visual/engines");
  $("pf-engines").innerHTML = data.engines.map((e) =>
    '<button type="button" class="pf-row-btn" data-engine="' +
    esc(e.name) + '"><span><strong>' + esc(e.name) + "</strong><br>" +
    '<span class="hint">' + esc(e.module) + " · " + esc(e.role) +
    '</span></span><span class="pf-row-meta">' + fmtNum(e.events) +
    " événements · " + fmtNum(e.instances_touchees) +
    " instances</span></button>").join("");
  document.querySelectorAll("[data-engine]").forEach((btn) =>
    btn.addEventListener("click", () => pfEngineDetail(btn.dataset.engine)));
}
async function pfEngineDetail(name) {
  const e = await api("/api/visual/engine?name=" + encodeURIComponent(name));
  const card = $("pf-engine-detail-card");
  card.hidden = false;
  $("pf-engine-detail").innerHTML = "<h2>" + esc(e.name) + "</h2>" +
    kvHtml([
      ["Module", '<span class="mono">' + esc(e.module) + "</span>"],
      ["Rôle", esc(e.role)],
      ["Usage réel vs démo (déclaré)", esc(e.usage)],
      ["Mesure", esc(e.mesure)],
      ["Événements journalisés", fmtNum(e.events)],
      ["Instances touchées", fmtNum(e.instances_touchees)],
    ]) + "<h3>Types d'événements</h3>" + hbars(
      (e.types || []).map((x) => ({ label: x.label, value: x.count,
        display: fmtNum(x.count) })), "violet") +
    "<h3>Activité par jour (horloge des instances)</h3>" +
    seriesChart((e.serie_jours || []).map((p) =>
      ({ date: p.date, count: p.count })), "barres", "lineaire") +
    "<h3>Derniers événements</h3>" +
    (e.evenements_recents || []).map((f) => fluxRow(f, false)).join("");
  wireFlux($("pf-engine-detail"));
  card.scrollIntoView({ behavior: "smooth", block: "start" });
}
async function pfLoadCohorts() {
  const data = await api("/api/visual/cohorts");
  $("pf-cohorts").innerHTML = data.cohorts.map((co) =>
    '<button type="button" class="pf-row-btn" data-cohort="' +
    esc(co.label) + '"><span><strong>' + esc(co.label) + "</strong><br>" +
    '<span class="hint">hauteur max ' + fmtNum(co.hauteur_max) +
    " · intégrité " + esc(JSON.stringify(co.integrity)) +
    '</span></span><span class="pf-row-meta">' + fmtNum(co.instances) +
    " instances · " + fmtNum(co.events) + " événements</span></button>"
  ).join("");
  document.querySelectorAll("[data-cohort]").forEach((btn) =>
    btn.addEventListener("click", () => pfCohortDetail(btn.dataset.cohort)));
}
async function pfCohortDetail(name) {
  const co = await api("/api/visual/cohorts?name=" + encodeURIComponent(name));
  const card = $("pf-cohort-detail-card");
  card.hidden = false;
  $("pf-cohort-detail").innerHTML = "<h2>" + esc(co.label) + "</h2>" +
    kvHtml([
      ["Instances", fmtNum(co.instances)],
      ["Événements", fmtNum(co.events)],
      ["Intégrité", esc(JSON.stringify(co.integrity || {}))],
      ["Modèles", esc(JSON.stringify(co.models || {}))],
      ["États", esc(JSON.stringify(co.states || {}))],
    ]) + "<h3>Types d'événements</h3>" + hbars(
      (co.types || []).map((x) => ({ label: x.label, value: x.count,
        display: fmtNum(x.count) }))) +
    "<h3>Blocs de la cohorte</h3><div class=\"block-grid\">" +
    (co.blocks || []).map((b) => blockCard(b, true)).join("") + "</div>" +
    "<h3>Derniers événements</h3>" +
    (co.evenements_recents || []).map((f) => fluxRow(f, false)).join("");
  wireBlocks($("pf-cohort-detail"));
  wireFlux($("pf-cohort-detail"));
  card.scrollIntoView({ behavior: "smooth", block: "start" });
}
async function pfLoadSondes() {
  const [v, c] = await Promise.all([
    Promise.resolve(pf.overview || api("/api/visual/overview")),
    api("/api/causal/overview").catch(() => null),
  ]);
  const causal = v.causal || {};
  const validity = causal.validite_par_statut || {};
  const cal = (v.results || {}).calibration || {};
  $("pf-sondes").innerHTML =
    '<div class="kpi-grid">' + [
      ["Définitions de sondes", fmtNum(causal.definitions_sondes)],
      ["Sondes exécutées", fmtNum(causal.sondes_executees)],
      ["Profils de référence", fmtNum(causal.profils)],
      ["Fiches", fmtNum(causal.cartes)],
      ["Niveau accordé", fmtNum((causal.decisions_niveau || {}).accorde)],
      ["Refus journalisés", fmtNum((causal.decisions_niveau || {}).refuse)],
      ["Instruments validés", fmtNum(validity.valide || 0)],
      ["Bornés provisoires", fmtNum(causal.validite_provisoires)],
    ].map(([label, value]) =>
      '<div class="kpi"><span class="kpi-label">' + esc(label) +
      '</span><span class="kpi-value">' + esc(value) + "</span></div>"
    ).join("") + "</div>" +
    gauge("Sondes validées", validity.valide || 0,
      causal.validite_entrees || 0,
      "Aucune sonde validée : non_observe est réservé aux instruments validés ; concordance ≠ stabilité.") +
    "<h3>Conclusions des fiches</h3>" + hbars(
      Object.entries(causal.conclusions || {}).map(([label, count]) =>
        ({ label, value: count, display: fmtNum(count) })), "blue") +
    (c ? '<p class="hint">Causal Trace ' + esc(c.version || "") +
      " · hypothèses signées " + fmtNum(c.hypotheses_signed) +
      " · validations " + fmtNum(c.validations) +
      " · origine inconnue " + fmtNum(c.origin_unknown) + ".</p>" : "") +
    resultCard(cal);
}
async function pfLoadAnomalies() {
  const data = await api("/api/visual/anomalies");
  const declared = (data.declarees.anomalies || []).map((a) =>
    '<article class="result-card"><h3>' + esc(a.id) + "</h3>" +
    '<p class="oiu"><b>Statut :</b> ' + esc(a.statut) + "</p>" +
    '<p class="oiu">' + esc(a.resume) + "</p>" +
    '<p class="oiu"><b>Traitement :</b> ' + esc(a.traitement) + "</p>" +
    '<p class="hint">Référence : ' + esc(a.reference || "") + "</p></article>"
  ).join("");
  const counted = Object.entries(data.comptees || {}).map(([label, blocks]) =>
    "<h3>" + esc(label) + " — " + fmtNum(blocks.length) + "</h3>" +
    (blocks.length
      ? '<div class="block-grid">' +
        blocks.slice(0, 60).map((b) => blockCard(b, true)).join("") +
        "</div>" + (blocks.length > 60
          ? '<p class="hint">60 premiers affichés ; filtre intégrité dans Blocs pour les ' +
            fmtNum(blocks.length) + ".</p>" : "")
      : emptyState("Aucune instance dans cette catégorie."))
  ).join("");
  $("pf-anomalies").innerHTML = '<p class="hint">' + esc(data.note) +
    "</p><h3>Déclarées au registre d'anomalies</h3>" + declared + counted;
  wireBlocks($("pf-anomalies"));
}
async function pfSearch() {
  const q = $("pf-search").value.trim();
  if (!q) { $("pf-search-results").innerHTML = ""; return; }
  const data = await api("/api/visual/search?q=" + encodeURIComponent(q));
  $("pf-search-results").innerHTML =
    "<h3>Résultats pour « " + esc(q) + " »</h3>" +
    (data.blocks.length ? '<div class="block-grid">' +
      data.blocks.map((b) => blockCard(b, true)).join("") + "</div>" : "") +
    (data.engines.length ? data.engines.map((e) =>
      '<button type="button" class="pf-row-btn" data-engine="' +
      esc(e.name) + '"><span><strong>' + esc(e.name) + "</strong> " +
      '<span class="hint">' + esc(e.module) + '</span></span>' +
      '<span class="pf-row-meta">' + fmtNum(e.events) +
      " événements</span></button>").join("") : "") +
    (data.cohorts.length ? '<p class="hint">Cohortes : ' +
      data.cohorts.map((co) => esc(co.label)).join(" · ") + "</p>" : "") +
    (data.events.length ? data.events.map((f) => fluxRow(f, false)).join("")
      : "") +
    (!data.blocks.length && !data.events.length && !data.engines.length &&
     !data.cohorts.length
      ? emptyState("Aucun résultat réel pour cette recherche.") : "");
  wireBlocks($("pf-search-results"));
  wireFlux($("pf-search-results"));
  document.querySelectorAll("#pf-search-results [data-engine]").forEach(
    (btn) => btn.addEventListener("click", () => {
      pfShowPage("moteurs"); pfEngineDetail(btn.dataset.engine);
    }));
}

function pfSetLive(state, text) {
  const el = $("pf-live");
  if (!el) return;
  el.className = "pf-live " + state;
  $("pf-live-text").textContent = text;
}
function pfScheduleRefresh() {
  if (pf.refreshTimer) return;
  pf.refreshTimer = setTimeout(async () => {
    pf.refreshTimer = null;
    try {
      const v = await api("/api/visual/overview");
      pf.overview = v;
      pfRenderAccueil(v, pf.causal);
      if (pf.page !== "accueil") pfShowPage(pf.page);
      pfLoadSeries().catch(() => {});
    } catch (e) { /* le flux signalera la reconnexion */ }
  }, 600);
}
function pfConnectStream() {
  if (!window.EventSource || pf.stream) return;
  const stream = new EventSource("/api/visual/stream");
  pf.stream = stream;
  stream.addEventListener("hello", (ev) => {
    pfSetLive("is-live", "flux vivant · SSE connecté");
    const data = JSON.parse(ev.data);
    if (!pf.initialTotals && data.totals) pf.initialTotals = data.totals;
  });
  stream.addEventListener("heartbeat", () =>
    pfSetLive("is-live", "flux vivant · SSE connecté"));
  stream.addEventListener("update", (ev) => {
    const data = JSON.parse(ev.data);
    pfSetLive("is-live", "flux vivant · " +
      (data.nouveaux_evenements || []).length + " nouvel événement");
    pf.incoming.push({ label: new Date().toLocaleTimeString("fr-FR"),
      count: (data.nouveaux_evenements || []).length });
    if (pf.incoming.length > 60) pf.incoming.shift();
    const incEl = $("pf-incoming"); if (incEl) incEl.innerHTML = pfIncomingChart();
    pf.freshInstances = new Set((data.nouveaux_evenements || []).map((f) => f.instance_id));
    const fluxEl = $("visual-flux");
    (data.nouveaux_evenements || []).slice().reverse().forEach((f) => {
      const key = f.instance_id + ":" + f.revision + ":" + f.hash;
      if (pf.fluxKeys.has(key)) return;
      pf.fluxKeys.add(key);
      fluxEl.insertAdjacentHTML("afterbegin", fluxRow(f, true));
    });
    while (fluxEl.children.length > 60) fluxEl.lastChild.remove();
    wireFlux(fluxEl);
    pfScheduleRefresh();
  });
  stream.onerror = () => {
    pfSetLive("is-wait", "flux interrompu · reconnexion automatique…");
  };
}
function pfWire() {
  if (pf.wired) return;
  pf.wired = true;
  document.querySelectorAll(".pf-nav-btn").forEach((btn) =>
    btn.addEventListener("click", () => pfShowPage(btn.dataset.pfPage)));
  $("pf-search-btn").addEventListener("click", () =>
    pfSearch().catch((e) => setStatus(e.message, true)));
  $("pf-search").addEventListener("keydown", (ev) => {
    if (ev.key === "Enter") pfSearch().catch((e) => setStatus(e.message, true));
  });
  ["pf-series-gran"].forEach((id) =>
    $(id).addEventListener("change", () => pfLoadSeries()));
  ["pf-series-period", "pf-series-type", "pf-series-scale"].forEach((id) =>
    $(id).addEventListener("change", pfRenderSeries));
  const blockFilters = ["pf-blocks-q", "pf-blocks-cohort", "pf-blocks-state",
    "pf-blocks-model", "pf-blocks-integrity", "pf-blocks-sort",
    "pf-blocks-density", "pf-blocks-size"];
  blockFilters.forEach((id) => $(id).addEventListener("change", () => {
    pf.blocksOffset = 0; pfLoadBlocks();
  }));
  $("pf-blocks-q").addEventListener("input", () => {
    pf.blocksOffset = 0; pfLoadBlocks();
  });
  $("pf-blocks-prev").addEventListener("click", () => {
    pf.blocksOffset = Math.max(0, pf.blocksOffset -
      Number($("pf-blocks-size").value)); pfLoadBlocks();
  });
  $("pf-blocks-next").addEventListener("click", () => {
    pf.blocksOffset += Number($("pf-blocks-size").value); pfLoadBlocks();
  });
  const eventFilters = ["pf-events-type", "pf-events-engine",
    "pf-events-sort", "pf-events-size"];
  eventFilters.forEach((id) => $(id).addEventListener("change", () => {
    pf.eventsOffset = 0; pfLoadEvents();
  }));
  $("pf-events-q").addEventListener("input", () => {
    pf.eventsOffset = 0; pfLoadEvents();
  });
  $("pf-events-prev").addEventListener("click", () => {
    pf.eventsOffset = Math.max(0, pf.eventsOffset -
      Number($("pf-events-size").value)); pfLoadEvents();
  });
  $("pf-events-next").addEventListener("click", () => {
    pf.eventsOffset += Number($("pf-events-size").value); pfLoadEvents();
  });
}
async function loadVisual(silent) {
  const now = Date.now();
  if (silent && now - lastVisualAt < 15000) return;
  lastVisualAt = now;
  pfWire();
  pfConnectStream();
  try {
    const [v, c] = await Promise.all([
      api("/api/visual/overview"),
      api("/api/causal/overview").catch(() => null),
    ]);
    pf.overview = v;
    pf.causal = c;
    if (!pf.initialTotals) pf.initialTotals = v.totals;
    pfRenderAccueil(v, c);
    await pfLoadSeries();
  } catch (e) {
    if (!silent) setStatus("Plateforme indisponible : " + e.message, true);
  }
}
