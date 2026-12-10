const IS_LOCAL = ["", "localhost", "127.0.0.1"].includes(location.hostname);
const API = IS_LOCAL ? "http://127.0.0.1:8002" : "/api";
const DEMO = new URLSearchParams(location.search).has("demo");
const POLL_MS = DEMO ? 3000 : 15000;
const $ = (s) => document.querySelector(s);
const fmt = (v, unit) => (v == null ? "—" : `${v} ${unit}`.trim());
const timeOf = (ts) => new Date(ts).toLocaleString([], { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
const nice = (id) => id.replace(/-/g, " ").replace(/\b\w/g, (c) => c.toUpperCase()) + " Sensor";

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
        <div class="dash-card-head"><h2>${esc(d.latest?.name) || nice(d.device_id)}</h2><span class="dash-badge ${d.status}">${badge}</span></div>
        <div class="dash-metric">Temperature <strong>${off && !l ? "—" : fmt(l?.temperature, "°C")}</strong></div>
        <div class="dash-metric">Humidity <strong>${fmt(l?.humidity, "%")}</strong></div>
        <div class="dash-metric">Battery <strong>${fmt(l?.battery, "%")}</strong></div>
        <p class="dash-updated">${l ? "Last recorded " + timeOf(l.timestamp) : "No readings yet"}</p>
        <a class="dash-btn" href="./device-trends.html#${d.device_id}">View Trends</a>
      </article>`;
    }).join("");
  } catch (e) {
    grid.innerHTML = '<p class="dash-notice warn" style="display:block">Could not load readings. <button style="width:auto;padding:6px 14px;margin-left:8px" onclick="loadCards()">Retry</button></p>';
  }
}

const esc = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

let devices = [];
const nameOf = (d) => esc(d.latest?.name || nice(d.device_id));
const currentDevice = () => {
  const h = decodeURIComponent(location.hash.slice(1));
  return devices.some((d) => d.device_id === h) ? h : devices[0]?.device_id || h;
};

function renderDeviceUI() {
  const chips = $(".dash-chips");
  if (!chips || !devices.length) return;
  if (!$("#live-chip-style")) {
    const st = document.createElement("style");
    st.id = "live-chip-style";
    st.textContent = ".dash-chips a.active{border-color:#2c6bc4;background:#2c6bc4;color:white}";
    document.head.append(st);
  }
  const cur = currentDevice();
  chips.innerHTML = devices.map((d) =>
    `<a href="#${encodeURIComponent(d.device_id)}" class="${d.device_id === cur ? "active" : ""}">${nameOf(d)}</a>`).join("");
  document.querySelectorAll(".dev, .dash-notices").forEach((el) => el.remove());
  const d = devices.find((x) => x.device_id === cur), l = d.latest;
  const badge = { online: "Online", offline: "Offline", new: "New" }[d.status];
  let card = $("#live-device");
  if (!card) {
    card = document.createElement("div");
    card.id = "live-device";
    card.className = "dash-card";
    $(".charts").before(card);
  }
  card.innerHTML = `<div class="dash-card-head"><h2>${nameOf(d)}</h2><span class="dash-badge ${d.status}">${badge}</span></div>
    <p class="dash-updated">${l ? "Last recorded " + timeOf(l.timestamp) : "No readings yet"}</p>
    ${d.status === "offline" && l ? `<p class="dash-updated">This device is offline. Trends show readings up to ${timeOf(l.timestamp)}.</p>` : ""}`;
}

async function loadDevices() {
  try {
    const res = await fetch(`${API}/devices`);
    if (!res.ok) throw new Error(res.status);
    devices = await res.json();
  } catch (e) { console.error("devices:", e); return; }
  renderDeviceUI();
}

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

function bucket(readings, metric, period) {
  const key = (ts) => { const d = new Date(ts);
    return period === "today" ? `${String(Math.floor(d.getHours() / 4) * 4).padStart(2, "0")}h` : d.toLocaleDateString([], { month: "short", day: "numeric" }); };
  const m = new Map();
  readings.filter((r) => r[metric] != null).forEach((r) => { const k = key(r.timestamp); (m.get(k) || m.set(k, []).get(k)).push(r[metric]); });
  return [...m].map(([label, v]) => ({ label, value: +(v.reduce((a, b) => a + b, 0) / v.length).toFixed(1) }));
}

async function loadTrends() {
  const host = $(".charts");
  if (!host) return;
  const device = currentDevice();
  const metric = $("#measurement").value;
  const period = ($("input[name=period]:checked")?.id || "p-7d").slice(2);
  const qs = new URLSearchParams({ period });
  if (period === "custom") {
    const start = $("#start-date").value, end = $("#end-date").value;
    if (start && end && end < start) { host.innerHTML = '<p class="dash-notice warn" style="display:block">End date must be on or after start date</p>'; return; }
    qs.set("start", start); qs.set("end", end);
  }
  try {
    const res = await fetch(`${API}/devices/${encodeURIComponent(device)}/readings?${qs}`);
    if (!res.ok) throw new Error(res.status);
    const { readings } = await res.json();
    if (!readings.length) { host.innerHTML = '<p class="dash-notice info" style="display:block">No readings for this period.</p>'; return; }
    const vals = readings.map((r) => r[metric]).filter((v) => v != null);
    if (vals.length < 2) { host.innerHTML = '<p class="dash-notice info" style="display:block">Not enough data yet to show a trend.</p>'; return; }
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
    loadDevices().then(loadTrends);
    setInterval(loadDevices, POLL_MS); setInterval(loadTrends, POLL_MS);
    ["#measurement", "input[name=period]", "#start-date", "#end-date"].forEach((s) =>
      document.querySelectorAll(s).forEach((el) => el.addEventListener("change", loadTrends)));
    window.addEventListener("hashchange", () => { renderDeviceUI(); loadTrends(); });
  }
});