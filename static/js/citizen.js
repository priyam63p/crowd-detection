'use strict';

// ── PWA install ───────────────────────────────────────────────────────────────
let _installEvent = null;
window.addEventListener('beforeinstallprompt', e => {
  e.preventDefault();
  _installEvent = e;
  const b = document.getElementById('install-banner');
  if (b) b.style.display = 'flex';
});
function installPWA() {
  if (!_installEvent) return;
  _installEvent.prompt();
  _installEvent.userChoice.then(() => { _installEvent = null; });
}

// ── Service worker ────────────────────────────────────────────────────────────
if ('serviceWorker' in navigator) {
  navigator.serviceWorker.register('/static/sw.js').catch(() => {});
}

// ── State ─────────────────────────────────────────────────────────────────────
let lastAlertId = 0;
const alertPanel = document.getElementById('alert-panel');
const noAlerts   = document.getElementById('no-alerts');

// ── Status badge ──────────────────────────────────────────────────────────────
function setStatus(ok) {
  const dot   = document.getElementById('status-dot');
  const label = document.getElementById('status-label');
  if (!dot || !label) return;
  dot.className   = `status-dot ${ok ? 'connected' : 'disconnected'}`;
  label.textContent = ok
    ? 'Connected — monitoring live'
    : 'Reconnecting…';
}

// ── Alert card builder ────────────────────────────────────────────────────────
function makeCard(alert) {
  const cls = { critical:'crit', high:'high', medium:'med' }[alert.level] || 'med';
  const ts  = new Date(alert.timestamp).toLocaleTimeString('en-IN', {
    hour:'2-digit', minute:'2-digit', second:'2-digit',
  });
  const risk = alert.risk_score ?? alert.risk ?? '—';

  const card = document.createElement('div');
  card.className = `alert-card ${cls}`;
  card.innerHTML = `
    <div class="alert-card-accent"></div>
    <div class="alert-card-body">
      <div class="alert-card-meta">
        <span class="alert-card-zone">Zone ${alert.zone}</span>
        <span class="alert-card-risk">${risk}% Risk</span>
        <span class="alert-card-time">${ts}</span>
      </div>
      <div class="alert-en">${alert.message_en}</div>
      <div class="alert-divider"></div>
      <div class="alert-hi">${alert.message_hi}</div>
      <div class="alert-rec-box">💡 ${alert.recommendation}</div>
    </div>
  `;
  return card;
}

function showAlert(alert) {
  if (noAlerts) noAlerts.style.display = 'none';
  alertPanel.prepend(makeCard(alert));
  while (alertPanel.children.length > 8) alertPanel.removeChild(alertPanel.lastChild);
  if (['critical','high'].includes(alert.level) && navigator.vibrate) {
    navigator.vibrate([200, 100, 200]);
  }
}

// ── Polling ───────────────────────────────────────────────────────────────────
async function pollAlerts() {
  try {
    const r      = await fetch(`/api/alerts?after_id=${lastAlertId}&limit=10`);
    const alerts = await r.json();
    setStatus(true);
    [...alerts].reverse().forEach(a => {
      if (a.id > lastAlertId) {
        lastAlertId = a.id;
        showAlert(a);
      }
    });
  } catch {
    setStatus(false);
  }
}

// ── Init ──────────────────────────────────────────────────────────────────────
window.addEventListener('load', async () => {
  // Load recent alerts on page open
  try {
    const r      = await fetch('/api/alerts?limit=5');
    const alerts = await r.json();
    if (alerts.length) {
      if (noAlerts) noAlerts.style.display = 'none';
      [...alerts].reverse().forEach(a => {
        if (a.id > lastAlertId) lastAlertId = a.id;
        alertPanel.appendChild(makeCard(a));
      });
    }
    setStatus(true);
  } catch {
    setStatus(false);
  }

  setInterval(pollAlerts, 2000);
});
