/* ─────────────────────────────────────────────────────────────────────────── *
 *  CrowdSafe — Dashboard JS   (pure REST polling, no WebSocket)
 * ─────────────────────────────────────────────────────────────────────────── */

'use strict';

// ── Zone / gate definitions ───────────────────────────────────────────────────
const ZONE_DEFS = {
  A: { bounds: [[200,   0], [300, 100]], center: [250,  50] },
  B: { bounds: [[200, 100], [300, 200]], center: [250, 150] },
  C: { bounds: [[200, 200], [300, 300]], center: [250, 250] },
  D: { bounds: [[200, 300], [300, 400]], center: [250, 350] },
  E: { bounds: [[100,   0], [200, 100]], center: [150,  50] },
  F: { bounds: [[100, 100], [200, 200]], center: [150, 150] },
  G: { bounds: [[100, 200], [200, 300]], center: [150, 250] },
  H: { bounds: [[100, 300], [200, 400]], center: [150, 350] },
  I: { bounds: [[  0,   0], [100, 100]], center: [ 50,  50] },
  J: { bounds: [[  0, 100], [100, 200]], center: [ 50, 150] },
  K: { bounds: [[  0, 200], [100, 300]], center: [ 50, 250] },
  L: { bounds: [[  0, 300], [100, 400]], center: [ 50, 350] },
};

const GATES = [
  { name: 'Gate 1', pos: [308, 200] },
  { name: 'Gate 2', pos: [150, 408] },
  { name: 'Gate 3', pos: [ -8, 200] },
  { name: 'Gate 4', pos: [150,  -8] },
];

const BOUNDS = [[0, 0], [300, 400]];

// ── Globals ───────────────────────────────────────────────────────────────────
let map, heatLayer, riskChart;
const zonePolygons = {};
let lastAlertId    = 0;
let alertCount     = 0;

// ── Risk helpers ──────────────────────────────────────────────────────────────
function riskColor(r) {
  if (r >= 85) return '#f44336';
  if (r >= 70) return '#ff5722';
  if (r >= 55) return '#ffc107';
  if (r >= 25) return '#22c55e';
  return 'rgba(0,200,255,0.5)';
}
function riskClass(r) {
  if (r >= 85) return 'critical';
  if (r >= 70) return 'high';
  if (r >= 55) return 'medium';
  return 'ok';
}

// ── Leaflet map init ──────────────────────────────────────────────────────────
function initMap() {
  const el = document.getElementById('venue-map');
  if (!el || el.offsetWidth === 0) {
    // Container not ready yet — retry
    setTimeout(initMap, 100);
    return;
  }

  map = L.map('venue-map', {
    crs: L.CRS.Simple,
    minZoom: -3,
    maxZoom:  3,
    zoomControl: true,
    attributionControl: false,
  });

  map.fitBounds(BOUNDS, { padding: [20, 20] });

  // Venue outline
  L.rectangle(BOUNDS, { color: 'rgba(0,200,255,0.3)', weight: 2, fill: false }).addTo(map);

  // Zone rectangles + labels
  for (const [name, def] of Object.entries(ZONE_DEFS)) {
    const rect = L.rectangle(def.bounds, {
      color:       'rgba(0,200,255,0.4)',
      weight:       1.5,
      fillColor:   'rgba(0,200,255,0.06)',
      fillOpacity:  1,
    }).addTo(map);
    zonePolygons[name] = rect;

    const icon = L.divIcon({
      html: `<div class="zone-label" id="zlabel-${name}">
               <span class="zone-name">Zone ${name}</span>
               <span class="zone-risk" id="zrisk-${name}">—</span>
               <span class="zone-count" id="zcount-${name}">— people</span>
             </div>`,
      className:  '',
      iconSize:   [90, 58],
      iconAnchor: [45, 29],
    });
    L.marker(def.center, { icon, interactive: false }).addTo(map);
  }

  // Gate markers
  for (const g of GATES) {
    const gi = L.divIcon({
      html:       `<div class="gate-marker">🚪 ${g.name}</div>`,
      className:  '',
      iconSize:   [82, 24],
      iconAnchor: [41, 12],
    });
    L.marker(g.pos, { icon: gi, interactive: false }).addTo(map);
  }

  // Heatmap
  heatLayer = L.heatLayer([], {
    radius: 75, blur: 60, maxZoom: 2, max: 1.0,
    gradient: {
      0.0: '#001a33', 0.30: '#0044aa', 0.55: '#00c8ff',
      0.70: '#ffc107', 0.85: '#ff5722', 1.0: '#f44336',
    },
  }).addTo(map);

  // Re-measure after layout settles
  setTimeout(() => { map.invalidateSize(); map.fitBounds(BOUNDS, { padding: [20, 20] }); }, 250);
  setTimeout(() => map.invalidateSize(), 700);
  window.addEventListener('resize', () => map.invalidateSize());
}

