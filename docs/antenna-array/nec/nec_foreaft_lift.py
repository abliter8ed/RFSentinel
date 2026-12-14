"""v3.1: the 5 GHz Yagis as full dipoles lifted off the copper, 12 elements, along the pod's left edge.

Why lifted: a monopole Yagi on a finite plate loses about 7 dB at the horizon against an infinite one, and the
same Yagi built as dipoles standing 0.2-0.5 wavelength above the plate gets almost all of it back
(`nec_lift.py`). Here, in the 6c pod with everything else present (perfect ground, 3 deg up; the 2.4 GHz ring,
both cameras and mirrors, the other Yagi; every other driven element a 50 ohm receiver):
  - the 5 GHz Yagis' gain ahead / behind with and without the ring and cameras (do they get in the way?);
  - what the 5 GHz Yagis do to the 2.4 GHz sectors.
Perfect ground doesn't show the horizon loss (that's nec_lift.py's job); compare with/without here.
Usage: nec_foreaft_lift.py [lift_mm, default 26]   -> table, and nec_foreaft_lift_<lift>.json
"""
import math, json
import numpy as np
from nec_foreaft import Pod, stats, LENS24, R24, S24, L24, RAD24, RAD5, segn

# 12-element design (nec_yagi5_opt.py, 187 mm boom), as dipoles: lengths = 2 x the monopole heights, 1 % short
XS = [0.0, 11.8, 17.0, 30.0, 48.0, 69.6, 88.0, 109.8, 131.4, 151.9, 173.3, 186.9]           # mm from the reflector
HS = [12.98, 13.42, 10.6, 10.02, 9.92, 9.47, 9.49, 9.11, 9.3, 9.33, 9.63, 8.97]            # monopole optimum, mm
LENS = [round(2 * 0.99 * h, 2) for h in HS]                                                  # dipole lengths, mm
import sys
X0, Y = 40.0, 150.0                   # reflector 40 mm from the centre, 150 mm left
Z0 = float(sys.argv[1]) if len(sys.argv) > 1 else 26.0   # bottom of the tallest element above the copper, mm (26: 0.5 wavelength)
ZC = Z0 + max(LENS) / 2               # every element centred on one height (the boom)


