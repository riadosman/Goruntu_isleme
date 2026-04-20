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
