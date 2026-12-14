"""A 5 GHz ring next to the 6b/6c 2.4 GHz Yagi ring: does either hurt the other? (perfect ground, 3 deg up)

2.4 GHz: the 6b ring, 8 x 4-element monopole Yagis at 45k deg, reflector r = 86 mm, spacing 0.2 lambda(2.44 GHz),
heights 30.4/28.8/27.0/26.7 mm.
5 GHz: 8 x 2-element monopole Yagis between the 2.4 GHz beams (22.5 + 45k deg), just outside the ring: reflector
at r = 165 mm, driven element 10.9 mm further out (0.2 lambda at 5.5 GHz), heights 13.3 / 12.3 mm. A straight
copy of the 2.4 GHz element ratios is badly tuned across 5.15-5.85 GHz (front-to-back 4.6 dB at 5.5 GHz and
below 0 at 5.82); these two elements were picked from a sweep of 3- and 2-element versions (heights x0.90-0.96,
spacing 0.15-0.25 lambda) for the best worst case over the band.

Every driven element not being measured is a 50 ohm receiver (its LNA). Gains include mismatch loss.
Perfect ground overstates absolute gain (the 6b plate model gives the 2.4 GHz ring about 6.5 dBi ahead,
4.3 between beams); compare the with/without columns, not the absolute numbers.

Usage: nec_dual.py   -> table, and nec_dual.json
"""
import math, json
import numpy as np
from PyNEC import nec_context

C0 = 299.792458
L24 = C0 / 2440.0
L5 = C0 / 5500.0
LENS24 = [0.495, 0.468, 0.440, 0.435]          # x lambda/2
R24 = 0.086; S24 = 0.2 * L24
LENS5 = [0.51, 0.47]; H5 = 0.96                 # x lambda/2 x 0.96
R5 = 0.165; S5 = 0.2 * L5
MAXSEG = C0 / 5820.0 / 20


def segn(length):
    return max(3, int(math.ceil(length / MAXSEG)) | 1)


def build(with24, with5):
    c = nec_context(); g = c.get_geometry(); tag = 0; f24 = []; f5 = []
    if with24:
        for k in range(8):
            a = math.radians(45 * k)
            for i, fr in enumerate(LENS24):
                r = R24 + i * S24; h = fr * L24 / 2; tag += 1
                g.wire(tag, segn(h), r * math.cos(a), r * math.sin(a), 0, r * math.cos(a), r * math.sin(a), h, 0.0005, 1, 1)
                if i == 1: f24.append(tag)
    if with5:
        for k in range(8):
            a = math.radians(22.5 + 45 * k)
            for i, fr in enumerate(LENS5):
                r = R5 + i * S5; h = fr * H5 * L5 / 2; tag += 1
                g.wire(tag, segn(h), r * math.cos(a), r * math.sin(a), 0, r * math.cos(a), r * math.sin(a), h, 0.0005, 1, 1)
                if i == 1: f5.append(tag)
    c.geometry_complete(1)
    c.gn_card(1, 0, 0, 0, 0, 0, 0, 0)
    return c, f24, f5


def sector(f_mhz, with24, with5, band, k=0):
    """(gain at the sector's bearing, worst gain 22.5 deg either side, front-to-back), dBi / dB."""
    c, f24, f5 = build(with24, with5)
    c.fr_card(0, 1, f_mhz, 0)
    feeds = f24 if band == "2.4" else f5
    for t in f24 + f5:
        if t != feeds[k]: c.ld_card(4, t, 1, 1, 50.0, 0, 0)
    c.ex_card(0, feeds[k], 1, 0, 1.0, 0, 0, 0, 0, 0)
    c.rp_card(0, 1, 72, 0, 5, 0, 0, 87.0, 0.0, 0, 5.0, 0, 0)
    gg = np.array(c.get_radiation_pattern(0).get_gain()).ravel()
    z = complex(c.get_input_parameters(0).get_impedance()[0])
    gam = abs((z - 50) / (z + 50)); ml = -10 * math.log10(1 - gam ** 2)
    az = np.arange(0, 360, 5.0); bear = 45 * k + (22.5 if band == "5" else 0)
    at = lambda d: float(np.interp((bear + d) % 360, az, gg, period=360)) - ml
    back = max(at(d) for d in range(150, 211, 5))
    return at(0), min(at(22.5), at(-22.5)), at(0) - back


def main():
    out = {}
    fmt = lambda r: f"{r[0]:5.2f} / {r[1]:5.2f} / {r[2]:4.1f}"
    print("2.4 GHz sector (dBi ahead / between beams / front-to-back dB), without -> with the 5 GHz ring:")
    for f in (2412.0, 2440.0, 2472.0):
        a = sector(f, True, False, "2.4"); b = sector(f, True, True, "2.4")
        out[f"2.4 GHz {f:.0f}"] = {"without": a, "with": b}
        print(f"  {f:.0f} MHz: {fmt(a)} -> {fmt(b)}   change {b[0] - a[0]:+.2f} / {b[1] - a[1]:+.2f} dB")
    print("5 GHz sector, without -> with the 2.4 GHz ring:")
    for f in (5180.0, 5500.0, 5820.0):
        a = sector(f, False, True, "5"); b = sector(f, True, True, "5")
        out[f"5 GHz {f:.0f}"] = {"without": a, "with": b}
        print(f"  {f:.0f} MHz: {fmt(a)} -> {fmt(b)}   change {b[0] - a[0]:+.2f} / {b[1] - a[1]:+.2f} dB")
    json.dump(out, open("nec_dual.json", "w"), indent=1)


if __name__ == "__main__":
    main()
