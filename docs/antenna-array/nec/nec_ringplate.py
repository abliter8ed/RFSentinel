"""Ring of 8 radial Yagis on a finite square plate (wire grid, centre on the origin). Fed: the sector along +x
(exact grid positions); other sectors snapped to the nearest grid node (monopoles) and loaded 50 ohm.
Usage: nec_ringplate.py half NEL R0_STEPS PLATE_M [folded]     (monopoles on the plate)
       nec_ringplate.py full NEL R0_STEPS PLATE_M LIFT_MM       (dipole Yagis standing LIFT mm above the plate)"""
import numpy as np, sys, math, time
from nec_util import *
from nec_ring import azcut, summary
ALL = [0.495, 0.468, 0.440, 0.435, 0.430]
kind, nel, r0s, plate = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4])
extra = sys.argv[5] if len(sys.argv) > 5 else "0"
step = LAM / 10; S = 2 * step; r0 = r0s * step; lens = ALL[:nel]
t0 = time.time(); m = Model()
n = int(round(plate / 2 / step)); ks = np.arange(-n, n + 1) * step
for x in ks:
    for a, b in zip(ks[:-1], ks[1:]): m.wire((x, a, 0), (x, b, 0), 1, step / (2 * np.pi))
for y in ks:
    for a, b in zip(ks[:-1], ks[1:]): m.wire((a, y, 0), (b, y, 0), 1, step / (2 * np.pi))
snap = lambda v: round(v / step) * step
feeds = []; used = set()
for k in range(8):
    a = math.radians(45 * k)
    for i, f in enumerate(lens):
        r = r0 + i * S; x, y = r * math.cos(a), r * math.sin(a)
        if kind == "half":
            x, y = snap(x), snap(y)
            if (x, y) in used: y += step
            used.add((x, y)); h = f * LAM / 2
            if i == 1 and extra == "1":           # folded monopole, second leg one grid step outward along the boom
                dx, dy = (step, 0) if k % 2 == 0 and k in (0, 4) else (0, 0)
                ox, oy = snap(x + step * math.cos(a)), snap(y + step * math.sin(a))
                t = m.wire((x, y, 0), (x, y, h), seg_count(h, LAM / 30)); m.wire((x, y, h), (ox, oy, h), 1)
                m.wire((ox, oy, h), (ox, oy, 0), seg_count(h, LAM / 30)); feeds.append(t)
            else:
                t = m.wire((x, y, 0), (x, y, h), seg_count(h, LAM / 30))
                if i == 1: feeds.append(t)
        else:
            lift = float(extra) / 1000; L = f * LAM; zc = lift + max(lens) * LAM / 2
            t = m.wire((x, y, zc - L / 2), (x, y, zc + L / 2), seg_count(L))
            if i == 1: feeds.append(t)
m.finish()
seg = 1 if kind == "half" else (seg_count(lens[1] * LAM) + 1) // 2
m.feed(feeds[0], seg)
for t in feeds[1:]: m.load50(t, seg)
out = []
for el in (1, 3, 6, 10, 20):
    az, g = azcut(m, 90.0 - el, 5)
    pk, w, fb, p22, m22, p45, p90 = summary(az, g)
    out.append(f"el{el}: pk {g[0]:5.2f} x22 {p22:5.2f} bw {w:3.0f} fb {fb:4.1f}")
z = m.z(); gam = abs((z - 50) / (z + 50)); ml = -10 * math.log10(1 - gam ** 2)
print(f"{kind} {nel}-el r0={r0*100:.1f}cm plate {plate} {('lift '+extra+'mm') if kind=='full' else ('folded' if extra=='1' else '')} "
      f"Z={z.real:.1f}{z.imag:+.1f}j mism {ml:.2f} | " + " | ".join(out) + f" | {time.time()-t0:.0f}s", flush=True)