class LiftPod(Pod):
    def __init__(self, with5=True, with_ring=True, with_cams=True, f_mhz=5785.0):
        from PyNEC import nec_context
        self.c = nec_context(); self.c.set_extended_thin_wire_kernel(True); self.g = self.c.get_geometry()
        self.tag = 0; self.f24 = {}; self.f5 = {}; self.fmax = max(f_mhz, 2472.0); self.seg5 = {}
        if with_ring:
            for k in range(8):
                a = math.radians(45 * k)
                for i, fr in enumerate(LENS24):
                    r = R24 + i * S24; h = fr * L24 / 2
                    t = self.w((r * math.cos(a), r * math.sin(a), 0), (r * math.cos(a), r * math.sin(a), h), segn(h, self.fmax), RAD24)
                    if i == 1: self.f24[45 * k] = t
        if with5:
            for name, sgn in (("ahead", 1.0), ("behind", -1.0)):
                for i, (x, L) in enumerate(zip(XS, LENS)):
                    X = sgn * (X0 + x) / 1000; yv = Y / 1000; zc = ZC / 1000; half = L / 2000
                    n = max(5, int(math.ceil((L / 1000) / (299.792458 / 5865.0 / 20))) | 1)
                    t = self.w((X, yv, zc - half), (X, yv, zc + half), n, RAD5)
                    if i == 1: self.f5[name] = t; self.seg5[name] = (n + 1) // 2
        if with_cams:
            self.camera(+1, 0.0)
            self.camera(-1, -0.130)
        self.c.geometry_complete(1); self.c.gn_card(1, 0, 0, 0, 0, 0, 0, 0)

    def run5(self, f_mhz, name, elev=3.0, az_step=2.5):
        c = self.c; feed = self.f5[name]
        c.fr_card(0, 1, f_mhz, 0)
        for t in list(self.f24.values()): c.ld_card(4, t, 1, 1, 50.0, 0, 0)
        for nm, t in self.f5.items():
            if t != feed: c.ld_card(4, t, self.seg5[nm], self.seg5[nm], 50.0, 0, 0)
        c.ex_card(0, feed, self.seg5[name], 0, 1.0, 0, 0, 0, 0, 0)
        n = int(round(360 / az_step))
        c.rp_card(0, 1, n, 0, 5, 0, 0, 90.0 - elev, 0.0, 0, az_step, 0, 0)
        g = np.array(c.get_radiation_pattern(0).get_gain()).ravel()
        z = complex(c.get_input_parameters(0).get_impedance()[0])
        gam = abs((z - 50) / (z + 50)); ml = -10 * math.log10(1 - gam ** 2)
        return np.arange(0, 360, az_step), g - ml, z

    def run24(self, f_mhz, k, elev=3.0, az_step=2.5):
        c = self.c; feed = self.f24[k]
        c.fr_card(0, 1, f_mhz, 0)
        for t in self.f24.values():
            if t != feed: c.ld_card(4, t, 1, 1, 50.0, 0, 0)
        for nm, t in self.f5.items(): c.ld_card(4, t, self.seg5[nm], self.seg5[nm], 50.0, 0, 0)
        c.ex_card(0, feed, 1, 0, 1.0, 0, 0, 0, 0, 0)
        n = int(round(360 / az_step))
        c.rp_card(0, 1, n, 0, 5, 0, 0, 90.0 - elev, 0.0, 0, az_step, 0, 0)
        g = np.array(c.get_radiation_pattern(0).get_gain()).ravel()
        z = complex(c.get_input_parameters(0).get_impedance()[0])
        gam = abs((z - 50) / (z + 50)); ml = -10 * math.log10(1 - gam ** 2)
        return np.arange(0, 360, az_step), g - ml, z


def main():
    out = {"lens_mm": LENS, "xs_mm": XS, "x0": X0, "y": Y, "z0": Z0, "zc": ZC}
    print(f"dipole lengths mm {LENS}; centre height {ZC:.1f} mm, tallest from {Z0:.1f} to {ZC + max(LENS) / 2:.1f} mm")
    print("5 GHz lifted 12-el Yagis (perfect ground, 3 deg up): alone -> with ring and cameras")
    for f in (5745.0, 5785.0, 5825.0):
        for name, bear in (("ahead", 0.0), ("behind", 180.0)):
            res = []
            for full in (False, True):
                p = LiftPod(True, full, full, f); az, g, z = p.run5(f, name)
                s = stats(az, g, bear); s["z"] = [z.real, z.imag]; res.append(s)
            a, b = res
            out[f"5G {name} {f:.0f}"] = {"alone": a, "in_pod": b}
            print(f"  {f:.0f} {name:6s}: {a['on']:5.2f} -> {b['on']:5.2f} dBi  (+-15 {b['at15']:5.2f}, +-30 {b['at30']:5.2f}, side {b['at90']:6.2f}, F/B {b['fb']:4.1f}, width {b['bw']:3.0f})  Z {b['z'][0]:5.1f}{b['z'][1]:+5.1f}j")
    print("2.4 GHz sectors: without -> with the lifted 5 GHz Yagis (cameras in both)")
    for f in (2412.0, 2440.0, 2472.0):
        for k in (0, 45, 90, 135, 180):
            res = []
            for w5 in (False, True):
                p = LiftPod(w5, True, True, f); az, g, z = p.run24(f, k); res.append(stats(az, g, float(k)))
            a, b = res
            out[f"2.4G {k} {f:.0f}"] = {"without": a, "with": b}
            print(f"  {f:.0f} sector {k:3d}: {a['on']:5.2f} -> {b['on']:5.2f} dBi   change {b['on'] - a['on']:+.2f} dB, F/B {a['fb']:4.1f} -> {b['fb']:4.1f}")
    json.dump(out, open(f"nec_foreaft_lift_{Z0:.0f}.json", "w"), indent=1)


if __name__ == "__main__":
    main()
