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
