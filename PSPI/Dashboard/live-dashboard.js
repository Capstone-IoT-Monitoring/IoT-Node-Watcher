// PSPI/Dashboard/live-dashboard.js
// Include on BOTH pages: <script src="./live-dashboard.js" defer></script>
// Local dev (VS Code / file://) talks to the API directly; on the EC2 server nginx proxies /api/ to it.
const IS_LOCAL = ["", "localhost", "127.0.0.1"].includes(location.hostname);
const API = IS_LOCAL ? "http://127.0.0.1:8002" : "/api";
// Demo mode: open device-trends.html?demo=1#living-room  -> polls every 3 s and charts the last 12 individual readings
const DEMO = new URLSearchParams(location.search).has("demo");
const POLL_MS = DEMO ? 3000 : 15000;
const $ = (s) => document.querySelector(s);
const fmt = (v, unit) => (v == null ? "—" : `${v} ${unit}`.trim());
const timeOf = (ts) => new Date(ts).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
const nice = (id) => id.replace(/-/g, " ").replace(/\b\w/g, (c) => c.toUpperCase()) + " Sensor";

/* ---------- Home Dashboard cards ---------- */
async function loadCards() {
  const grid = $(".dash-grid");
  if (!grid) return;
  try {
    const res = await fetch(`${API}/devices`);
    if (!res.ok) throw new Error(res.status);
    const devices = await res.json();
    if (!devices.length) { grid.innerHTML = '<p class="dash-notice info" style="display:block">No devices yet.</p>'; return; }
    grid.innerHTML = devices.map((d) => {
      const l = d.latest, off = d.status !== "online";
      const badge = { online: "Online", offline: "Offline", new: "New" }[d.status];
      return `<article class="dash-card">
        <div class="dash-card-head"><h2>${nice(d.device_id)}</h2><span class="dash-badge ${d.status}">${badge}</span></div>
        <div class="dash-metric">Temperature <strong>${off && !l ? "—" : fmt(l?.temperature, "°C")}</strong></div>
        <div class="dash-metric">Humidity <strong>${fmt(l?.humidity, "%")}</strong></div>
        <div class="dash-metric">Battery <strong>${fmt(l?.battery, "%")}</strong></div>
        <p class="dash-updated">${l ? "Last recorded " + timeOf(l.timestamp) : "No readings yet"}</p>
        <a class="dash-btn" href="./device-trends.html#${d.device_id}">View Trends</a>
      </article>`;
    }).join("");
  } catch (e) {
    grid.innerHTML = '<p class="dash-notice warn" style="display:block">Could not load readings. <button style="width:auto;padding:6px 14px;margin-left:8px" onclick="loadCards()">Retry</button></p>';  // flow 3.c
  }
}

/* ---------- Recent alerts (Alerts table) ---------- */
const esc = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

async function loadAlerts() {
  const box = $("#recent-alerts");
  if (!box) return;
  try {
    const res = await fetch(`${API}/alerts?limit=10`);
    if (!res.ok) throw new Error(await res.text());
    const alerts = await res.json();
    if (!alerts.length) { box.innerHTML = '<p class="dash-updated">No alerts raised.</p>'; return; }
    box.innerHTML = alerts.map((a) => `<div class="dash-alert-row">
        <strong>${esc(a.title || a.device_id)}</strong>
        ${a.severity ? `<span class="dash-sev ${esc(String(a.severity).toLowerCase())}">${esc(a.severity)}</span>` : ""}
        <span>${esc(a.device_id)} · ${esc(a.message)}</span>
        <span>Rule ${esc(a.rule_id)}${a.status ? " · " + esc(a.status) : ""}</span>
        <span class="dash-alert-time">${a.raised_at ? new Date(a.raised_at).toLocaleString() : ""}</span>
      </div>`).join("");
  } catch (e) {
    console.error("alerts:", e);
    box.innerHTML = '<p class="dash-notice warn" style="display:block">Could not load alerts. <button style="width:auto;padding:6px 14px;margin-left:8px" onclick="loadAlerts()">Retry</button></p>';
  }
}

