"""
CrowdSafe CV Pipeline
=====================
Dual-mode crowd analytics engine:
  • SIMULATION MODE  — rich synthetic scenario data (default / hackathon-reliable)
  • VIDEO MODE       — YOLOv8n + centroid tracker on an actual video file

Risk formula (0-100):
    risk = density_pct × 0.60 + compression × 0.25 + reversal × 0.15
"""

from __future__ import annotations

import math
import os
import random
import threading
import time
from typing import Callable

import numpy as np

# ── optional heavy deps ────────────────────────────────────────────────────────
try:
    from ultralytics import YOLO as _YOLO
    _YOLO_OK = True
except ImportError:
    _YOLO_OK = False

try:
    import cv2 as _cv2
    _CV2_OK = True
except ImportError:
    _CV2_OK = False

# ── constants ──────────────────────────────────────────────────────────────────
ZONES = list("ABCDEFGHIJKL")       # 4 cols × 3 rows
GRID_ROWS, GRID_COLS = 3, 4

ZONE_CAPACITIES: dict[str, int] = {
    'A': 40, 'B': 45, 'C': 45, 'D': 40,
    'E': 35, 'F': 50, 'G': 50, 'H': 35,
    'I': 40, 'J': 45, 'K': 45, 'L': 40,
}

ALERT_THRESHOLDS = {'medium': 55, 'high': 70, 'critical': 85}


# ══════════════════════════════════════════════════════════════════════════════
# 1.  Centroid Tracker (SORT-lite)
# ══════════════════════════════════════════════════════════════════════════════

