"""v3.1: two long 5 GHz Yagis in slim fins on top of the pod ("rails"), one looking ahead, one behind.

24 dipole elements each (467 mm boom: the 12-element design of nec_yagi5_opt.py, as dipoles, extended with a
uniform director series tuned in free space, longyagi in the v3.1 notes); fins 200 mm apart (y = +-100 mm), the
elements' feet 45 mm above the copper (about 0.9 wavelength, so the horizon loss of a low antenna is gone:
nec_lift.py). Checks with everything else in the pod (perfect ground, 3 deg up; ring, cameras, the other rail;
every other driven element a 50 ohm receiver): the rails' gain with and without the pod below them, and what
they do to the 2.4 GHz sectors.
Usage: nec_rails.py   -> table, and nec_rails.json
"""
import math, json
import numpy as np
from nec_foreaft import stats, LENS24, R24, S24, L24, RAD24, RAD5, segn
from nec_foreaft_lift import LiftPod

X12 = [0.0, 11.8, 17.0, 30.0, 48.0, 69.6, 88.0, 109.8, 131.4, 151.9, 173.3, 186.9]
H12 = [12.98, 13.42, 10.6, 10.02, 9.92, 9.47, 9.49, 9.11, 9.3, 9.33, 9.63, 8.97]
SP, L0, TAPER = 23.35, 17.25, 0.0010
XS = list(X12); LENS = [2 * h for h in H12]
while len(XS) < 24:
    k = len(XS) - 11; XS.append(XS[-1] + SP); LENS.append(L0 * (1 - TAPER * k))
LENS = [round(0.99 * L, 2) for L in LENS]            # 1 % short, as for the pod Yagis
XS = [round(x, 1) for x in XS]
BOOM = XS[-1]
Y = 100.0; FOOT = 45.0; ZC = FOOT + max(LENS) / 2


class RailPod(LiftPod):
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
            for name, sgn, yv in (("ahead", 1.0, Y), ("behind", -1.0, -Y)):
                for i, (x, L) in enumerate(zip(XS, LENS)):
                    X = sgn * (x - BOOM / 2) / 1000; zc = ZC / 1000; half = L / 2000
                    n = max(5, int(math.ceil((L / 1000) / (299.792458 / 5865.0 / 20))) | 1)
                    t = self.w((X, yv / 1000, zc - half), (X, yv / 1000, zc + half), n, RAD5)
                    if i == 1: self.f5[name] = t; self.seg5[name] = (n + 1) // 2
        if with_cams:
            self.camera(+1, 0.0)
            self.camera(-1, -0.130)
        self.c.geometry_complete(1); self.c.gn_card(1, 0, 0, 0, 0, 0, 0, 0)


def main():
    out = {"xs_mm": XS, "lens_mm": LENS, "boom_mm": BOOM, "y_mm": Y, "foot_mm": FOOT, "zc_mm": ZC}
    print(f"24 elements, boom {BOOM:.0f} mm, lengths {LENS[0]}-{min(LENS)} mm; centres {ZC:.1f} mm above the copper")
    print("5 GHz rails (perfect ground, 3 deg up): alone -> above the pod (ring and cameras)")
    for f in (5745.0, 5785.0, 5825.0):
        for name, bear in (("ahead", 0.0), ("behind", 180.0)):
            res = []
            for full in (False, True):
                p = RailPod(True, full, full, f); az, g, z = p.run5(f, name)
                s = stats(az, g, bear); s["z"] = [z.real, z.imag]; res.append(s)
            a, b = res
            out[f"5G {name} {f:.0f}"] = {"alone": a, "on_pod": b}
            print(f"  {f:.0f} {name:6s}: {a['on']:5.2f} -> {b['on']:5.2f} dBi  (+-15 {b['at15']:6.2f}, F/B {b['fb']:4.1f}, width {b['bw']:3.0f})  Z {b['z'][0]:5.1f}{b['z'][1]:+5.1f}j")
    print("2.4 GHz sectors: without -> with the rails (cameras in both)")
    for f in (2412.0, 2440.0, 2472.0):
        for k in (0, 45, 90, 135, 180, 270):
            res = []
            for w5 in (False, True):
                p = RailPod(w5, True, True, f); az, g, z = p.run24(f, k); res.append(stats(az, g, float(k)))
            a, b = res
            out[f"2.4G {k} {f:.0f}"] = {"without": a, "with": b}
            print(f"  {f:.0f} sector {k:3d}: {a['on']:5.2f} -> {b['on']:5.2f} dBi   change {b['on'] - a['on']:+.2f} dB")
    json.dump(out, open("nec_rails.json", "w"), indent=1)


if __name__ == "__main__":
    main()