/* ---------- Trends page ---------- */
function bucket(readings, metric, period) {
  // group readings into bars: hourly-ish 4h blocks for today, per day otherwise
  const key = (ts) => { const d = new Date(ts);
    return period === "today" ? `${String(Math.floor(d.getHours() / 4) * 4).padStart(2, "0")}h` : d.toLocaleDateString([], { month: "short", day: "numeric" }); };
  const m = new Map();
  readings.filter((r) => r[metric] != null).forEach((r) => { const k = key(r.timestamp); (m.get(k) || m.set(k, []).get(k)).push(r[metric]); });
  return [...m].map(([label, v]) => ({ label, value: +(v.reduce((a, b) => a + b, 0) / v.length).toFixed(1) }));
}

async function loadTrends() {
  const host = $(".charts");
  if (!host) return;
  const device = location.hash.slice(1) || "living-room";
  const metric = $("#measurement").value;
  const period = ($("input[name=period]:checked")?.id || "p-7d").slice(2); // today | 7d | 30d | custom
  const qs = new URLSearchParams({ period });
  if (period === "custom") {
    const start = $("#start-date").value, end = $("#end-date").value;
    if (start && end && end < start) { host.innerHTML = '<p class="dash-notice warn" style="display:block">End date must be on or after start date</p>'; return; }
    qs.set("start", start); qs.set("end", end);
  }
  try {
    const res = await fetch(`${API}/devices/${device}/readings?${qs}`);
    if (!res.ok) throw new Error(res.status);
    const { readings } = await res.json();
    if (!readings.length) { host.innerHTML = '<p class="dash-notice info" style="display:block">No readings for this period.</p>'; return; }   // 3.b
    const vals = readings.map((r) => r[metric]).filter((v) => v != null);
    if (vals.length < 2) { host.innerHTML = '<p class="dash-notice info" style="display:block">Not enough data yet to show a trend.</p>'; return; }  // 4.a
    const unit = metric === "temperature" ? "°C" : "%";
    const bars = DEMO
      ? readings.filter((r) => r[metric] != null).slice(-12).map((r) => ({ label: new Date(r.timestamp).toLocaleTimeString([], { minute: "2-digit", second: "2-digit" }), value: r[metric] }))
      : bucket(readings, metric, period), max = Math.max(...bars.map((b) => b.value));
    const avg = (vals.reduce((a, b) => a + b, 0) / vals.length).toFixed(1);
    host.innerHTML = `<section class="dash-chart live m-${metric}">
      <h2>${metric[0].toUpperCase() + metric.slice(1)}</h2>
      <div class="tiles">
        <div class="tile"><strong>${vals.at(-1)} ${unit}</strong><span>Latest</span></div>
        <div class="tile"><strong>${Math.min(...vals)} ${unit}</strong><span>Lowest</span></div>
        <div class="tile"><strong>${avg} ${unit}</strong><span>Average</span></div>
        <div class="tile"><strong>${Math.max(...vals)} ${unit}</strong><span>Highest</span></div>
      </div>
      <div class="chart">${bars.map((b, i) => `<div class="bar${i === bars.length - 1 ? " latest" : ""}" style="--h:${Math.round((b.value / max) * 90)}%" data-value="${b.value}"></div>`).join("")}</div>
      <div class="chart-labels">${bars.map((b) => `<span>${b.label}</span>`).join("")}</div>
    </section>`;
  } catch (e) {
    host.innerHTML = '<p class="dash-notice warn" style="display:block">Could not retrieve readings. <button style="width:auto;padding:6px 14px;margin-left:8px" onclick="loadTrends()">Retry</button></p>';
  }
}

window.addEventListener("DOMContentLoaded", () => {
  loadCards(); setInterval(loadCards, POLL_MS);
  loadAlerts(); setInterval(loadAlerts, POLL_MS);
  if ($(".charts")) {
    loadTrends(); setInterval(loadTrends, POLL_MS);
    ["#measurement", "input[name=period]", "#start-date", "#end-date"].forEach((s) =>
      document.querySelectorAll(s).forEach((el) => el.addEventListener("change", loadTrends)));
    window.addEventListener("hashchange", loadTrends);
  }
});