// ── Map updater ───────────────────────────────────────────────────────────────
function updateMap(zones) {
  if (!map || !heatLayer) return;

  const heatPts   = [];
  let total = 0, maxRisk = 0, maxZone = '—', sumDensity = 0;

  for (const z of zones) {
    const { zone: name, risk, count, density, mode, scenario } = z;
    total      += count;
    sumDensity += density;
    if (risk > maxRisk) { maxRisk = risk; maxZone = name; }

    const color  = riskColor(risk);
    const fillOp = 0.08 + (risk / 100) * 0.62;

    if (zonePolygons[name]) {
      zonePolygons[name].setStyle({
        fillColor: color, fillOpacity: fillOp,
        color: risk > 50 ? color : 'rgba(0,200,255,0.4)',
        weight: risk > 50 ? 2 : 1.5,
      });
    }

    const rEl = document.getElementById(`zrisk-${name}`);
    const cEl = document.getElementById(`zcount-${name}`);
    const lEl = document.getElementById(`zlabel-${name}`);
    if (rEl) { rEl.textContent = `${risk}%`; rEl.style.color = color; }
    if (cEl)   cEl.textContent = `${count} people`;
    if (lEl)   lEl.style.borderColor = risk > 50 ? color : 'rgba(0,200,255,0.2)';

    heatPts.push([ZONE_DEFS[name].center[0], ZONE_DEFS[name].center[1], Math.max(0.05, risk / 100)]);

    if (mode)     { const mb = document.getElementById('mode-badge'); if (mb) mb.textContent = mode.toUpperCase(); }
    if (scenario) { const st = document.getElementById('scenario-text'); if (st) st.textContent = scenario; }
  }

  heatLayer.setLatLngs(heatPts);

  setText('stat-people',  total);
  setText('stat-zone',    `Zone ${maxZone}`);
  setText('stat-density', `${Math.round(sumDensity / zones.length * 100)}%`);
  const rEl = document.getElementById('stat-risk');
  if (rEl) { rEl.textContent = `${maxRisk}%`; rEl.className = `chip-value ${riskClass(maxRisk)}`; }

  updateChart(zones);
  setConnected(true);
}

function setText(id, val) {
  const el = document.getElementById(id);
  if (el) el.textContent = val;
}

// ── Chart.js ──────────────────────────────────────────────────────────────────
const MAX_HIST    = 40;
const chartLabels = [];
const ZONE_COLORS = [
  '#00c8ff','#60a5fa','#a78bfa','#f472b6','#34d399',
  '#fbbf24','#f87171','#4ade80','#e879f9','#38bdf8','#fb923c','#a3e635',
];

function initChart() {
  const ctx = document.getElementById('risk-chart').getContext('2d');
  riskChart = new Chart(ctx, {
    type: 'line',
    data: {
      labels: chartLabels,
      datasets: Object.keys(ZONE_DEFS).map((z, i) => ({
        label: z, data: [],
        borderColor: ZONE_COLORS[i], backgroundColor: 'transparent',
        borderWidth: 1.5, pointRadius: 0, tension: 0.4,
      })),
    },
    options: {
      responsive: true, maintainAspectRatio: false,
      interaction: { mode: 'index', intersect: false },
      scales: {
        x: { display: false },
        y: {
          min: 0, max: 100,
          grid:   { color: 'rgba(255,255,255,0.04)' },
          ticks:  { color: '#64748b', font: { size: 10, family: 'Outfit' }, stepSize: 25 },
          border: { color: 'rgba(255,255,255,0.05)' },
        },
      },
      plugins: {
        legend: { position: 'bottom', labels: { color:'#64748b', font:{size:9,family:'Outfit'}, usePointStyle:true, pointStyleWidth:8, boxHeight:4 } },
        tooltip: {
          backgroundColor:'rgba(7,11,22,0.92)', borderColor:'rgba(0,200,255,0.2)', borderWidth:1,
          titleColor:'#00c8ff', bodyColor:'#e2e8f0',
          callbacks: { label: c => ` Zone ${c.dataset.label}: ${c.parsed.y}%` },
        },
      },
      animation: { duration: 0 },
    },
  });
}

