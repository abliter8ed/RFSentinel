"""Camera variants in front of the front Yagi (same ring/plate as nec_camera.py).
Usage: nec_camera2.py cube W H D GAP_MM          (bonded box W x H x D mm, front face GAP past the tip)
       nec_camera2.py periscope GAP_MM           (TC001 flat 71x14x42 bonded + floating 30x28 mm mirror at 45 deg)"""
import numpy as np, sys, math, time
from nec_util import *
from nec_ring import azcut, summary
kind = sys.argv[1]
step = LAM / 10; r0s = 7; lens = [0.495, 0.468, 0.440, 0.435]
t0 = time.time(); m = Model()
n = int(round(0.3 / step)); ks = np.arange(-n, n + 1) * step
for x in ks:
    for a, b in zip(ks[:-1], ks[1:]): m.wire((x, a, 0), (x, b, 0), 1, step / (2 * np.pi))
for y in ks:
    for a, b in zip(ks[:-1], ks[1:]): m.wire((a, y, 0), (b, y, 0), 1, step / (2 * np.pi))
snap = lambda v: round(v / step) * step
feeds = []; used = set()
for k in range(8):
    a = math.radians(45 * k)
    for i, f in enumerate(lens):
        r = (r0s + 2 * i) * step; x, y = snap(r * math.cos(a)), snap(r * math.sin(a))
        if (x, y) in used: y += step
        used.add((x, y)); h = f * LAM / 2
        t = m.wire((x, y, 0), (x, y, h), seg_count(h, LAM / 30))
        if i == 1: feeds.append(t)
tip = (r0s + 6) * step
rad = 0.0006
def gbox(xs0, nxs, nys, h):
    """Bonded box on grid nodes: front face at grid index xs0, nxs steps deep, nys steps wide (centred), h tall."""
    xx = (np.arange(xs0, xs0 + nxs + 1)) * step
    half = nys / 2.0; yy = (np.arange(-half, half + 0.001, 1.0)) * step
    if nys % 2: yy = yy + step / 2      # keep nodes on the grid for odd widths
    yy = np.array([snap(v) for v in yy]); yy = np.unique(yy)
    nz = max(1, int(math.ceil(h / 0.008))); zz = np.linspace(0, h, nz + 1)
    perim = [(x, yy[0]) for x in xx] + [(xx[-1], y) for y in yy[1:]] + [(x, yy[-1]) for x in xx[::-1][1:]] + [(xx[0], y) for y in yy[::-1][1:-1]]
    for (x, y) in perim: m.wire((x, y, 0), (x, y, h), nz, rad)
    for z in zz[1:]:
        for j in range(len(perim)):
            (xa, ya), (xb, yb) = perim[j], perim[(j + 1) % len(perim)]
            m.wire((xa, ya, z), (xb, yb, z), 1, rad)
    return xx, yy
tips = r0s + 6
if kind == "cube":
    nys, h, nxs, gaps = int(sys.argv[2]), float(sys.argv[3]) / 1000, int(sys.argv[4]), int(sys.argv[5])
    xx, yy = gbox(tips + gaps, nxs, nys, h)
    label = f"box {(yy[-1]-yy[0])*1000:.0f}w {h*1000:.0f}h {(xx[-1]-xx[0])*1000:.0f}d, {gaps*step*1000:.0f} mm past the tip"
else:
    gaps = int(sys.argv[2])
    xx, yy = gbox(tips + gaps, 3, 6, 0.014)                      # TC001 lying flat, 37 x 74 x 14 mm
    mx = xx[0] + 0.004; zb, zt = 0.018, 0.038                     # floating 45-degree mirror over the lens
    ys_m = np.linspace(-0.015, 0.015, 5)
    for y in ys_m: m.wire((mx, y, zb), (mx + (zt - zb), y, zt), 4, rad)
    for f in np.linspace(0, 1, 4):
        xa = mx + f * (zt - zb); za = zb + f * (zt - zb)
        m.wire((xa, -0.015, za), (xa, 0.015, za), 4, rad)
    label = f"periscope: flat TC001 + floating mirror, {gaps*step*1000:.0f} mm past the tip"
m.finish(); m.feed(feeds[0], 1)
for t in feeds[1:]: m.load50(t, 1)
out = []
for el in (1, 3, 10):
    az, g = azcut(m, 90.0 - el, 5)
    pk, wdt, fb, p22, m22, p45, p90 = summary(az, g)
    out.append(f"el{el}: ahead {g[0]:5.2f} x22 {p22:5.2f} bw {wdt:3.0f} fb {fb:4.1f}")
z = m.z(); gam = abs((z - 50) / (z + 50)); ml = -10 * math.log10(1 - gam ** 2)
print(f"{label:58s} Z={z.real:.1f}{z.imag:+.1f}j mism {ml:.2f} | " + " | ".join(out) + f" | {time.time()-t0:.0f}s", flush=True)
