"""v4 check: reach with the road's reflection (two-ray over a 4/3-radius earth) instead of a single path-loss exponent.

Past about 4*h1*h2/lambda (140-200 m at car heights, 5.8 GHz) the direct wave and its reflection off the road
arrive nearly out of phase, so received power falls as (h1*h2)^2 / d^4: 12 dB per doubling of distance, not the
6-9 dB that n = 2-3 assumes, and height starts to matter (d ~ sqrt(h)). Calibrated the same way as range_v31:
the T3U (dash, ~1.05 m) first heard an AirLink at 0.45 mi; each design's dB over the T3U from range_v31.py.
Usage: range_v4.py   -> table, and range_v4.json
"""
import json, numpy as np
C = 299792458.0; F = 5.785e9; LAM = C / F; KR = 4 / 3 * 6371e3
EPS = 5.0 - 1j * 60 * 0.005 * LAM          # dry ground / asphalt
H_UNIT = 1.75                               # police antenna height (Explorer roof; 1.55 Charger, 1.95 Tahoe)
MI = 1609.344

def path_gain_db(h1, h2, d, curved=False):
    """Two-ray: free-space loss times |1 + Gamma*exp(-j k Delta)|^2, in dB. flat: plane earth (the usual V2V model).
    curved: heights above the tangent plane at the reflection point of a 4/3 earth, without the divergence factor
    (geometric optics with divergence wrongly recovers free space near the horizon, where diffraction rules)."""
    e1, e2 = h1, h2
    if curved:
        p = 2 / np.sqrt(3) * np.sqrt(KR * (h1 + h2) + d * d / 4)
        phi = np.arccos(np.clip(2 * KR * (h1 - h2) * d / p ** 3, -1, 1))
        d1 = d / 2 + p * np.cos((phi + np.pi) / 3); d2 = d - d1
        e1, e2 = h1 - d1 * d1 / (2 * KR), h2 - d2 * d2 / (2 * KR)
        if e1 <= 0 or e2 <= 0:
            return -np.inf                   # past the radio horizon
    psi = (e1 + e2) / d
    s, c2 = np.sin(psi), np.cos(psi) ** 2
    gam = (EPS * s - np.sqrt(EPS - c2)) / (EPS * s + np.sqrt(EPS - c2))   # vertical polarisation
    f = abs(1 + gam * np.exp(-2j * np.pi * (2 * e1 * e2 / d) / LAM))
    return 20 * np.log10(LAM / (4 * np.pi * d)) + 20 * np.log10(f)

def reach_mi(adv_db, h, curved=False, h_t3u=1.05, base_mi=0.45):
    need = path_gain_db(h_t3u, H_UNIT, base_mi * MI, curved) - adv_db
    ds = np.arange(50.0, 20000.0, 5.0)
    ok = [d for d in ds if path_gain_db(h, H_UNIT, d, curved) >= need]
    return round(max(ok) / MI, 1) if ok else 0.0

ROWS = [  # name, dB over the T3U ahead (range_v31.py terms), antenna height above the road (m)
    ("v3: 8-el Yagis in the pod", 16.2, 1.50),
    ("v3.1 rails, 4 C5s each", 24.5, 1.50),
    ("Rails + 1.1 dB NF LNA", 25.8, 1.50),
    ("Roof-edge 0.93 m Yagis", 27.9, 1.50),
    ("Rails + 1.1 dB LNA at the feed + fifth C5 (on the pod)", 26.1, 1.50),
    ("Low rack: one 1.1 m Yagi each way, 4 cm fins, LNA, 5 C5s", 29.0, 1.52),   # +2.2 boom (nec_longrail), +0.7 off the pod
    ("Tall rack: two stacked 15 cm apart each way (mock-up)", 31.3, 1.70),      # +2.3 for the stack
    ("Tall rack + SDR beacon-train detection (+6)", 37.3, 1.70),
    ("Rails on the pod, LNA, 5 C5s + SDR beacon-train detection (+6)", 32.1, 1.50),
    ("Low rack + SDR beacon-train detection (+6)", 35.0, 1.52),
]
if __name__ == "__main__":
    print(f"T3U 0.45 mi point: two-ray {path_gain_db(1.05, H_UNIT, 0.45 * MI):.1f} dB vs free space "
          f"{20 * np.log10(LAM / (4 * np.pi * 0.45 * MI)):.1f} dB; horizon to a 1.75 m antenna from 1.5 m: "
          f"{(np.sqrt(2 * KR * 1.5) + np.sqrt(2 * KR * H_UNIT)) / MI:.1f} mi")
    out = {}
    for name, adv, h in ROWS:
        r2, rc = reach_mi(adv, h), reach_mi(adv, h, curved=True)
        pl = {n: round(0.45 * 10 ** (adv / (10 * n)), 1) for n in (2.5, 3.0)}
        out[name] = {"db_over_t3u": adv, "height_m": h, "two_ray_flat_mi": r2, "two_ray_curved_mi": rc,
                     "n2.5_mi": pl[2.5], "n3_mi": pl[3.0]}
        print(f"{name:50s} {adv:+5.1f} dB  h {h:.2f} m   two-ray flat {r2:4.1f}  curved {rc:4.1f} mi   "
              f"n=3 {pl[3.0]:4.1f}   n=2.5 {pl[2.5]:4.1f}")
    json.dump(out, open("range_v4.json", "w"), indent=1)
