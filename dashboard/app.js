// KepalaAir ranger dashboard. Vanilla JS + Chart.js, no build step.
"use strict";

const SITE = new URLSearchParams(location.search).get("site") || "demo01";
const WINDOW_MS = 5 * 60 * 1000;
const $ = (id) => document.getElementById(id);
let me = { user: null, csrf: null };
let live = null;
let chart = null;
let detailChart = null;

// ------------------------------------------------------------------ helpers
const fmtTime = (iso) => (iso ? new Date(iso).toLocaleTimeString() : "–");
const fmtDateTime = (iso) => (iso ? new Date(iso).toLocaleString() : "–");
const ms = (v) => (v === null || v === undefined ? "–" : `${(v / 1000).toFixed(1)} s`);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

async function api(path, opts = {}) {
  const headers = { "Content-Type": "application/json", ...(opts.headers || {}) };
  if (opts.method === "POST" && me.csrf) headers["X-CSRF-Token"] = me.csrf;
  const r = await fetch(path, { credentials: "same-origin", ...opts, headers });
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(body.detail || body.error || `HTTP ${r.status}`);
  return body;
}

// ------------------------------------------------------------------ auth
async function refreshMe() {
  me = await api("/api/me");
  $("user").textContent = me.user ? `👤 ${me.name || me.user}` : "";
  $("btnLogin").classList.toggle("hidden", !!me.user);
  $("btnLogout").classList.toggle("hidden", !me.user);
  render();
}

$("btnLogin").onclick = () => { $("loginErr").textContent = ""; $("loginDlg").showModal(); };
$("btnLogout").onclick = async () => { await api("/api/logout", { method: "POST" }); await refreshMe(); };
$("loginForm").addEventListener("submit", async (ev) => {
  if (ev.submitter && ev.submitter.value === "cancel") return;
  ev.preventDefault();
  const f = new FormData(ev.target);
  try {
    await api("/api/login", { method: "POST", body: JSON.stringify({ username: f.get("username"), password: f.get("password") }) });
    $("loginDlg").close();
    ev.target.reset();
    await refreshMe();
  } catch (e) { $("loginErr").textContent = e.message; }
});

// ------------------------------------------------------------------ ranger actions
$("btnAck").onclick = async () => {
  const id = live?.alert?.event_id;
  if (!id) return;
  try { await api(`/api/alerts/${encodeURIComponent(id)}/ack`, { method: "POST" }); }
  catch (e) { alert(`Acknowledge failed: ${e.message}`); }
};
$("btnClear").onclick = async () => {
  const a = live?.alert || {};
  const id = a.event_id || "watch";
  const msg = a.hazard === "EVACUATE"
    ? "Confirm ALL-CLEAR?\n\nOnly do this after the picnic area has been checked and everyone is out of the water. The siren and flag will stop."
    : "Clear the WATCH state?";
  if (!confirm(msg)) return;
  try { await api(`/api/alerts/${encodeURIComponent(id)}/clear`, { method: "POST" }); }
  catch (e) { alert(`ALL-CLEAR refused: ${e.message}`); }
};
$("btnTest").onclick = async () => {
  if (!confirm("Run a 3-second siren/LED/flag self-test at the picnic area?")) return;
  try { await api(`/api/sites/${SITE}/test`, { method: "POST" }); }
  catch (e) { alert(`Test refused: ${e.message}`); }
};

