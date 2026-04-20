# GuardWatch — Advanced Per-Track Signals (Group 1 merge from SleepGuard)

**Date:** 2026-04-20
**Base project:** `Hafta_1/Gun5/` (GuardWatch)
**Source of features:** `sleep-guard/` (SleepGuard v2)
**Scope:** Group 1 of the SleepGuard → GuardWatch merge — better per-track detection signals.

## Goals

Bring four SleepGuard signal features into GuardWatch while preserving GuardWatch's flat-script, YOLO-based, multi-person architecture:

1. **ROI upscale** — give MediaPipe bigger face images for reliable landmark regression at distance (fixes noisy EAR at ~5m).
2. **PERCLOS** — 60-second rolling eye-closure percentage, per tracked person (HUD only for now; not yet a state-transition input — that's Group 2).
3. **Head pose** — pitch/roll/yaw from MediaPipe face landmarks via `cv2.solvePnP`. Pitch above threshold contributes a drowsy signal (head-down trigger path).
4. **Adaptive calibration** — learn a global EAR baseline in the first 30 seconds, derive thresholds from it instead of using a single static config value.

**Out of scope:** fusion / 5-state machine / signal memory (Group 2), alert escalation (Group 3), zones / absence / idle (Group 4), CLI + keyboard + debug HUD (Group 5), body posture via MediaPipe Pose.

## Design decisions (locked)

- **Scope package:** ROI upscale + PERCLOS + head pose + adaptive calibration. No signal memory (its main payoff is fusion, which lives in Group 2).
- **Calibration scope:** **global** (single shared baseline across all tracked people) — simplest, robust to track churn, adequate for the security-cabin use case. Hybrid per-track calibration is future work.
- **Code organization:** keep `guardwatch.py` as the main script; extract the new heavy math into a single `signals.py` helper file alongside it. No full package restructure.
- **State names:** current Turkish states (`NORMAL / HAREKETSIZ / GOZ_KAPALI / UYUYOR`) unchanged. Group 1 does not alter the state set.

## Architecture

**Files:**
- `Hafta_1/Gun5/guardwatch.py` — unchanged pipeline structure (YOLO → tracker → per-ID ROI → MediaPipe → state). Gains: upscale call, per-track signal updates, head-pose call, calibration tick, HUD line.
- `Hafta_1/Gun5/signals.py` (NEW) — stateless helpers plus two small classes:
  - `upscale_roi(roi, min_size)` → ndarray
  - `compute_head_pose(face_landmarks, roi_shape)` → (pitch, roll, yaw)
  - `ear_hesapla(...)` (moved in from `guardwatch.py`)
  - `class PerclosBuffer` — per-track rolling closure buffer
  - `class GlobalCalibrator` — single shared instance, collects EAR samples, emits thresholds
- `Hafta_1/Gun5/config.json` — new keys appended with defaults; existing keys untouched.

**Pipeline per tracked person (additions marked `**`):**

```
extract_roi
  **→ upscale_roi (if longest side < mediapipe_min_size; skip if <20 px)**
→ MediaPipe FaceLandmarker.detect
→ if face found:
     ear_hesapla                              (existing, moved to signals.py)
   **→ calibrator.update(ear)**
   **→ perclos_buffer.add(now, ear < threshold)**
   **→ compute_head_pose → pitch, roll, yaw**
→ state update:
     existing EAR-closed trigger
   **→ OR pitch > head_pitch_drowsy (same timer path; log tag BAS_DUSUK)**
→ overlay: existing box + status
   **→ + "PCL:NN%  P:NN°" line per person**
```

## Signal specifications

### ROI upscale

`upscale_roi(roi, min_size)`:

- If `roi` is `None` or `roi.size == 0` → return unchanged.
- If `max(h, w) < 20` → return unchanged (MediaPipe would fail on tiny images anyway; upscaling 5×5 px produces noise).
- If `max(h, w) < min_size` → compute `scale = min_size / max(h, w)`, resize with `cv2.INTER_CUBIC`, preserve aspect ratio by scaling both sides by the same factor.
- Otherwise → return `roi` unchanged.

Downstream EAR and head-pose use `roi_for_mp.shape[:2]` for pixel-coordinate math, so both work on the upscaled frame. EAR is a ratio of distances so it is scale-invariant; head pose's solvePnP also works correctly because both image-point coordinates and the camera matrix are derived from the same `roi_for_mp` dimensions.

### PERCLOS (per-track)

`class PerclosBuffer`:

- Internal state: `collections.deque` of `(timestamp, is_closed_bool)` tuples.
- `add(now, is_closed)` → append, then prune entries with `timestamp < now - window_sec`.
- `percent(now)` → if buffer empty: `0.0`. Else: `100 * (# closed in window) / len(buffer)`.

One buffer per tracked person, stored under `state["perclos_buffer"]`. Window defaults to `perclos_window_sec = 60`. PERCLOS is displayed on the HUD but does **not** trigger state transitions in this spec — that belongs to Group 2 fusion.

### Head pose

`compute_head_pose(face_landmarks, roi_shape) -> (pitch, roll, yaw)`:

- 6 MediaPipe landmark indices used as 2D image points: `1` (nose tip), `152` (chin), `33` (left eye outer), `263` (right eye outer), `61` (left mouth corner), `291` (right mouth corner).
- 6 hardcoded 3D model points in millimetres (standard face-geometry values used by OpenCV head-pose tutorials).
- Camera matrix approximated from `roi_shape`: `focal_length = roi_width`, principal point = `(roi_width/2, roi_height/2)`, `dist_coeffs = zeros(4)`.
- `cv2.solvePnP(obj_pts, img_pts, cam_matrix, dist_coeffs)` → `rvec`.
- `cv2.Rodrigues(rvec)` → 3×3 rotation matrix → Euler decomposition → pitch, roll, yaw (degrees).
- On `solvePnP` failure (rare rank deficiency) → `try/except`, return `(0.0, 0.0, 0.0)` and debug-log once per failure type.

**State usage:** `if pitch > ayarlar["head_pitch_drowsy"]` (default 20°), treat the frame as eye-closed-equivalent — feed into the existing `eye_closed_start` timer logic. When the timer fires, log tag differentiates: `BAS_DUSUK IHLALI BASLADI` instead of `GOZ IHLALI BASLADI`. State remains `GOZ_KAPALI`/`UYUYOR` as before. Pitch is also displayed on the HUD.

### Adaptive calibration (global)

`class GlobalCalibrator`:

- Constructor takes config dict; reads `calibration_duration_sec`, `calibration_min_samples`, `calibration_ear_percentile`, `ear_closed_ratio`, plus existing `ear_threshold` as fallback.
- `start_time` captured at construction.
- `update(ear_value)` — during calibration window only: append to internal list.
- `ear_closed()` — returns a single threshold value:
  - If `now < start_time + calibration_duration_sec` → returns config fallback `ear_threshold`.
  - Else (first call after window expires) → compute baseline once: if `len(samples) >= calibration_min_samples`, `baseline = numpy.percentile(samples, calibration_ear_percentile)`, then `threshold = baseline * ear_closed_ratio`, log `"Kalibrasyon tamamlandi: baseline=X.XX, threshold=Y.YY"`. If not enough samples: log warning `"Kalibrasyon yetersiz ornek (N < min); varsayilan esige donuluyor"`, keep fallback.
  - All subsequent calls → return the cached calibrated (or fallback) value.
- Single instance shared across all tracks.

Re-calibration via keyboard shortcut is deferred to Group 5.

## Integration in `guardwatch.py`

### Imports

```python
from signals import upscale_roi, compute_head_pose, PerclosBuffer, GlobalCalibrator, ear_hesapla
```

(`ear_hesapla` moves into `signals.py`; the existing definition in `guardwatch.py` is deleted.)

### Module-scope init

After `ayarlar` is loaded:

```python
calibrator = GlobalCalibrator(ayarlar)
```

### Per-track state initialization

In the `new_tracks[matched_id] = { ... }` dict, add two new keys and carry them from `prev_state`:

```python
"perclos_buffer": prev_state.get("perclos_buffer", PerclosBuffer(ayarlar["perclos_window_sec"])),
"pitch":          prev_state.get("pitch", 0.0),
"perclos":        prev_state.get("perclos", 0.0),
```

⚠️ **Important:** the current code rebuilds `new_tracks` every frame. New keys MUST be carried from `prev_state` or the PERCLOS buffer will reset every frame. Existing keys like `eye_closed_start` already demonstrate this pattern — follow it.

### Main-loop changes (inside the face-detected branch)

```python
roi_for_mp = upscale_roi(roi, ayarlar["mediapipe_min_size"])
h_roi, w_roi = roi_for_mp.shape[:2]       # replaces roi.shape[:2]
rgb_roi = cv2.cvtColor(roi_for_mp, cv2.COLOR_BGR2RGB)
# ... existing MediaPipe detect on rgb_roi ...

if face_results.face_landmarks:
    for face_landmarks in face_results.face_landmarks:
        # existing EAR compute — now using h_roi, w_roi from upscaled ROI
        ear_value = ear_hesapla(left_eye_landmarks, right_eye_landmarks)

        # NEW: feed calibrator and resolve threshold
        calibrator.update(ear_value)
        ear_threshold = calibrator.ear_closed()

        # NEW: PERCLOS
        now = time.time()
        state["perclos_buffer"].add(now, ear_value < ear_threshold)
        state["perclos"] = state["perclos_buffer"].percent(now)

        # NEW: head pose
        pitch, roll, yaw = compute_head_pose(face_landmarks, (h_roi, w_roi))
        state["pitch"] = pitch

        # state-trigger condition (was: ear_value < ayarlar["ear_threshold"])
        if ear_value < ear_threshold or pitch > ayarlar["head_pitch_drowsy"]:
            tag = "GOZ" if ear_value < ear_threshold else "BAS_DUSUK"
            # existing eye_closed_start timer logic, but log tag uses `tag`
            ...
```

The UYUYOR promotion (eyes-closed-while-motionless → UYUYOR + alarm) path is unchanged aside from the `tag` variable in its log line.

### Overlay addition

After the existing per-person `cv2.putText` calls, append one more line just below the `durum` text:

```python
cv2.putText(frame, f"PCL:{state['perclos']:.0f}% P:{state['pitch']:.0f}",
            (x2 - 180, y1 + 15),
            cv2.FONT_HERSHEY_SIMPLEX, ayarlar["fontScale"] * 0.7,
            state["durum_renk"], 1)
```

## Configuration (`config.json`) additions

```json
"mediapipe_min_size": 384,
"perclos_window_sec": 60,
"calibration_duration_sec": 30,
"calibration_min_samples": 20,
"calibration_ear_percentile": 10,
"ear_closed_ratio": 0.72,
"head_pitch_drowsy": 20.0,
"head_pitch_sleeping": 35.0
```

Existing `ear_threshold` is retained as the pre-calibration fallback and is still read directly by `GlobalCalibrator`.

## Error handling and edge cases

- **Face not found** → skip PERCLOS update and head-pose computation for that frame; existing no-face code path unchanged.
- **`solvePnP` failure** → `try/except`, return zeros, debug-log (rate-limited so it does not spam).
- **Tiny ROI (<20 px)** → skip upscale; MediaPipe will fail to find a face; existing no-face path handles it.
- **Calibration insufficient samples** (fewer than `calibration_min_samples` collected in the window) → keep fallback `ear_threshold`, warn once.
- **Track dies and reappears** → new `PerclosBuffer` created for the new ID (prev_state lookup returns nothing for a fresh ID). Accepted — a reborn track is effectively a new person in this spec.
- **Camera matrix approximation** — using focal = width is a known approximation; pitch values are consistent enough for threshold comparisons within one run. Not a calibrated absolute angle.

## Verification (manual, webcam-driven)

1. **Baseline regression** — launch app, stand close; confirm existing EAR-based `GOZ_KAPALI` and `HAREKETSIZ` still trigger as before.
2. **Calibration log** — let it run 30s of normal use; confirm `app.log` contains `Kalibrasyon tamamlandi: baseline=X.XX, threshold=Y.YY`.
3. **Threshold adaptation** — check that post-calibration threshold differs from the static `ear_threshold` config value (it should, because per-person baselines vary).
4. **PERCLOS** — close eyes ~5s; HUD shows `PCL` rising toward ~8–10%. Open eyes; confirm it decays over the next 60s.
5. **Head pose (head down)** — nod forward past ~20° and hold; `GOZ_KAPALI` triggers via the `BAS_DUSUK` log tag after the eye-closed timer duration.
6. **ROI upscale (distance test)** — stand at ~5 m, close eyes 3 s; `GOZ_KAPALI` now triggers where it was unreliable before the upscale.
7. **Multi-person** — with two people in frame, confirm independent `PCL` and `P` values per ID on the HUD.

## Open caveats

- PERCLOS is wired in but **does not drive state transitions** — that is Group 2's fusion work. HUD only.
- Head-pose pitch threshold uses a rough uncalibrated estimate. Absolute accuracy is not required, but users with unusual head carriage may see false positives/negatives. Tune `head_pitch_drowsy` per deployment.
- Global calibration assumes people in frame have similar eye physiology. If widely varying subjects (e.g., children and adults together) produce poor results, hybrid per-track calibration is the upgrade path in a future spec.
