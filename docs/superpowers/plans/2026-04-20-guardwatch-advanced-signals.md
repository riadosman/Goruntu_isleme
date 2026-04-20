# GuardWatch Advanced Per-Track Signals Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add four SleepGuard-inspired signals to GuardWatch's existing YOLO+MediaPipe pipeline: ROI upscale for distant faces, PERCLOS (60s rolling eye-closure %), head pose via `cv2.solvePnP`, and global adaptive EAR calibration. All kept per-track where applicable; GuardWatch's flat-script multi-person architecture unchanged.

**Architecture:** Main loop in `guardwatch.py` continues to drive YOLO → tracker → per-ID ROI → MediaPipe → state. Heavy math moves to a new `signals.py` helper alongside `guardwatch.py`. Per-track state dict gains `perclos_buffer`, `perclos`, `pitch` keys. One shared `GlobalCalibrator` instance feeds a dynamic EAR threshold into the existing state logic. Head-down pitch becomes an OR-sibling of the existing eyes-closed state trigger.

**Tech Stack:** Python 3.10, OpenCV 4.13, MediaPipe 0.10.33, NumPy 2.2.6, Ultralytics 8.4.40 (YOLO26), pytest (new test dep).

**Spec reference:** `docs/superpowers/specs/2026-04-20-guardwatch-advanced-signals-design.md`

**Working directory for all commands:** `C:/Users/riyad/Documents/Goruntu_isleme/Hafta_1/Gun5` (the GuardWatch project). All `cd` commands and relative paths assume this. The git repo root is one level up (`C:/Users/riyad/Documents/Goruntu_isleme`) — commits can be staged from either location.

