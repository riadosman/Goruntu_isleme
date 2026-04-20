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
