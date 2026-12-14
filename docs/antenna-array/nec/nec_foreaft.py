"""v3: two long 5 GHz monopole Yagis, one looking ahead and one behind, in the 6c pod (perfect ground, 3 deg up).

Checks, with everything else in the pod present (the 6b/6c 2.4 GHz ring, both TC001 cameras with their mirrors,
the other 5 GHz Yagi; every driven element not being measured is a 50 ohm receiver):
  - the 5 GHz Yagis' gain ahead / behind across 5705-5865 MHz (UNII-3 plus margin), front-to-back, beam width;
  - what they do to the 2.4 GHz sectors (0, 45, 135, 180 deg), with and without them.
Perfect ground overstates absolute gain at the horizon by about 6 dB (the 6b plate model gives the 2.4 GHz ring
6.5 dBi ahead against 13.1 here); compare designs with each other, not with the absolute numbers.

Usage: nec_foreaft.py [7|8]   -> table, and nec_foreaft_<n>.json
"""
import math, json, sys
import numpy as np
from PyNEC import nec_context

C0 = 299.792458
L24 = C0 / 2440.0
LENS24 = [0.495, 0.468, 0.440, 0.435]; R24 = 0.086; S24 = 0.2 * L24        # the 6b ring
RAD24 = 0.0005; RAD5 = 0.00079                                             # 5 GHz rods: 1/16 in brass
# Optimised over 5705-5865 MHz on perfect ground (nec_yagi5_opt.py): positions along the boom (from the reflector) and
# rod heights above the copper, mm; x0: reflector's distance from the pod centre along the car, y: left of centre
YAGI = {
    7: dict(xs=[0.0, 9.8, 14.4, 26.7, 45.8, 65.0, 80.0], hs=[12.31, 13.59, 10.56, 10.21, 9.77, 9.68, 9.79], x0=150.0, y=75.0),
    8: dict(xs=[0.0, 11.4, 16.7, 29.2, 48.7, 68.3, 88.1, 104.1], hs=[12.23, 13.26, 10.42, 10.06, 9.61, 9.51, 9.46, 9.64], x0=125.0, y=75.0),   # the build: heights 1 % under the optimum (v3/nec_yagi5_tol.py)
}
STEP = 0.005                                                               # grid for the cameras (lambda/10 at 5.8 GHz)


def segn(h, f_mhz):
    lam = C0 / f_mhz
    return max(3, int(math.ceil(h / (lam / 20))) | 1)


class Pod:
    def __init__(self, n5, with5=True, with_cams=True, f_mhz=5785.0):
        self.c = nec_context(); self.c.set_extended_thin_wire_kernel(True); self.g = self.c.get_geometry()
        self.tag = 0; self.f24 = {}; self.f5 = {}; self.fmax = max(f_mhz, 2472.0)
        for k in range(8):                                                     # 2.4 GHz ring
            a = math.radians(45 * k)
            for i, fr in enumerate(LENS24):
                r = R24 + i * S24; h = fr * L24 / 2
                t = self.w((r * math.cos(a), r * math.sin(a), 0), (r * math.cos(a), r * math.sin(a), h), segn(h, self.fmax), RAD24)
                if i == 1: self.f24[45 * k] = t
        if with5:
            d = YAGI[n5]
            for name, sgn in (("ahead", 1.0), ("behind", -1.0)):
                for i, (x, h) in enumerate(zip(d["xs"], d["hs"])):
                    X = sgn * (d["x0"] + x) / 1000; Y = d["y"] / 1000; H = h / 1000
                    t = self.w((X, Y, 0), (X, Y, H), 3, RAD5)
                    if i == 1: self.f5[name] = t
        if with_cams:
            self.camera(+1, 0.0)
            self.camera(-1, -0.130)
        self.c.geometry_complete(1); self.c.gn_card(1, 0, 0, 0, 0, 0, 0, 0)

    def w(self, p, q, segs, rad):
        self.tag += 1
        self.g.wire(self.tag, int(segs), p[0], p[1], p[2], q[0], q[1], q[2], rad, 1, 1)
        return self.tag

    def camera(self, d, yc):
        """TC001 lying flat (71 x 42 x 14 mm, outer end 243 mm out, bonded to the copper) + a floating 30 x 28 mm
        mirror at 45 deg over its lens (z 18-38 mm), as wire grids at 5 mm."""
        rad = STEP / (2 * math.pi)
        x_out = 0.243; x_in = x_out - 0.071
        xs = np.linspace(x_in, x_out, int(round(0.071 / STEP)) + 1)
        ys = np.linspace(yc - 0.021, yc + 0.021, int(round(0.042 / STEP)) + 1)
        h = 0.014; zs = [0.0, 0.007, 0.014]
        per = [(x, ys[0]) for x in xs] + [(xs[-1], y) for y in ys[1:]] + [(x, ys[-1]) for x in xs[::-1][1:]] + [(xs[0], y) for y in ys[::-1][1:-1]]
        P = lambda x, y, z: (d * x, y, z)
        for (x, y) in per: self.w(P(x, y, 0), P(x, y, h), 2, rad)        # nodes at the 7 mm ring
        for z in zs[1:]:
            for j in range(len(per)):
                (xa, ya), (xb, yb) = per[j], per[(j + 1) % len(per)]
                self.w(P(xa, ya, z), P(xb, yb, z), 1, rad)
        for x in xs[1:-1]:                                                     # top face
            for a, b in zip(ys[:-1], ys[1:]): self.w(P(x, a, h), P(x, b, h), 1, rad)
        for y in ys[1:-1]:
            for a, b in zip(xs[:-1], xs[1:]): self.w(P(a, y, h), P(b, y, h), 1, rad)
        mx = x_out - 0.026; zb, zt = 0.018, 0.038                              # mirror over the lens end
        my = np.linspace(yc - 0.015, yc + 0.015, 7)
        for f in np.linspace(0, 1, 5):
            xa = mx + f * (zt - zb); za = zb + f * (zt - zb)
            self.w(P(xa, my[0], za), P(xa, my[-1], za), 6, rad)
        for y in my: self.w(P(mx, y, zb), P(mx + (zt - zb), y, zt), 4, rad)

    def run(self, f_mhz, feed_tag, elev=3.0, az_step=2.5):
        c = self.c
        c.fr_card(0, 1, f_mhz, 0)
        for t in list(self.f24.values()) + list(self.f5.values()):
            if t != feed_tag: c.ld_card(4, t, 1, 1, 50.0, 0, 0)
        c.ex_card(0, feed_tag, 1, 0, 1.0, 0, 0, 0, 0, 0)
        n = int(round(360 / az_step))
        c.rp_card(0, 1, n, 0, 5, 0, 0, 90.0 - elev, 0.0, 0, az_step, 0, 0)
        g = np.array(c.get_radiation_pattern(0).get_gain()).ravel()
        z = complex(c.get_input_parameters(0).get_impedance()[0])
        gam = abs((z - 50) / (z + 50)); ml = -10 * math.log10(1 - gam ** 2)
        return np.arange(0, 360, az_step), g - ml, z