// ------------------------------------------------------------------ rendering
function render() {
  if (!live) return;
  const a = live.alert || {};
  const hazard = a.hazard || "UNKNOWN";
  const upOnline = !!a.up_online, downOnline = !!a.down_online;
  const offline = !upOnline || !downOnline;
  const evac = hazard === "EVACUATE";

  // banner: hazard wins; offline without evacuation is grey, never green
  let cls = "banner-grey", label = hazard;
  if (evac) { cls = "banner-red"; }
  else if (offline) { cls = "banner-grey"; label = "OFFLINE"; }
  else if (hazard === "WATCH") { cls = "banner-yellow"; }
  else if (hazard === "NORMAL") { cls = "banner-green"; }
  $("banner").className = `banner ${cls}`;
  $("hazard").textContent = label;
  $("reason").textContent = a.reason || "";
  $("since").textContent = a.ts_issued ? `since ${new Date(a.ts_issued).toLocaleTimeString()} · alert v${a.version}` : "";
  $("offlineNote").classList.toggle("hidden", !offline);
  if (offline) {
    const who = [!upOnline && "upstream", !downOnline && "downstream"].filter(Boolean).join(" + ");
    $("offlineNote").textContent = `⚠ ${who.toUpperCase()} OFFLINE – monitoring lost. Do not treat silence as safe.` + (evac ? " Evacuation stays active." : "");
  }

  const ack = a.ack;
  $("ackBadge").classList.toggle("hidden", !evac);
  $("ackBadge").className = `pill ${ack === "ACKNOWLEDGED" ? "pill-blue" : "pill-grey"}` + (evac ? "" : " hidden");
  $("ackBadge").textContent = ack === "ACKNOWLEDGED" ? `ACK by ${a.acked_by}` : "awaiting ranger";
  const loggedIn = !!me.user;
  $("btnAck").classList.toggle("hidden", !(loggedIn && evac && ack !== "ACKNOWLEDGED"));
  $("btnClear").classList.toggle("hidden", !(loggedIn && (evac || hazard === "WATCH")));
  $("btnTest").classList.toggle("hidden", !(loggedIn && !evac));
  const blockers = evac ? (live.clear_blockers || []) : [];
  $("btnClear").disabled = blockers.length > 0;
  $("blockers").classList.toggle("hidden", !(loggedIn && blockers.length));
  $("blockers").textContent = `ALL-CLEAR not allowed yet: ${blockers.join(" · ")}`;

  // tiles
  const up = live.last_up || {};
  $("tLevel").textContent = up.level_cm !== undefined ? `${Number(up.level_cm).toFixed(1)} cm` : "–";
  $("tBaseline").textContent = live.baseline_cm != null ? `baseline ${Number(live.baseline_cm).toFixed(1)} cm` : "";
  $("tRise").textContent = up.rise_cms !== undefined ? `${Number(up.rise_cms).toFixed(2)} cm/s` : "–";
  $("tRain").textContent = up.rain_pct !== undefined ? (up.rain_pct > 40 ? "RAIN" : "dry") : "–";
  $("tRainSub").textContent = up.rain_pct !== undefined ? `wetness ${up.rain_pct}%` : "";

  // nodes
  $("nodes").innerHTML = ["upstream", "downstream"].map((n) => {
    const h = (live.health || {})[n] || {};
    const on = n === "upstream" ? upOnline : downOnline;
    const age = h.last_seen ? Math.round((live.server_time - Date.parse(h.last_seen)) / 1000) : null;
    return `<div class="node">
      <div class="node-head"><span>${n === "upstream" ? "⛰ Upstream sensor" : "⛱ Picnic-area warning"}</span>
        <span class="pill ${on ? "pill-green" : "pill-red"}">${on ? "ONLINE" : "OFFLINE"}</span></div>
      <dl>
        <dt>last seen</dt><dd>${age === null ? "never" : `${Math.max(0, age)} s ago`}</dd>
        <dt>Wi-Fi</dt><dd>${h.rssi !== undefined ? `${h.rssi} dBm` : "–"}</dd>
        ${n === "upstream" ? `<dt>battery</dt><dd>${h.batt_v ? `${Number(h.batt_v).toFixed(2)} V` : "–"}</dd>
        <dt>buffered</dt><dd>${h.queued ?? "–"}</dd><dt>sensor</dt><dd>${h.sensor_fault ? `⚠ ${esc(h.sensor_fault)}` : "ok"}</dd>`
        : `<dt>WL3 probe</dt><dd>${h.wl3_cm !== undefined ? `${Number(h.wl3_cm).toFixed(1)} cm` : "–"}</dd>`}
      </dl></div>`;
  }).join("");
}

// ------------------------------------------------------------------ live chart
function makeChart(canvas, extra = {}) {
  if (!window.Chart) { console.warn("Chart.js not loaded: charts disabled, everything else still works"); return null; }
  return new Chart(canvas, {
    type: "line",
    data: { datasets: [
      { label: "level (cm)", data: [], borderColor: "#1f6fb2", backgroundColor: "rgba(31,111,178,.12)", fill: true, yAxisID: "y", pointRadius: 0, tension: 0.2 },
      { label: "rise rate (cm/s)", data: [], borderColor: "#c0392b", yAxisID: "y2", pointRadius: 0, borderWidth: 1.5 },
      ...(extra.datasets || []),
    ] },
    options: {
      animation: false, maintainAspectRatio: false, parsing: false, normalized: true,
      interaction: { mode: "nearest", axis: "x", intersect: false },
      scales: {
        x: { type: "linear", ticks: { callback: (v) => new Date(v).toLocaleTimeString(), maxTicksLimit: 6 } },
        y: { title: { display: true, text: "cm" }, min: 0, suggestedMax: 6 },
        y2: { position: "right", title: { display: true, text: "cm/s" }, grid: { drawOnChartArea: false }, suggestedMin: -0.5, suggestedMax: 2 },
      },
      plugins: { legend: { position: "bottom" }, tooltip: { callbacks: { title: (it) => new Date(it[0].parsed.x).toLocaleTimeString() } } },
    },
  });
}

function addPoints(rows) {
  if (!chart) return;
  const [lvl, rise] = chart.data.datasets;
  for (const r of rows) {
    if (r.node !== "upstream" || r.replay) continue;
    const x = Date.parse(r.ts);
    if (r.level_cm !== undefined) lvl.data.push({ x, y: r.level_cm });
    if (r.rise_cms !== undefined) rise.data.push({ x, y: r.rise_cms });
  }
  const cutoff = Date.now() - WINDOW_MS;
  for (const ds of chart.data.datasets) while (ds.data.length && ds.data[0].x < cutoff) ds.data.shift();
  chart.update("none");
  $("chartInfo").textContent = `${lvl.data.length} points`;
}

