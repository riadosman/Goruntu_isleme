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