**Python runner:** `./venv/Scripts/python.exe` (the project's venv). All `python`/`pytest` invocations below use this interpreter explicitly so the right packages resolve.

---

## File Structure

**New files:**
- `Hafta_1/Gun5/signals.py` — stateless helpers + 2 small classes. Single responsibility: per-frame / per-track signal math, independent of the main loop.
- `Hafta_1/Gun5/tests/__init__.py` — empty, makes `tests/` a package.
- `Hafta_1/Gun5/tests/test_signals.py` — pytest unit tests for everything in `signals.py`.

**Modified files:**
- `Hafta_1/Gun5/guardwatch.py` — imports from `signals`; per-track dict gains 3 keys; main-loop face branch gains 4 call sites; state trigger gets an OR clause; HUD gains one line.
- `Hafta_1/Gun5/config.json` — 8 new keys appended. Existing keys untouched.

**Unchanged files:** everything else — `my_guardwatch.py`, `yolov8n.pt`, `yolo26n.pt`, `sound.mp3`, `requirements.txt` (pytest is a dev dep; not added to requirements).

---

## Task 1: Prep — install pytest, add config keys, set up test scaffolding

**Files:**
- Modify: `Hafta_1/Gun5/config.json` (add 8 keys)
- Create: `Hafta_1/Gun5/tests/__init__.py` (empty)
- Create: `Hafta_1/Gun5/tests/test_signals.py` (with placeholder)

- [ ] **Step 1.1: Install pytest in the venv**

```bash
cd "C:/Users/riyad/Documents/Goruntu_isleme/Hafta_1/Gun5"
./venv/Scripts/python.exe -m pip install --no-cache-dir --default-timeout=300 pytest
```

Expected: `Successfully installed pytest-<version> ...`

- [ ] **Step 1.2: Add new keys to `config.json`**

Open `config.json`. Before the closing `}`, on the line after `"referans_mesafe": 50`, change the trailing value to have a comma and append the new keys:

```json
  "referans_mesafe": 50,
  "mediapipe_min_size": 384,
  "perclos_window_sec": 60,
  "calibration_duration_sec": 30,
  "calibration_min_samples": 20,
  "calibration_ear_percentile": 10,
  "ear_closed_ratio": 0.72,
  "head_pitch_drowsy": 20.0,
  "head_pitch_sleeping": 35.0
}
```

Verify the file parses:

```bash
./venv/Scripts/python.exe -c "import json; json.load(open('config.json')); print('OK')"
```

Expected: `OK`.

- [ ] **Step 1.3: Create `tests/__init__.py`**

```bash
mkdir -p tests
```

Create `tests/__init__.py` as an empty file.

- [ ] **Step 1.4: Create `tests/test_signals.py` with a smoke test**

Create `tests/test_signals.py`:

```python
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def test_smoke():
    assert True
```

- [ ] **Step 1.5: Verify pytest finds and runs tests**

```bash
./venv/Scripts/python.exe -m pytest tests/ -v
```

Expected: `1 passed`.

- [ ] **Step 1.6: Commit**

```bash
git add Hafta_1/Gun5/config.json Hafta_1/Gun5/tests/__init__.py Hafta_1/Gun5/tests/test_signals.py
git commit -m "chore(guardwatch): add config keys and pytest scaffolding for signals work"
```

---

## Task 2: Create `signals.py`, move `ear_hesapla` into it

Goal: extract the existing `ear_hesapla` function into the new helper module without changing any behavior. This validates the module layout before new features land.

**Files:**
- Create: `Hafta_1/Gun5/signals.py`
- Modify: `Hafta_1/Gun5/guardwatch.py` (remove `ear_hesapla` definition; add import)
- Modify: `Hafta_1/Gun5/tests/test_signals.py` (add real test)

- [ ] **Step 2.1: Write the failing test for `ear_hesapla`**

Replace the contents of `tests/test_signals.py` with:

```python
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from signals import ear_hesapla


def test_ear_hesapla_open_eye_returns_high_ratio():
    # 6 points forming an "open eye" shape:
    # p1,p4 are horizontal corners (wide); p2,p3,p5,p6 are vertical mid-points (tall)
    eye = [(0, 5), (3, 0), (7, 0), (10, 5), (7, 10), (3, 10)]
    result = ear_hesapla(eye, eye)
    # EAR = (|p2-p6| + |p3-p5|) / (2 * |p1-p4|) = (10+10) / (2*10) = 1.0
    assert abs(result - 1.0) < 1e-6


def test_ear_hesapla_closed_eye_returns_low_ratio():
    # Same horizontal width, but vertical distances near zero
    eye = [(0, 5), (3, 5), (7, 5), (10, 5), (7, 5), (3, 5)]
    result = ear_hesapla(eye, eye)
    # Vertical distances are zero → EAR ≈ 0
    assert result < 0.01
```

- [ ] **Step 2.2: Run the test — confirm it fails with ImportError**

```bash
./venv/Scripts/python.exe -m pytest tests/test_signals.py -v
```

Expected: FAIL with `ModuleNotFoundError: No module named 'signals'` (signals.py does not exist yet).

- [ ] **Step 2.3: Create `signals.py` with `ear_hesapla` moved in**

Create `signals.py`:

```python
"""GuardWatch per-frame / per-track signal helpers.

Keeps heavy math out of guardwatch.py. Stateless functions are plain; any
state (PERCLOS rolling buffer, calibrator) is encapsulated in small classes.
"""


def oklid_mesafe(p1, p2):
    return ((p1[0] - p2[0]) ** 2 + (p1[1] - p2[1]) ** 2) ** 0.5


def ear_hesapla(e1, e2):
    p11, p12, p13, p14, p15, p16 = e1
    p21, p22, p23, p24, p25, p26 = e2
    e1_ear = (oklid_mesafe(p12, p16) + oklid_mesafe(p13, p15)) / (2 * oklid_mesafe(p11, p14))
    e2_ear = (oklid_mesafe(p22, p26) + oklid_mesafe(p23, p25)) / (2 * oklid_mesafe(p21, p24))
    return (e1_ear + e2_ear) / 2.0
```

`oklid_mesafe` comes along because `ear_hesapla` uses it. `guardwatch.py` also uses `oklid_mesafe` for tracker distance math — leave the existing copy there too (do not delete it from `guardwatch.py`; the two copies are allowed for now to keep this step minimal — DRY cleanup is out of scope).

- [ ] **Step 2.4: Run the test — confirm it passes**

```bash
./venv/Scripts/python.exe -m pytest tests/test_signals.py -v
```

Expected: `2 passed`.

- [ ] **Step 2.5: Remove the `ear_hesapla` definition from `guardwatch.py` and add the import**

In `guardwatch.py`, locate the `ear_hesapla` function definition (around line 56–61) and delete it. Keep `oklid_mesafe` and `merkez_noktasi` where they are. Then near the top of the imports block add:

```python
from signals import ear_hesapla
```

- [ ] **Step 2.6: Smoke-run `guardwatch.py` to confirm no regression**

```bash
./venv/Scripts/python.exe guardwatch.py
```

Let it run for ~5 seconds, stand in front of the camera, press `q`. Expected: window opens, person detected, no stack trace, graceful exit.

- [ ] **Step 2.7: Commit**

```bash
git add Hafta_1/Gun5/signals.py Hafta_1/Gun5/guardwatch.py Hafta_1/Gun5/tests/test_signals.py
git commit -m "refactor(guardwatch): extract ear_hesapla into signals.py with tests"
```

---

## Task 3: Implement `upscale_roi`

Goal: give MediaPipe a larger face ROI when the detected person is far away.

**Files:**
- Modify: `Hafta_1/Gun5/signals.py` (add function)
- Modify: `Hafta_1/Gun5/guardwatch.py` (call it in main loop face branch)
- Modify: `Hafta_1/Gun5/tests/test_signals.py` (add tests)

- [ ] **Step 3.1: Write failing tests for `upscale_roi`**

Append to `tests/test_signals.py`:

```python
import numpy as np

from signals import upscale_roi


def test_upscale_roi_small_is_upscaled_longest_side_384():
    roi = np.zeros((60, 80, 3), dtype=np.uint8)  # h=60, w=80 — longest side 80
    out = upscale_roi(roi, min_size=384)
    h, w = out.shape[:2]
    assert max(h, w) == 384
    # aspect ratio preserved: original 60/80 = 0.75, new h/w == 0.75
    assert abs((h / w) - (60 / 80)) < 0.02


def test_upscale_roi_large_is_unchanged():
    roi = np.zeros((500, 500, 3), dtype=np.uint8)
    out = upscale_roi(roi, min_size=384)
    assert out.shape == roi.shape
    # also: should return the exact same array (no copy needed)
    assert out is roi


def test_upscale_roi_tiny_returned_unchanged():
    roi = np.zeros((10, 15, 3), dtype=np.uint8)  # below 20 px floor
    out = upscale_roi(roi, min_size=384)
    assert out is roi


def test_upscale_roi_none_returned_unchanged():
    assert upscale_roi(None, min_size=384) is None
```

- [ ] **Step 3.2: Run tests — confirm they fail**

```bash
./venv/Scripts/python.exe -m pytest tests/test_signals.py -v
```

Expected: 4 new tests FAIL with `ImportError: cannot import name 'upscale_roi'`.

- [ ] **Step 3.3: Implement `upscale_roi` in `signals.py`**

Append to `signals.py`:

```python
import cv2


def upscale_roi(roi, min_size):
    """Scale a BGR image so its longest side is at least `min_size` pixels.

    Returns the input unchanged when:
      - roi is None
      - max(h, w) < 20 (too small; MediaPipe would fail regardless)
      - max(h, w) >= min_size (already large enough)

    Uses cv2.INTER_CUBIC and preserves aspect ratio.
    """
    if roi is None:
        return None
    h, w = roi.shape[:2]
    longest = max(h, w)
    if longest < 20 or longest >= min_size:
        return roi
    scale = min_size / longest
    new_w = int(round(w * scale))
    new_h = int(round(h * scale))
    return cv2.resize(roi, (new_w, new_h), interpolation=cv2.INTER_CUBIC)
```

- [ ] **Step 3.4: Run tests — confirm they pass**

```bash
./venv/Scripts/python.exe -m pytest tests/test_signals.py -v
```

Expected: all 6 tests pass (2 EAR + 4 upscale).

- [ ] **Step 3.5: Integrate `upscale_roi` into `guardwatch.py`**

In `guardwatch.py`, update the import line added in Task 2:

```python
from signals import ear_hesapla, upscale_roi
```

Inside the main `while True:` loop, find the block that extracts ROI and converts it to an `mp.Image`. It currently looks like:

```python
        roi, (rx1, ry1, rx2, ry2) = extract_roi(frame, x1, y1, x2, y2, padding=ROI_PADDING)
        if roi is None or roi.size == 0:
            continue

        h_roi, w_roi = roi.shape[:2]

        dist = oklid_mesafe(state["prev_center"], state["merkez"])
        ...
        rgb_roi      = cv2.cvtColor(roi, cv2.COLOR_BGR2RGB)
        mp_image     = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_roi)
        face_results = landmarker.detect(mp_image)
```

Change it to upscale the ROI before the MediaPipe conversion, and use the upscaled shape for landmark pixel math. The motion detection still runs on the original `roi` coordinates (that's unchanged — motion is computed from centroid distance, not ROI size):

```python
        roi, (rx1, ry1, rx2, ry2) = extract_roi(frame, x1, y1, x2, y2, padding=ROI_PADDING)
        if roi is None or roi.size == 0:
            continue

        roi_for_mp = upscale_roi(roi, ayarlar["mediapipe_min_size"])
        h_roi, w_roi = roi_for_mp.shape[:2]

        dist = oklid_mesafe(state["prev_center"], state["merkez"])
        ...
        rgb_roi      = cv2.cvtColor(roi_for_mp, cv2.COLOR_BGR2RGB)
        mp_image     = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_roi)
        face_results = landmarker.detect(mp_image)
```

The `frame_kaydet` calls later in the block still receive the original `roi.copy()` — small saved frames are fine; no need to save upscaled versions.

- [ ] **Step 3.6: Smoke-run the app**

```bash
./venv/Scripts/python.exe guardwatch.py
```

Stand close (~1 m), confirm EAR still triggers `GOZ_KAPALI` when eyes close. Press `q`.

Expected: no regression for close-range detection.

- [ ] **Step 3.7: Commit**

```bash
git add Hafta_1/Gun5/signals.py Hafta_1/Gun5/guardwatch.py Hafta_1/Gun5/tests/test_signals.py
git commit -m "feat(guardwatch): upscale ROI before MediaPipe for reliable distant-face landmarks"
```

---

## Task 4: Implement `PerclosBuffer`, integrate per-track, add PERCLOS to HUD

**Files:**
- Modify: `Hafta_1/Gun5/signals.py` (add class)
- Modify: `Hafta_1/Gun5/guardwatch.py` (per-track init + update + HUD text)
- Modify: `Hafta_1/Gun5/tests/test_signals.py` (add tests)

- [ ] **Step 4.1: Write failing tests for `PerclosBuffer`**

Append to `tests/test_signals.py`:

```python
from signals import PerclosBuffer


def test_perclos_empty_buffer_returns_zero():
    buf = PerclosBuffer(window_sec=60)
    assert buf.percent(now=1000.0) == 0.0


def test_perclos_all_closed_returns_100():
    buf = PerclosBuffer(window_sec=60)
    for t in range(10):
        buf.add(float(t), True)
    assert buf.percent(now=10.0) == 100.0


def test_perclos_half_closed_returns_50():
    buf = PerclosBuffer(window_sec=60)
    for t in range(10):
        buf.add(float(t), t % 2 == 0)
    assert buf.percent(now=10.0) == 50.0


def test_perclos_prunes_old_entries():
    buf = PerclosBuffer(window_sec=60)
    # 10 closed entries at t=0..9 (old)
    for t in range(10):
        buf.add(float(t), True)
    # 10 open entries at t=100..109 (current)
    for t in range(100, 110):
        buf.add(float(t), False)
    # At now=110 with window=60, old entries (t<50) are pruned
    assert buf.percent(now=110.0) == 0.0
```

- [ ] **Step 4.2: Run tests — confirm they fail with ImportError**

```bash
./venv/Scripts/python.exe -m pytest tests/test_signals.py -v
```

Expected: 4 new tests FAIL with `cannot import name 'PerclosBuffer'`.

- [ ] **Step 4.3: Implement `PerclosBuffer` in `signals.py`**

Append to `signals.py`:

```python
from collections import deque


class PerclosBuffer:
    """Per-track rolling buffer of (timestamp, is_closed) tuples.

    percent(now) prunes entries older than `window_sec` and returns the
    percentage of remaining entries that were `is_closed=True`.
    """

    def __init__(self, window_sec):
        self.window_sec = float(window_sec)
        self._buf = deque()

    def add(self, now, is_closed):
        self._buf.append((float(now), bool(is_closed)))

    def _prune(self, now):
        cutoff = now - self.window_sec
        while self._buf and self._buf[0][0] < cutoff:
            self._buf.popleft()

    def percent(self, now):
        self._prune(float(now))
        if not self._buf:
            return 0.0
        closed = sum(1 for _, c in self._buf if c)
        return 100.0 * closed / len(self._buf)
```

- [ ] **Step 4.4: Run tests — confirm they pass**

```bash
./venv/Scripts/python.exe -m pytest tests/test_signals.py -v
```

Expected: all 10 tests pass (2 EAR + 4 upscale + 4 PERCLOS).

- [ ] **Step 4.5: Integrate `PerclosBuffer` per-track in `guardwatch.py`**

Update the `signals` import:

```python
from signals import ear_hesapla, upscale_roi, PerclosBuffer
```

Locate the block that builds `new_tracks[matched_id] = { ... }` (around lines 170–179). Add three new keys, carrying them forward from `prev_state`:

```python
        new_tracks[matched_id] = {
            "kutu":             (x1, y1, x2, y2),
            "merkez":           (cx, cy),
            "prev_center":      prev_state.get("merkez", (cx, cy)),
            "eye_closed_start": prev_state.get("eye_closed_start"),
            "not_moving_start": prev_state.get("not_moving_start"),
            "durum":            "NORMAL",
            "prev_durum":       prev_state.get("durum", "NORMAL"),
            "durum_renk":       DURUM_RENK["NORMAL"],
            "perclos_buffer":   prev_state.get("perclos_buffer", PerclosBuffer(ayarlar["perclos_window_sec"])),
            "perclos":          prev_state.get("perclos", 0.0),
            "pitch":            prev_state.get("pitch", 0.0),
        }
```

(`pitch` is added now even though it will be written by Task 5 — avoids another per-track dict edit.)

Inside the face-detected branch, right after `ear_value = ear_hesapla(...)`, feed the buffer. For now use the existing static threshold — calibration lands in Task 6:

```python
                ear_value = ear_hesapla(left_eye_landmarks, right_eye_landmarks)

                now_ts = time.time()
                state["perclos_buffer"].add(now_ts, ear_value < ayarlar["ear_threshold"])
                state["perclos"] = state["perclos_buffer"].percent(now_ts)
```

- [ ] **Step 4.6: Add PERCLOS and pitch HUD text**

Find the per-person `cv2.putText` block near the end of the track loop (drawing rectangle + ID + durum). After the existing `cv2.putText(frame, state["durum"], ...)` call, append:

```python
        cv2.putText(frame, f"PCL:{state['perclos']:.0f}% P:{state['pitch']:.0f}",
                    (x1, y2 + 20),
                    cv2.FONT_HERSHEY_SIMPLEX, ayarlar["fontScale"] * 0.7,
                    state["durum_renk"], 1)
```

Placed below the bounding box (`y2 + 20`) so it does not overlap the ID/status above.

- [ ] **Step 4.7: Smoke-run the app**

```bash
./venv/Scripts/python.exe guardwatch.py
```

Stand in front of the camera. Confirm the HUD now shows `PCL:0% P:0` under your bounding box. Close your eyes for ~5 seconds; PCL should tick upward (values like 3–10%). Open eyes; it decays over the next 60s. Press `q`.

- [ ] **Step 4.8: Commit**

```bash
git add Hafta_1/Gun5/signals.py Hafta_1/Gun5/guardwatch.py Hafta_1/Gun5/tests/test_signals.py
git commit -m "feat(guardwatch): per-track PERCLOS buffer with HUD display"
```

---

## Task 5: Implement `compute_head_pose`, wire head-down trigger into state logic

**Files:**
- Modify: `Hafta_1/Gun5/signals.py` (add function)
- Modify: `Hafta_1/Gun5/guardwatch.py` (call + OR-clause in state trigger + log tag)
- Modify: `Hafta_1/Gun5/tests/test_signals.py` (add tests)

- [ ] **Step 5.1: Write failing tests for `compute_head_pose`**

Append to `tests/test_signals.py`:

```python
from signals import compute_head_pose


class _FakeLm:
    """Stand-in for a MediaPipe NormalizedLandmark — only .x and .y are used."""

    def __init__(self, x, y):
        self.x = x
        self.y = y


def _build_landmark_list(points):
    """points is {index: (x, y)} in normalized [0,1]. Returns a list where
    unused indices are filled with dummy (0, 0) landmarks."""
    max_idx = max(points)
    lst = [_FakeLm(0.0, 0.0) for _ in range(max_idx + 1)]
    for i, (x, y) in points.items():
        lst[i] = _FakeLm(x, y)
    return lst


def test_compute_head_pose_frontal_face_returns_small_angles():
    # Build a symmetric frontal face: nose centered, eyes/mouth symmetric around x=0.5
    points = {
        1:   (0.50, 0.50),   # nose tip
        152: (0.50, 0.80),   # chin
        33:  (0.35, 0.45),   # left eye outer
        263: (0.65, 0.45),   # right eye outer
        61:  (0.40, 0.65),   # left mouth corner
        291: (0.60, 0.65),   # right mouth corner
    }
    lms = _build_landmark_list(points)
    pitch, roll, yaw = compute_head_pose(lms, (480, 640))
    assert abs(pitch) < 20.0
    assert abs(roll) < 10.0
    assert abs(yaw) < 20.0


def test_compute_head_pose_failure_returns_zeros():
    # Empty landmark list — cannot index into required points, must not raise.
    pitch, roll, yaw = compute_head_pose([], (480, 640))
    assert (pitch, roll, yaw) == (0.0, 0.0, 0.0)
```

- [ ] **Step 5.2: Run tests — confirm they fail**

```bash
./venv/Scripts/python.exe -m pytest tests/test_signals.py -v
```

Expected: 2 new tests FAIL with `cannot import name 'compute_head_pose'`.

- [ ] **Step 5.3: Implement `compute_head_pose` in `signals.py`**

Append to `signals.py`:

```python
import numpy as np
import math


# Indices into MediaPipe FaceLandmarker's 478-point face mesh
_HEAD_POSE_LANDMARK_IDS = (
    1,    # nose tip
    152,  # chin
    33,   # left eye outer corner
    263,  # right eye outer corner
    61,   # left mouth corner
    291,  # right mouth corner
)

# Canonical 3D model points in millimetres, matching the order above.
# Standard values used in OpenCV solvePnP head-pose tutorials.
_MODEL_POINTS_3D = np.array([
    (0.0,    0.0,    0.0),       # nose tip
    (0.0,   -63.6,  -12.5),      # chin
    (-43.3,  32.7,  -26.0),      # left eye outer
    (43.3,   32.7,  -26.0),      # right eye outer
    (-28.9, -28.9,  -24.1),      # left mouth corner
    (28.9,  -28.9,  -24.1),      # right mouth corner
], dtype=np.float64)


def compute_head_pose(face_landmarks, roi_shape):
    """Return (pitch, roll, yaw) in degrees from MediaPipe face landmarks.

    face_landmarks: sequence of objects with `.x` and `.y` attributes in [0,1]
    roi_shape: (h, w) of the image the landmarks are expressed in

    Returns (0.0, 0.0, 0.0) on any failure (missing landmarks, solvePnP failure).
    """
    try:
        import cv2
        h, w = roi_shape
        image_points = np.array(
            [(face_landmarks[i].x * w, face_landmarks[i].y * h) for i in _HEAD_POSE_LANDMARK_IDS],
            dtype=np.float64,
        )
        focal = float(w)
        center = (w / 2.0, h / 2.0)
        camera_matrix = np.array([
            [focal, 0,     center[0]],
            [0,     focal, center[1]],
            [0,     0,     1],
        ], dtype=np.float64)
        dist_coeffs = np.zeros((4, 1), dtype=np.float64)

        ok, rvec, _tvec = cv2.solvePnP(
            _MODEL_POINTS_3D, image_points, camera_matrix, dist_coeffs,
            flags=cv2.SOLVEPNP_ITERATIVE,
        )
        if not ok:
            return 0.0, 0.0, 0.0

        rot_mat, _ = cv2.Rodrigues(rvec)
        # Extract Euler angles (ZYX convention) from the rotation matrix.
        sy = math.sqrt(rot_mat[0, 0] ** 2 + rot_mat[1, 0] ** 2)
        singular = sy < 1e-6
        if not singular:
            pitch = math.degrees(math.atan2(rot_mat[2, 1], rot_mat[2, 2]))
            yaw   = math.degrees(math.atan2(-rot_mat[2, 0], sy))
            roll  = math.degrees(math.atan2(rot_mat[1, 0], rot_mat[0, 0]))
        else:
            pitch = math.degrees(math.atan2(-rot_mat[1, 2], rot_mat[1, 1]))
            yaw   = math.degrees(math.atan2(-rot_mat[2, 0], sy))
            roll  = 0.0
        # MediaPipe's coordinate system produces a pitch of ~180° for a
        # face looking straight at the camera. Normalize to give ~0° at frontal.
        if pitch > 90.0:
            pitch -= 180.0
        elif pitch < -90.0:
            pitch += 180.0
        return float(pitch), float(roll), float(yaw)
    except Exception:
        return 0.0, 0.0, 0.0
```

- [ ] **Step 5.4: Run tests — confirm they pass**

```bash
./venv/Scripts/python.exe -m pytest tests/test_signals.py -v
```

Expected: all 12 tests pass. If `test_compute_head_pose_frontal_face_returns_small_angles` fails with pitch values outside the ±20° range, the normalization branch in the implementation needs tuning for your OpenCV version — adjust the `if pitch > 90.0 / < -90.0` heuristic to bring a frontal face close to 0°.

- [ ] **Step 5.5: Integrate `compute_head_pose` into `guardwatch.py`**

Update import:

```python
from signals import ear_hesapla, upscale_roi, PerclosBuffer, compute_head_pose
```

Inside the face-detected branch, right after the PERCLOS update block from Task 4:

```python
                pitch, roll, yaw = compute_head_pose(face_landmarks, (h_roi, w_roi))
                state["pitch"] = pitch
```

- [ ] **Step 5.6: Add head-down trigger to state logic**

Locate the existing state trigger:

```python
                if ear_value < ayarlar["ear_threshold"]:
                    if state["eye_closed_start"] is None:
                        state["eye_closed_start"] = time.time()
                    else:
                        eye_elapsed = time.time() - state["eye_closed_start"]
                        if eye_elapsed >= ayarlar["goz_kapali_limit_sn"] and state["durum"] != "GOZ_KAPALI":
                            set_durum_if_higher(state, "GOZ_KAPALI")
                            t = threading.Thread(target=frame_kaydet, args=(roi.copy(),id_, state))
                            t.start()
                            logging.info(f"GOZ IHLALI BASLADI ID: {id_}")
                            ...
                else:
                    state["eye_closed_start"] = None
```

Change the outer `if` / `else` to OR in the head-down condition and use a tag variable for the log line. The inner UYUYOR promotion block stays unchanged:

```python
                eye_closed = ear_value < ayarlar["ear_threshold"]
                head_down  = pitch > ayarlar["head_pitch_drowsy"]
                if eye_closed or head_down:
                    tag = "GOZ" if eye_closed else "BAS_DUSUK"
                    if state["eye_closed_start"] is None:
                        state["eye_closed_start"] = time.time()
                    else:
                        eye_elapsed = time.time() - state["eye_closed_start"]
                        if eye_elapsed >= ayarlar["goz_kapali_limit_sn"] and state["durum"] != "GOZ_KAPALI":
                            set_durum_if_higher(state, "GOZ_KAPALI")
                            t = threading.Thread(target=frame_kaydet, args=(roi.copy(),id_, state))
                            t.start()
                            logging.info(f"{tag} IHLALI BASLADI ID: {id_}")

                            if state["not_moving_start"] is not None:
                                move_elapsed = time.time() - state["not_moving_start"]
                                if move_elapsed >= ayarlar["hareketsizlik_limit_sn"]:
                                    set_durum_if_higher(state, "UYUYOR")
                                    t = threading.Thread(target=alarm_cal, daemon=True)
                                    t.start()
                                    t = threading.Thread(target=frame_kaydet, args=(roi.copy(),id_, state))
                                    t.start()
                                    logging.info(f"UYKU IHLALI BASLADI ID: {id_}")
                else:
                    state["eye_closed_start"] = None
```

- [ ] **Step 5.7: Smoke-run the app and verify head-down trigger**

```bash
./venv/Scripts/python.exe guardwatch.py
```

Sit in front of the camera. The HUD `P:` should read near 0 when looking straight ahead. Tilt your head forward (nod down) and hold for 2–3 seconds. Expected:

1. `P:` reads > 20.
2. Durum transitions to `GOZ_KAPALI` after ~2 seconds.
3. `app.log` gets a line like `BAS_DUSUK IHLALI BASLADI ID: 0`.

Press `q` and verify the log file.

```bash
tail -n 20 app.log | grep BAS_DUSUK
```

Expected: at least one `BAS_DUSUK IHLALI BASLADI` entry.

If pitch sign is inverted for your webcam (nodding down gives negative pitch), change the trigger to `pitch < -ayarlar["head_pitch_drowsy"]` in the integration block above, and add a same-day note in `signals.py` explaining the convention.

- [ ] **Step 5.8: Commit**

```bash
git add Hafta_1/Gun5/signals.py Hafta_1/Gun5/guardwatch.py Hafta_1/Gun5/tests/test_signals.py
git commit -m "feat(guardwatch): head pose via solvePnP with head-down state trigger"
```

---

## Task 6: Implement `GlobalCalibrator`, wire adaptive EAR threshold into state logic

**Files:**
- Modify: `Hafta_1/Gun5/signals.py` (add class)
- Modify: `Hafta_1/Gun5/guardwatch.py` (construct, call `update` + `ear_closed`)
- Modify: `Hafta_1/Gun5/tests/test_signals.py` (add tests)

- [ ] **Step 6.1: Write failing tests for `GlobalCalibrator`**

Append to `tests/test_signals.py`:

```python
from signals import GlobalCalibrator


def _cal_config(**overrides):
    base = {
        "calibration_duration_sec": 30,
        "calibration_min_samples": 5,
        "calibration_ear_percentile": 10,
        "ear_closed_ratio": 0.72,
        "ear_threshold": 0.21,
    }
    base.update(overrides)
    return base


def test_calibrator_pre_window_returns_fallback():
    t = [0.0]
    cal = GlobalCalibrator(_cal_config(), now_fn=lambda: t[0])
    cal.update(0.30)
    assert cal.ear_closed() == 0.21


def test_calibrator_post_window_with_samples_returns_calibrated():
    t = [0.0]
    cal = GlobalCalibrator(_cal_config(), now_fn=lambda: t[0])
    for v in [0.28, 0.30, 0.31, 0.29, 0.32, 0.27, 0.33]:
        cal.update(v)
    t[0] = 31.0
    threshold = cal.ear_closed()
    # 10th percentile of the samples above is ~0.276, times 0.72 ~= 0.199
    assert 0.18 < threshold < 0.22
    # Second call should return the cached value, not recompute.
    assert cal.ear_closed() == threshold


def test_calibrator_post_window_without_samples_returns_fallback():
    t = [0.0]
    cal = GlobalCalibrator(_cal_config(), now_fn=lambda: t[0])
    t[0] = 31.0
    assert cal.ear_closed() == 0.21
```

- [ ] **Step 6.2: Run tests — confirm they fail**

```bash
./venv/Scripts/python.exe -m pytest tests/test_signals.py -v
```

Expected: 3 new tests FAIL with `cannot import name 'GlobalCalibrator'`.

- [ ] **Step 6.3: Implement `GlobalCalibrator` in `signals.py`**

Append to `signals.py`:

```python
import logging as _logging
import time as _time


class GlobalCalibrator:
    """Learn a shared EAR baseline from the first N seconds of usage.

    Samples fed via update() are collected until `calibration_duration_sec`
    passes. On the first ear_closed() call after that window, the threshold
    is computed as `percentile * ratio` and cached. Before that, the
    fallback `ear_threshold` from config is returned.
    """

    def __init__(self, config, now_fn=None):
        self._duration    = float(config["calibration_duration_sec"])
        self._min_samples = int(config["calibration_min_samples"])
        self._percentile  = float(config["calibration_ear_percentile"])
        self._ratio       = float(config["ear_closed_ratio"])
        self._fallback    = float(config["ear_threshold"])
        self._now_fn      = now_fn if now_fn is not None else _time.time
        self._start       = self._now_fn()
        self._samples     = []
        self._cached      = None
        self._finalized   = False

    def update(self, ear_value):
        # Only accept samples during the calibration window.
        if self._finalized:
            return
        if (self._now_fn() - self._start) < self._duration:
            self._samples.append(float(ear_value))

    def ear_closed(self):
        if self._finalized:
            return self._cached
        if (self._now_fn() - self._start) < self._duration:
            return self._fallback
        # Window just closed — finalize exactly once.
        self._finalized = True
        if len(self._samples) < self._min_samples:
            _logging.warning(
                f"Kalibrasyon yetersiz ornek ({len(self._samples)} < {self._min_samples}); "
                f"varsayilan esige donuluyor ({self._fallback})"
            )
            self._cached = self._fallback
            return self._cached
        # numpy.percentile — imported lazily to keep this module light
        import numpy as _np
        baseline = float(_np.percentile(self._samples, self._percentile))
        self._cached = baseline * self._ratio
        _logging.info(
            f"Kalibrasyon tamamlandi: baseline={baseline:.3f}, threshold={self._cached:.3f} "
            f"(n={len(self._samples)} ornek)"
        )
        return self._cached
```

- [ ] **Step 6.4: Run tests — confirm they pass**

```bash
./venv/Scripts/python.exe -m pytest tests/test_signals.py -v
```

Expected: all 15 tests pass.

- [ ] **Step 6.5: Integrate `GlobalCalibrator` into `guardwatch.py`**

Update import:

```python
from signals import ear_hesapla, upscale_roi, PerclosBuffer, compute_head_pose, GlobalCalibrator
```

Near the top of `guardwatch.py`, right after the existing `landmarker = vision.FaceLandmarker.create_from_options(options)` line (before the main `while True:` loop), add:

```python
calibrator = GlobalCalibrator(ayarlar)
```

In the face-detected branch, replace the static-threshold usage added in Task 4 with a calibrated one. Find:

```python
                ear_value = ear_hesapla(left_eye_landmarks, right_eye_landmarks)

                now_ts = time.time()
                state["perclos_buffer"].add(now_ts, ear_value < ayarlar["ear_threshold"])
                state["perclos"] = state["perclos_buffer"].percent(now_ts)
```

Change to:

```python
                ear_value = ear_hesapla(left_eye_landmarks, right_eye_landmarks)

                calibrator.update(ear_value)
                ear_threshold = calibrator.ear_closed()

                now_ts = time.time()
                state["perclos_buffer"].add(now_ts, ear_value < ear_threshold)
                state["perclos"] = state["perclos_buffer"].percent(now_ts)
```

Then in the state-trigger block from Task 5, change:

```python
                eye_closed = ear_value < ayarlar["ear_threshold"]
```

to:

```python
                eye_closed = ear_value < ear_threshold
```

- [ ] **Step 6.6: Smoke-run the app and verify calibration log**

```bash
./venv/Scripts/python.exe guardwatch.py
```

Stand in front of the camera for at least 30 seconds with eyes open and face visible (to generate enough samples). After ~30s press `q`.

```bash
grep -E "Kalibrasyon" app.log | tail -n 5
```

Expected: a line like `Kalibrasyon tamamlandi: baseline=0.285, threshold=0.205 (n=250 ornek)`. If instead you see `Kalibrasyon yetersiz ornek ...`, keep your face more reliably in frame next run.

Optionally: shorten the test round-trip by temporarily setting `"calibration_duration_sec": 5` in `config.json`, then revert after verifying.

- [ ] **Step 6.7: Commit**

```bash
git add Hafta_1/Gun5/signals.py Hafta_1/Gun5/guardwatch.py Hafta_1/Gun5/tests/test_signals.py
git commit -m "feat(guardwatch): global adaptive EAR calibration over first 30s"
```

---

## Task 7: End-to-end verification

Run the full manual verification suite from the spec (`docs/superpowers/specs/2026-04-20-guardwatch-advanced-signals-design.md`, section "Verification").

- [ ] **Step 7.1: Run the full test suite one more time**

```bash
./venv/Scripts/python.exe -m pytest tests/ -v
```

Expected: all 15 tests pass.

- [ ] **Step 7.2: Run app and walk through the 6 verification scenarios**

```bash
./venv/Scripts/python.exe guardwatch.py
```

Verify, in order:

1. **Baseline regression** — close-range, close eyes ~3s → `GOZ_KAPALI` triggers.
2. **Calibration log** — after ~30s of normal use, `app.log` contains `Kalibrasyon tamamlandi: baseline=X.XXX, threshold=Y.YYY`.
3. **Threshold change** — the logged threshold should differ noticeably from `ayarlar["ear_threshold"]` (0.21) — if identical, calibration did not run.
4. **PERCLOS on HUD** — close eyes ~5s, `PCL` rises; open eyes, decays over ~60s.
5. **Head-pose trigger** — nod head forward past ~20° for 2s → `GOZ_KAPALI` via `BAS_DUSUK` log tag.
6. **ROI upscale / distance test** — stand ~5 m from camera, close eyes for 3s → `GOZ_KAPALI` triggers (previously unreliable).
7. **Multi-person** — if feasible, have two people in frame; confirm each has independent `PCL` and `P` values on HUD.

If any scenario fails, diagnose and fix in a follow-up commit before moving on.

- [ ] **Step 7.3: No commit for this task unless fixes were required**

If fixes were committed during verification, ensure the latest commit on `main` reflects a fully-passing state.

---

## Acceptance criteria

- All 15 unit tests pass (`pytest tests/ -v`).
- All 7 scenarios in Step 7.2 produce the expected behavior.
- `app.log` contains a `Kalibrasyon tamamlandi` line after 30s of normal usage.
- `guardwatch.py` still runs at a practical frame rate (similar or slightly slower than before — accept up to ~10% FPS drop from the added signals).
- No regression: close-range `GOZ_KAPALI` and `HAREKETSIZ` trigger paths still fire as before Group 1 work.

## Out of scope reminders

Do not attempt in this plan:

- Signal memory / exponential decay (Group 2).
- 5-state machine or weighted signal fusion (Group 2).
- Alert escalation / cooldown (Group 3).
- Zones, absence, idle timers (Group 4).
- CLI args, keyboard shortcuts, debug panel, data collection CSV (Group 5).
- Body posture via MediaPipe Pose (deliberately excluded from the YOLO-first base architecture).