async function loadHistory() {
  if (!chart) return;
  const r = await api(`/api/sites/${SITE}/readings?node=upstream&minutes=5`);
  chart.data.datasets.forEach((d) => (d.data = []));
  addPoints(r.points.map((p) => ({ ...p, node: "upstream" })));
}

// ------------------------------------------------------------------ incidents
async function loadIncidents() {
  const { incidents } = await api(`/api/sites/${SITE}/alerts?limit=20`);
  const lastWithLead = incidents.find((i) => i.lead_time_ms !== null && i.lead_time_ms !== undefined);
  $("tLead").textContent = lastWithLead ? ms(lastWithLead.lead_time_ms) : "–";
  $("tLat").textContent = lastWithLead?.latency_ms != null ? `alert latency ${lastWithLead.latency_ms} ms` : "";
  if (!incidents.length) return;
  $("incidents").innerHTML = incidents.map((i) => `<tr data-id="${esc(i._id)}">
      <td>${fmtDateTime(i.t_start)}</td><td>${esc(i.reason)}</td>
      <td>${i.latency_ms != null ? `${i.latency_ms} ms` : "–"}</td>
      <td class="lead ${i.lead_time_ms === 0 ? "zero" : ""}">${ms(i.lead_time_ms)}</td>
      <td>${i.peak_level_cm != null ? `${Number(i.peak_level_cm).toFixed(1)} cm` : "–"}</td>
      <td>${i.acked_by ? `${esc(i.acked_by)} · ${fmtTime(i.t_ack)}` : "–"}</td>
      <td>${i.cleared_by ? `${esc(i.cleared_by)} · ${fmtTime(i.t_clear)}` : (i.resolved ? "yes" : "<b>active</b>")}</td></tr>`).join("");
  document.querySelectorAll("#incidents tr[data-id]").forEach((tr) => (tr.onclick = () => openDetail(tr.dataset.id)));
}

async function openDetail(id) {
  const d = await api(`/api/alerts/${encodeURIComponent(id)}`);
  const i = d.incident;
  $("detailTitle").textContent = `Incident ${i._id}`;
  $("detailFacts").innerHTML = `
    <div>Lead time<b>${ms(i.lead_time_ms)}</b></div>
    <div>Alert latency<b>${i.latency_ms != null ? `${i.latency_ms} ms` : "–"}</b></div>
    <div>Peak level<b>${i.peak_level_cm != null ? `${Number(i.peak_level_cm).toFixed(1)} cm` : "–"}</b></div>
    <div>Ack time<b>${i.t_ack && i.t_issued ? ms(Date.parse(i.t_ack) - Date.parse(i.t_issued)) : "–"}</b></div>`;
  if (detailChart) detailChart.destroy();
  const marks = [["detected", i.t_detect, "#6c5ce7"], ["siren on", i.t_warning, "#c0392b"], ["arrived", i.t_arrival, "#1e8e4e"]]
    .filter((m) => m[1]).map(([label, t, color]) => ({ label, data: [{ x: Date.parse(t), y: 0 }, { x: Date.parse(t), y: 6 }],
      borderColor: color, borderDash: [6, 4], pointRadius: 0, yAxisID: "y", borderWidth: 2 }));
  const wl3 = { label: "picnic-area WL3 (cm)", data: d.downstream.filter((r) => r.wl3_cm !== undefined).map((r) => ({ x: Date.parse(r.ts), y: r.wl3_cm })),
    borderColor: "#e67e22", pointRadius: 2, yAxisID: "y" };
  detailChart = makeChart($("detailChart"), { datasets: [wl3, ...marks] });
  if (detailChart) {
  detailChart.data.datasets[0].data = d.upstream.filter((r) => !r.replay).map((r) => ({ x: Date.parse(r.ts), y: r.level_cm }));
  detailChart.data.datasets[1].data = d.upstream.filter((r) => !r.replay).map((r) => ({ x: Date.parse(r.ts), y: r.rise_cms }));
  detailChart.update();
  }
  $("detailDlg").showModal();
}

// ------------------------------------------------------------------ live stream (SSE)
function connect() {
  const es = new EventSource(`/api/stream?site=${SITE}`);
  es.onopen = () => { $("conn").className = "pill pill-green"; $("conn").textContent = "live"; };
  es.onerror = () => { $("conn").className = "pill pill-red"; $("conn").textContent = "reconnecting…"; };
  es.addEventListener("live", (ev) => {
    const prevVersion = live?.alert?.version;
    live = JSON.parse(ev.data);
    render();
    if (live.alert?.version !== prevVersion) loadIncidents().catch(console.error);
  });
  es.addEventListener("readings", (ev) => {
    const rows = JSON.parse(ev.data);
    addPoints(rows);
    const lastUp = rows.filter((r) => r.node === "upstream" && !r.replay).pop();
    if (lastUp && live) { live.last_up = lastUp; render(); }
  });
}

window.addEventListener("DOMContentLoaded", async () => {
  $("site").textContent = SITE;
  chart = makeChart($("chart"));
  await refreshMe().catch(console.error);
  await loadHistory().catch(console.error);
  await loadIncidents().catch(console.error);
  connect();
  setInterval(() => loadIncidents().catch(() => {}), 15000);
});