def stats(az, g, bear):
    at = lambda d: float(np.interp((bear + d) % 360, az, g, period=360))
    back = max(at(d) for d in np.arange(150, 210.1, 2.5))
    pk = at(0)
    half = [d for d in np.arange(0, 90, 0.5) if at(d) >= pk - 3 and at(-d) >= pk - 3]
    return dict(on=pk, at15=min(at(15), at(-15)), at30=min(at(30), at(-30)), at90=max(at(90), at(-90)), fb=pk - back, bw=2 * max(half) if half else 0.0)


def main():
    n5 = int(sys.argv[1]) if len(sys.argv) > 1 else 7
    out = {"yagi": YAGI[n5]}
    print(f"5 GHz {n5}-element Yagis (dBi on perfect ground, 3 deg up; gain ahead, worst at +-15 / +-30 deg, best at +-90, F/B, -3 dB width):")
    for f in (5705.0, 5745.0, 5785.0, 5825.0, 5865.0):
        for name, bear in (("ahead", 0.0), ("behind", 180.0)):
            p = Pod(n5, True, True, f)
            az, g, z = p.run(f, p.f5[name])
            s = stats(az, g, bear); s["z"] = [z.real, z.imag]
            out[f"5G {name} {f:.0f}"] = s
            print(f"  {f:.0f} {name:6s}: {s['on']:5.2f}  {s['at15']:5.2f} / {s['at30']:5.2f}  side {s['at90']:6.2f}  F/B {s['fb']:4.1f}  width {s['bw']:4.0f} deg  Z {z.real:5.1f}{z.imag:+5.1f}j")
    print("2.4 GHz sectors (gain at the sector's bearing, F/B): without -> with the 5 GHz Yagis (cameras in both):")
    for f in (2412.0, 2440.0, 2472.0):
        for k in (0, 45, 135, 180):
            res = []
            for w5 in (False, True):
                p = Pod(n5, w5, True, f)
                az, g, z = p.run(f, p.f24[k])
                res.append(stats(az, g, float(k)))
            a, b = res
            out[f"2.4G {k} {f:.0f}"] = {"without": a, "with": b}
            print(f"  {f:.0f} sector {k:3d}: {a['on']:5.2f} dBi F/B {a['fb']:4.1f} -> {b['on']:5.2f} dBi F/B {b['fb']:4.1f}   change {b['on'] - a['on']:+.2f} dB")
    json.dump(out, open(f"nec_foreaft_{n5}.json", "w"), indent=1)


if __name__ == "__main__":
    main()
