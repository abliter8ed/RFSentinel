"""Does a thermal camera in front of the front Yagi spoil it? 8-ring of 4-el monopole Yagis (r0 = 7 steps) on a
0.6 x 0.6 m plate (lambda/10 grid), plus a conducting box (the camera) in front of sector 0, bonded to the plate.
Usage: nec_camera.py none | box DX_STEPS W_MM H_MM DEPTH_STEPS [plate_len_m]"""
import numpy as np, sys, math, time
from nec_util import *
from nec_ring import azcut, summary
kind = sys.argv[1]
step = LAM / 10; S = 2 * step; r0s = 7; lens = [0.495, 0.468, 0.440, 0.435]
plate_x = float(sys.argv[6]) if len(sys.argv) > 6 else 0.6
t0 = time.time(); m = Model()
nx = int(round(plate_x / 2 / step)); ny = int(round(0.3 / step))
xs = np.arange(-nx, nx + 1) * step; ys = np.arange(-ny, ny + 1) * step
for x in xs:
    for a, b in zip(ys[:-1], ys[1:]): m.wire((x, a, 0), (x, b, 0), 1, step / (2 * np.pi))
for y in ys:
    for a, b in zip(xs[:-1], xs[1:]): m.wire((a, y, 0), (b, y, 0), 1, step / (2 * np.pi))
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
label = "no camera"
if kind == "box":
    dx, w, hgt, dep = int(sys.argv[2]), float(sys.argv[3]) / 1000, float(sys.argv[4]) / 1000, int(sys.argv[5])
    x0 = (r0s + 6 + dx) * step; x1 = x0 + dep * step        # tip of sector 0 is at r0s+6 steps
    ny2 = max(1, int(round(w / 2 / step))); yy = np.arange(-ny2, ny2 + 1) * step
    nz = max(1, int(math.ceil(hgt / (LAM / 12)))); zz = np.linspace(0, hgt, nz + 1)
    rad = step / (2 * np.pi) * 0.5
    xx = np.arange(round(x0 / step), round(x1 / step) + 1) * step
    perim = [(x, yy[0]) for x in xx] + [(xx[-1], y) for y in yy[1:]] + [(x, yy[-1]) for x in xx[::-1][1:]] + [(xx[0], y) for y in yy[::-1][1:-1]]
    for (x, y) in perim: m.wire((x, y, 0), (x, y, hgt), nz, rad)            # vertical wires bonded to the plate
    for z in zz[1:]:
        for j in range(len(perim)):
            (xa, ya), (xb, yb) = perim[j], perim[(j + 1) % len(perim)]
            m.wire((xa, ya, z), (xb, yb, z), 1, rad)
    for x in xx[1:-1]: m.wire((x, yy[0], hgt), (x, yy[-1], hgt), max(1, len(yy) - 1), rad)   # lid
    label = f"box {w*1000:.0f}w x {hgt*1000:.0f}h x {dep*step*1000:.0f}d mm, {dx*step*1000:.0f} mm past the tip"
m.finish(); m.feed(feeds[0], 1)
for t in feeds[1:]: m.load50(t, 1)
out = []
for el in (1, 3, 10):
    az, g = azcut(m, 90.0 - el, 5)
    pk, wdt, fb, p22, m22, p45, p90 = summary(az, g)
    out.append(f"el{el}: ahead {g[0]:5.2f} max {pk:5.2f} x22 {p22:5.2f}/{m22:5.2f} bw {wdt:3.0f} fb {fb:4.1f}")
z = m.z(); gam = abs((z - 50) / (z + 50)); ml = -10 * math.log10(1 - gam ** 2)
print(f"{label:52s} Z={z.real:.1f}{z.imag:+.1f}j mism {ml:.2f} | " + " | ".join(out) + f" | {time.time()-t0:.0f}s", flush=True)