function updateChart(zones) {
  if (!riskChart) return;
  if (chartLabels.length >= MAX_HIST) {
    chartLabels.shift();
    riskChart.data.datasets.forEach(ds => ds.data.shift());
  }
  chartLabels.push(new Date().toLocaleTimeString());
  const zMap = Object.fromEntries(zones.map(z => [z.zone, z.risk]));
  riskChart.data.datasets.forEach(ds => ds.data.push(zMap[ds.label] ?? 0));
  riskChart.update('none');
}

// ── Alert feed ────────────────────────────────────────────────────────────────
function addAlert(alert, prepend = true) {
  if (alert.id <= lastAlertId && prepend) return;   // deduplicate
  if (alert.id > lastAlertId) lastAlertId = alert.id;

  alertCount++;
  setText('alert-count', alertCount);

  const feed   = document.getElementById('alert-feed');
  const emptyEl = document.getElementById('feed-empty');
  if (emptyEl) emptyEl.remove();

  const ts  = new Date(alert.timestamp).toLocaleTimeString('en-IN', { hour:'2-digit', minute:'2-digit', second:'2-digit' });
  const lvl = alert.level || 'medium';

  const item = document.createElement('div');
  item.className = `alert-item alert-${lvl}`;
  item.innerHTML = `
    <div class="alert-header">
      <span class="alert-zone-tag">Zone ${alert.zone}</span>
      <span class="alert-badge alert-${lvl}">${lvl.toUpperCase()}</span>
      <span class="alert-time">${ts}</span>
    </div>
    <div class="alert-msg-en">${alert.message_en}</div>
    <div class="alert-msg-hi">${alert.message_hi}</div>
    <div class="alert-rec">💡 ${alert.recommendation}</div>
  `;

  if (prepend) {
    feed.prepend(item);
    item.classList.add('flash');
    setTimeout(() => item.classList.remove('flash'), 800);
  } else {
    feed.appendChild(item);
  }

  while (feed.children.length > 25) feed.removeChild(feed.lastChild);
}

// ── Connection badge ──────────────────────────────────────────────────────────
let _connected = false;
function setConnected(ok) {
  if (_connected === ok) return;
  _connected = ok;
  const badge = document.getElementById('conn-badge');
  const label = document.getElementById('conn-label');
  if (!badge || !label) return;
  badge.classList.toggle('connected',    ok);
  badge.classList.toggle('disconnected', !ok);
  label.textContent = ok ? 'Live' : 'Offline';
}

// ── Polling ───────────────────────────────────────────────────────────────────
async function pollZones() {
  try {
    const r     = await fetch('/api/zones');
    const zones = await r.json();
    if (zones.length) updateMap(zones);
  } catch {
    setConnected(false);
  }
}

async function pollAlerts() {
  try {
    const r      = await fetch(`/api/alerts?after_id=${lastAlertId}&limit=20`);
    const alerts = await r.json();
    // alerts come newest-first from DB; reverse to add oldest first
    [...alerts].reverse().forEach(a => addAlert(a, true));
  } catch { /* ignore */ }
}

// ── Init ──────────────────────────────────────────────────────────────────────
window.addEventListener('load', async () => {
  initMap();
  initChart();

  // Load existing alerts immediately (no after_id filter)
  try {
    const r      = await fetch('/api/alerts?limit=30');
    const alerts = await r.json();
    if (alerts.length) {
      document.getElementById('feed-empty')?.remove();
      [...alerts].reverse().forEach(a => {
        if (a.id > lastAlertId) lastAlertId = a.id;
        addAlert(a, false);
      });
      alertCount = alerts.length;
      setText('alert-count', alertCount);
    }
  } catch { /* ignore */ }

  // Start polling
  pollZones();
  setInterval(pollZones,  500);   // map + heatmap — 2 fps
  setInterval(pollAlerts, 2000);  // alert feed   — every 2 s
});