class CentroidTracker:
    """Frame-to-frame identity tracker using nearest-centroid matching."""

    def __init__(self, max_disappeared: int = 15):
        self.next_id = 0
        self.objects: dict[int, tuple] = {}
        self.disappeared: dict[int, int] = {}
        self.max_disappeared = max_disappeared

    def _register(self, centroid: tuple) -> None:
        self.objects[self.next_id] = centroid
        self.disappeared[self.next_id] = 0
        self.next_id += 1

    def _deregister(self, oid: int) -> None:
        del self.objects[oid]
        del self.disappeared[oid]

    def update(self, rects: list[tuple]) -> dict[int, tuple]:
        if not rects:
            for oid in list(self.disappeared):
                self.disappeared[oid] += 1
                if self.disappeared[oid] > self.max_disappeared:
                    self._deregister(oid)
            return dict(self.objects)

        input_centroids = np.array(
            [((x1 + x2) // 2, (y1 + y2) // 2) for x1, y1, x2, y2 in rects],
            dtype=float,
        )

        if not self.objects:
            for c in input_centroids:
                self._register(tuple(c))
        else:
            oids = list(self.objects)
            obj_c = np.array(list(self.objects.values()), dtype=float)
            D = np.linalg.norm(obj_c[:, None] - input_centroids[None, :], axis=2)
            rows = D.min(axis=1).argsort()
            cols = D.argmin(axis=1)[rows]
            used_r, used_c = set(), set()
            for r, c in zip(rows, cols):
                if r in used_r or c in used_c:
                    continue
                oid = oids[r]
                self.objects[oid] = tuple(input_centroids[c])
                self.disappeared[oid] = 0
                used_r.add(r); used_c.add(c)
            for r in set(range(len(oids))) - used_r:
                self.disappeared[oids[r]] += 1
                if self.disappeared[oids[r]] > self.max_disappeared:
                    self._deregister(oids[r])
            for c in set(range(len(input_centroids))) - used_c:
                self._register(tuple(input_centroids[c]))

        return dict(self.objects)


# ══════════════════════════════════════════════════════════════════════════════
# 2.  Crowd Simulator  (hackathon-reliable synthetic data)
# ══════════════════════════════════════════════════════════════════════════════

_SCENARIOS = [
    {'crowded': ['A', 'B', 'E'],       'label': 'North entrance surge'},
    {'crowded': ['C', 'D', 'H', 'L'],  'label': 'East corridor pressure'},
    {'crowded': ['F', 'G', 'J', 'K'],  'label': 'Central zone overflow'},
    {'crowded': ['I', 'J', 'E'],       'label': 'South gate bottleneck'},
]
_SCENARIO_STEPS = 150   # steps before auto-advance


class CrowdSimulator:
    """Generates temporally-coherent crowd detection data per zone."""

    def __init__(self) -> None:
        self.t = 0
        self.counts: dict[str, float] = {z: random.uniform(3, 8) for z in ZONES}
        self.prev_counts: dict[str, float] = dict(self.counts)
        self._scenario_idx = 0
        self._scenario_step = 0

    # ── public ──────────────────────────────────────────────────────────────
    def step(self) -> list[dict]:
        self.t += 1
        self._scenario_step += 1
        if self._scenario_step >= _SCENARIO_STEPS:
            self._scenario_idx = (self._scenario_idx + 1) % len(_SCENARIOS)
            self._scenario_step = 0

        scenario = _SCENARIOS[self._scenario_idx]
        crowded = scenario['crowded']
        progress = self._scenario_step / _SCENARIO_STEPS
        surge = math.sin(progress * math.pi)   # 0 → 1 → 0

        self.prev_counts = dict(self.counts)

        for z in ZONES:
            cap = ZONE_CAPACITIES[z]
            if z in crowded:
                target = cap * (0.50 + 0.50 * surge)
            else:
                target = cap * (0.08 + 0.14 * random.random())
            self.counts[z] += (target - self.counts[z]) * 0.09 + random.gauss(0, 0.4)
            self.counts[z] = max(0.0, min(float(cap), self.counts[z]))

        return self._build(crowded, surge)

    # ── private ─────────────────────────────────────────────────────────────
    def _build(self, crowded: list[str], surge: float) -> list[dict]:
        results = []
        for z in ZONES:
            cap  = ZONE_CAPACITIES[z]
            cnt  = max(0, round(self.counts[z]))
            prev = max(0, round(self.prev_counts.get(z, cnt)))
            density = cnt / cap

            # Compression = rate of count increase (normalised)
            compression = max(0.0, min(1.0, (cnt - prev) / max(1, cap) * 6))
            if z in crowded:
                compression = max(compression, surge * 0.65)

            # Reversal = sudden density drop when surge is past its peak
            reversal = 0.0
            prog = self._scenario_step / _SCENARIO_STEPS
            if prog > 0.70 and z in crowded and density > 0.65:
                reversal = min(1.0, (prog - 0.70) * 3.5 * surge + random.uniform(0, 0.05))

            risk = min(100, int(density * 60 + compression * 25 + reversal * 15))
            results.append({
                'zone': z, 'count': cnt, 'capacity': cap,
                'density': round(density, 3),
                'compression': round(compression, 3),
                'reversal': round(reversal, 3),
                'risk': risk,
                'mode': 'simulation',
                'scenario': _SCENARIOS[self._scenario_idx]['label'],
            })
        return results


# ══════════════════════════════════════════════════════════════════════════════
# 3.  Video Pipeline  (YOLOv8n on actual footage)
# ══════════════════════════════════════════════════════════════════════════════

class VideoPipeline:
    """Runs YOLOv8n person detection + centroid tracking on a video file."""

    def __init__(self, video_path: str) -> None:
        self.video_path = video_path
        self.cap = None
        self.model = None
        self.tracker = CentroidTracker()
        self.prev_objects: dict[int, tuple] = {}
        self.fw = self.fh = 640

    def init(self) -> None:
        self.cap = _cv2.VideoCapture(self.video_path)
        self.fw  = int(self.cap.get(_cv2.CAP_PROP_FRAME_WIDTH))
        self.fh  = int(self.cap.get(_cv2.CAP_PROP_FRAME_HEIGHT))
        print("[CrowdSafe] Loading YOLOv8n …")
        self.model = _YOLO('C:/Users/HP/Downloads/best.pt')
        print("[CrowdSafe] YOLOv8n ready.")


    def step(self) -> list[dict]:
        ret, frame = self.cap.read()
        if not ret:                                  # loop video
            self.cap.set(_cv2.CAP_PROP_POS_FRAMES, 0)
            ret, frame = self.cap.read()

        results  = self.model(frame, classes=[0], verbose=False)[0]
        boxes    = results.boxes.xyxy.cpu().numpy().astype(int).tolist()
        objects  = self.tracker.update(boxes)

        zone_data = self._compute(objects)
        self.prev_objects = objects
        return zone_data

    # ── private ─────────────────────────────────────────────────────────────
    def _compute(self, objects: dict) -> list[dict]:
        cell_w = self.fw / GRID_COLS
        cell_h = self.fh / GRID_ROWS
        counts  = {z: 0 for z in ZONES}
        velocities_y: list[float] = []
        reversals: list[float]    = []

        for oid, (cx, cy) in objects.items():
            col = min(int(cx / cell_w), GRID_COLS - 1)
            row = min(int(cy / cell_h), GRID_ROWS - 1)
            counts[ZONES[row * GRID_COLS + col]] += 1
            if oid in self.prev_objects:
                dy = cy - self.prev_objects[oid][1]
                velocities_y.append(dy)

        n = max(1, len(objects))
        mean_dy = sum(velocities_y) / n if velocities_y else 0.0
        rev_cnt = sum(1 for dy in velocities_y if mean_dy > 3 and dy < -6)
        reversal_global = min(1.0, rev_cnt / n)

        compression_global = min(1.0, max(0.0, mean_dy / 15.0))

        results = []
        for z in ZONES:
            cap = ZONE_CAPACITIES[z]
            cnt = counts[z]
            density = min(1.0, cnt / cap)
            risk = min(100, int(density * 60 + compression_global * 25 + reversal_global * 15))
            results.append({
                'zone': z, 'count': cnt, 'capacity': cap,
                'density': round(density, 3),
                'compression': round(compression_global, 3),
                'reversal': round(reversal_global, 3),
                'risk': risk,
                'mode': 'yolo',
                'scenario': 'live',
            })
        return results


# ══════════════════════════════════════════════════════════════════════════════
# 4.  Pipeline Manager
# ══════════════════════════════════════════════════════════════════════════════

class CrowdPipeline:
    """
    Selects the correct backend (simulation vs. video) and drives it in a
    background thread, calling *callback* with zone data on every tick.
    """

    def __init__(
        self,
        callback: Callable[[list[dict]], None],
        video_path: str | int | None = None,
        fps: float = 2.0,
    ) -> None:
        self.callback = callback
        self.fps = fps
        self.running = False
        self._thread: threading.Thread | None = None

        is_camera = isinstance(video_path, int) or (isinstance(video_path, str) and video_path.isdigit())
        is_stream = isinstance(video_path, str) and (video_path.startswith('rtsp://') or video_path.startswith('http://'))
        is_file   = isinstance(video_path, str) and os.path.isfile(video_path)

        use_video = (
            (is_camera or is_stream or is_file)
            and _CV2_OK
            and _YOLO_OK
        )
        if is_camera and isinstance(video_path, str):
            video_path = int(video_path)

        if use_video:
            print(f"[CrowdSafe] VIDEO / WEBCAM MODE — {video_path}")
            self._engine: CrowdSimulator | VideoPipeline = VideoPipeline(video_path)
        else:
            reason = "video not found" if video_path else "no video path given"
            print(f"[CrowdSafe] SIMULATION MODE ({reason})")
            self._engine = CrowdSimulator()

    def start(self) -> None:
        if isinstance(self._engine, VideoPipeline):
            self._engine.init()
        self.running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self.running = False

    def _loop(self) -> None:
        interval = 1.0 / self.fps
        while self.running:
            t0 = time.perf_counter()
            try:
                zones = self._engine.step()
                self.callback(zones)
            except Exception as exc:
                print(f"[CrowdSafe] Pipeline error: {exc}")
            elapsed = time.perf_counter() - t0
            time.sleep(max(0.0, interval - elapsed))
