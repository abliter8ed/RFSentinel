"""v3.1: how much a low antenna loses at the horizon on a finite ground plate, and what lifting it buys back.

A Yagi built as monopoles on the copper (the pod's antennas) is the top half of a dipole Yagi: on an infinite
ground it gains 3 dB over the dipole Yagi in free space, but on a finite plate (the pod, the roof) the image is
incomplete toward the horizon and the gain there drops well below free space. The same Yagi built as full dipoles
standing clear of the plate gets the free-space gain back. Run at 2.44 GHz with the 5.8 GHz designs scaled by
5785/2440 (rods too), so each case is the 5.8 GHz antenna in wavelengths; plates 6 wavelengths square (wire grid at
lambda/10; monopole feet snapped to grid nodes). Gain toward the boom's direction at 0 / 1 / 3 / 5 deg elevation.
Usage: nec_lift.py   (about 15 minutes)   -> table, and nec_lift.json
"""
import json, time
import numpy as np
from nec_util import *

K = 5785.0 / 2440.0
DESIGNS = {
    "v3 8-el": ([0.0, 11.4, 16.7, 29.2, 48.7, 68.3, 88.1, 104.1], [12.23, 13.26, 10.42, 10.06, 9.61, 9.51, 9.46, 9.64]),
    "12-el": ([0.0, 11.8, 17.0, 30.0, 48.0, 69.6, 88.0, 109.8, 131.4, 151.9, 173.3, 186.9],
              [h * 0.99 for h in [12.98, 13.42, 10.6, 10.02, 9.92, 9.47, 9.49, 9.11, 9.3, 9.33, 9.63, 8.97]]),
}
RAD = 0.00079 * K; STEP = LAM / 10


def run(design, kind, where, lift=0.0):
    xs0, hs0 = DESIGNS[design]
    XS = np.array(xs0) * K / 1000; HS = np.array(hs0) * K / 1000
    m = Model(); xs = XS - XS[-1] / 2
    if where == "plate":
        H = 30 * STEP; plate_grid(m, -H, H, -H, H, 0.0, STEP)
        if kind == "mono": xs = np.round(xs / STEP) * STEP
    t = []
    for x, h in zip(xs, HS):
        if kind == "mono": t.append(m.wire((x, 0, 0), (x, 0, h), seg_count(h, LAM / 30), RAD))
        else:
            zc = (lift * LAM if where == "plate" else 0.0) + max(HS)
            t.append(m.wire((x, 0, zc - h), (x, 0, zc + h), seg_count(2 * h), RAD))
    m.finish(ground=(where == "ground")); m.feed(t[1], 1 if kind == "mono" else (seg_count(2 * HS[1]) + 1) // 2)
    return [round(m.gain_at(th, 0.0), 2) for th in (90.0, 89.0, 87.0, 85.0)]


def main():
    cases = [("v3 8-el", "mono", "ground", 0), ("v3 8-el", "mono", "plate", 0), ("v3 8-el", "dip", "free", 0),
             ("v3 8-el", "dip", "plate", 0.174),
             ("12-el", "mono", "ground", 0), ("12-el", "mono", "plate", 0), ("12-el", "dip", "free", 0)]
    cases += [("12-el", "dip", "plate", l) for l in (0.174, 0.3, 0.5, 1.0)]
    out = []
    for d, k, w, l in cases:
        t0 = time.time(); g = run(d, k, w, l)
        label = f"{d} {'monopoles' if k == 'mono' else 'dipoles'} {w}" + (f", feet {l:.3f} lambda up" if w == "plate" and k == "dip" else "")
        out.append({"case": label, "gain_0_1_3_5": g})
        print(f"{label:48s} " + "  ".join(f"{e}: {v:5.1f}" for e, v in zip((0, 1, 3, 5), g)) + f"   ({time.time() - t0:.0f} s)", flush=True)
    json.dump(out, open("nec_lift.json", "w"), indent=1)


if __name__ == "__main__":
    main()
