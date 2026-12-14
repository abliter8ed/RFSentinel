"""v3.1: reach of the ways to roughly double v3, calibrated on the drives like range_v3.py.

Horizon gain on the roof (dBi), from NEC:
  v3 8-element monopole Yagi in the pod       9.7   (16.4 on perfect ground; a finite plate costs 6.7 dB at the
                                                     horizon: nec_lift.py; less 0.3 radome, 0.35 build)
  12-element dipole Yagi, feet 9 mm up         13.2  (13.9 on a 6-wavelength plate, nec_lift.py; less 0.7)
  same, feet 26 mm up (0.5 wavelength)         14.2  (14.9; needs a 6.5 cm pod)
  24-element Yagi in fins on top ("rails")     16.7  (18.4 free space; feet 0.9 wavelength up -0.1; the pod
                                                     below -0.9, nec_rails.py; radome and build -0.7)
  44-element, 0.93 m, on the roof edges        20.1  (21.1 free space; radome and build -0.7, -0.3 margin)
Receivers: one ESP32-C5 hopping 149-165 = +2.2 dB over the T3U's sweep; four (three parked on 149 / 157 / 165, one
on 153 / 161) = +3.5 (dwell_sim.py, weighted by where the drives' police units were). LNA as v3 (+2.0); +1.3 more
for a 1.1 dB NF LNA. T3U ahead -1.5 dBi, its raised gain floor +0.8. Baseline 0.45 mi ahead (the drives).
Usage: range_v31.py   -> table, and range_v31.json
"""
import json
BASE = 0.45; T3U = -1.5; FLOOR = 0.8; LNA = 2.0
ONE, FOUR = 2.2, 3.5
rows = [
    ("v3: 8-el Yagis in the pod, 1 C5 each", 9.7, ONE, 0.0),
    ("12-el dipole Yagis, today's 4.8 cm shell, 4 C5s each", 13.2, FOUR, 0.0),
    ("12-el dipole Yagis, 6.5 cm pod, 4 C5s each", 14.2, FOUR, 0.0),
    ("Rails: 24-el Yagis in fins on top, 4 C5s each", 16.7, FOUR, 0.0),
    ("Rails + 1.1 dB NF LNA", 16.7, FOUR, 1.3),
    ("Roof-edge 0.93 m Yagis, 4 C5s each", 20.1, FOUR, 0.0),
]
out = {}
v3db = None
for name, g, rx, lna in rows:
    db = g - T3U + LNA + lna + FLOOR + rx
    v3db = db if v3db is None else v3db
    r = {f"n{n}": round(BASE * 10 ** (db / (10 * n)), 1) for n in (2.0, 2.5, 3.0)}
    x = {f"n{n}": round(10 ** ((db - v3db) / (10 * n)), 2) for n in (2.0, 2.5, 3.0)}
    out[name] = {"gain_dbi": g, "db_over_t3u": round(db, 1), "db_over_v3": round(db - v3db, 1), "miles": r, "x_v3": x}
    print(f"{name:52s} {db:+5.1f} dB ({db - v3db:+4.1f} on v3): " + ", ".join(f"n {n}: {r[f'n{n}']:4.1f} mi (x{x[f'n{n}']:.2f})" for n in (2.0, 2.5, 3.0)))
json.dump(out, open("range_v31.json", "w"), indent=1)
