# CrowdSafe 🛡️

**Real-time crowd safety monitoring — Hackathon MVP**

> People detection · Density heatmap · Flow analysis · Risk scoring · Bilingual alerts · PWA citizen screen

---

## Quick Start

### 1. Create virtual environment & install deps

```bash
cd crowdsafe
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate

pip install -r requirements.txt
```

### 2. Run the server

```bash
python app.py
```

### 3. Open in browser

| Screen | URL |
|--------|-----|
| 🖥️ Command Dashboard | http://localhost:5000 |
| 📱 Citizen Alert PWA | http://localhost:5000/citizen |
| 🔌 API — Zone data | http://localhost:5000/api/zones |
| 🔔 API — Alert feed | http://localhost:5000/api/alerts |

---

## Architecture

```
Video (sample clip / webcam)
        │
        ▼
  cv_pipeline.py  ──  YOLOv8n person detection
  (simulation mode     Grid density counting (4×3 = 12 zones)
   when no video)      Centroid tracker → velocity / reversal signals
        │              Risk score = density×60 + compression×25 + reversal×15
        │
        ▼
   app.py (Flask + SocketIO)
   ├─ WebSocket → zone_update every 0.5 s
   ├─ WebSocket → new_alert   (on threshold breach, with 25 s cooldown)
   ├─ SQLite   → persists all alerts
   └─ REST API → /api/zones, /api/alerts
        │
   ┌────┴────┐
   │         │
Dashboard  Citizen PWA
Leaflet    Bilingual alerts
Heatmap    English + Hindi
Chart.js   PWA installable
```

---

## Modes

### Simulation Mode (default)
Rich synthetic crowd scenarios cycle automatically:
- North entrance surge
- East corridor pressure
- Central zone overflow
- South gate bottleneck

Each scenario ramps up density → triggers compression → then reversal signal as crowd tries to escape. Alerts fire automatically.

### Video Mode (optional)
Place any crowd video at `sample_video/crowd.mp4` and restart.  
The system automatically switches to **YOLOv8n** person detection if:
- `crowd.mp4` exists
- `ultralytics` and `opencv-python` are installed

---

## Risk Score Formula

```
risk = CLAMP(density×60 + compression×25 + reversal×15, 0, 100)

where:
  density     = people_in_zone / zone_capacity          (0–1)
  compression = normalised rate of density increase     (0–1)
  reversal    = proportion of people moving opposite    (0–1)
               to the main flow direction
```

## Alert Thresholds

| Level    | Risk | Condition |
|----------|------|-----------|
| MEDIUM   | ≥ 55 | Rising density |
| HIGH     | ≥ 70 | Crowd compression |
| CRITICAL | ≥ 85 | Extreme density |
| PANIC    | any  | Reversal signal > 40% |

---

## Zone Map

```
+------+------+------+------+  ← Gate 1
| A    | B    | C    | D    |
+------+------+------+------+
| E    | F    | G    | H    |  Gate 4 ←→ Gate 2
+------+------+------+------+
| I    | J    | K    | L    |
+------+------+------+------+  ← Gate 3
```

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.11+, Flask 3, Flask-SocketIO, Eventlet |
| CV/ML | OpenCV, YOLOv8n (Ultralytics) |
| Storage | SQLite (via stdlib `sqlite3`) |
| Map | Leaflet.js + CRS.Simple + Leaflet.heat |
| Charts | Chart.js 4 |
| Realtime | Socket.IO (WebSocket + polling fallback) |
| PWA | Web App Manifest + Service Worker |
| Fonts | Outfit (UI) + Noto Sans Devanagari (Hindi) |

---

## Expose for Live Demo (ngrok)

```bash
# In a second terminal, after the server is running:
ngrok http 5000
```

Share the HTTPS URL from ngrok for the citizen PWA demo.

---

## File Structure

```
crowdsafe/
├── app.py                  Flask + SocketIO server
├── cv_pipeline.py          YOLO / simulation + centroid tracker
├── recommendations.py      Rule-based bilingual recommendation engine
├── database.py             SQLite alert store
├── requirements.txt
├── sample_video/           Drop crowd.mp4 here for video mode
├── templates/
│   ├── index.html          Command dashboard
│   └── citizen.html        PWA citizen alert screen
└── static/
    ├── css/
    │   ├── dashboard.css
    │   └── citizen.css
    ├── js/
    │   ├── dashboard.js
    │   └── citizen.js
    ├── manifest.json        PWA manifest
    └── sw.js               Service worker
```
