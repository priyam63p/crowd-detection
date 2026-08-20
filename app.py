"""
CrowdSafe — Flask Application  (no Socket.IO; pure REST polling)
"""

import os
import time
import threading

from flask import Flask, jsonify, render_template, request
from flask_cors import CORS

from database import init_db, insert_alert, get_recent_alerts
from cv_pipeline import CrowdPipeline, ALERT_THRESHOLDS
from recommendations import get_recommendation

# ── App setup ─────────────────────────────────────────────────────────────────
app = Flask(
    __name__,
    template_folder=os.path.join(os.path.dirname(__file__), 'templates'),
    static_folder=os.path.join(os.path.dirname(__file__), 'static'),
)
CORS(app)

# ── Shared state (updated by background thread) ───────────────────────────────
_zone_state: dict[str, dict] = {}
_alert_cooldowns: dict[str, float] = {}
_COOLDOWN_SECS = 25

VIDEO_PATH = 0


# ── CV pipeline callback ──────────────────────────────────────────────────────
def _on_zones(zones: list[dict]) -> None:
    global _zone_state, _alert_cooldowns

    _zone_state = {z['zone']: z for z in zones}

    now = time.time()
    for z in zones:
        zone        = z['zone']
        risk        = z['risk']
        density     = z['density']
        compression = z['compression']
        reversal    = z['reversal']

        if risk < ALERT_THRESHOLDS['medium'] and reversal <= 0.40:
            continue
        if now - _alert_cooldowns.get(zone, 0) < _COOLDOWN_SECS:
            continue

        rec = get_recommendation(zone, risk, density, compression, reversal)
        if rec is None:
            continue

        _alert_cooldowns[zone] = now
        insert_alert(
            zone, risk,
            rec['message_en'], rec['message_hi'],
            rec['recommendation'], rec['level'],
        )


# ── Routes ────────────────────────────────────────────────────────────────────
@app.route('/')
def dashboard():
    return render_template('index.html')


@app.route('/citizen')
def citizen():
    return render_template('citizen.html')


@app.route('/api/zones')
def api_zones():
    return jsonify(list(_zone_state.values()))


@app.route('/api/alerts')
def api_alerts():
    after_id = request.args.get('after_id', 0,  type=int)
    limit    = request.args.get('limit',    60,  type=int)
    alerts   = get_recent_alerts(limit)
    if after_id:
        alerts = [a for a in alerts if a['id'] > after_id]
    return jsonify(alerts)


# ── Startup ───────────────────────────────────────────────────────────────────
def _start_pipeline() -> None:
    pipeline = CrowdPipeline(_on_zones, video_path=VIDEO_PATH, fps=2)
    pipeline.start()


if __name__ == '__main__':
    init_db()

    t = threading.Thread(target=_start_pipeline, daemon=True)
    t.start()

    print()
    print('╔══════════════════════════════════════════════╗')
    print('║         CrowdSafe — Hackathon MVP            ║')
    print('╠══════════════════════════════════════════════╣')
    print('║  Dashboard   →  http://localhost:5000        ║')
    print('║  Citizen PWA →  http://localhost:5000/citizen║')
    print('╚══════════════════════════════════════════════╝')
    print()

    # Plain Flask dev server — no SocketIO, works everywhere
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)
