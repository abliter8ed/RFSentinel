"""Save the embedded azimuth patterns used for the DF simulation and the doc."""
import numpy as np, json, math, subprocess, sys
from nec_util import *
from nec_ring import azcut, dash
out = {}
m = dash(0.065, 0.055, 0.018, 0.44)
for el in (0, 10, 20):
    az, g = azcut(m, 90.0 - el, 5); out[f"dash_el{el}"] = [float(v) for v in g]
z = m.z(); out["dash_z"] = [z.real, z.imag]
# slim roof: same build as nec_ringplate.py half 4 7 0.6
step = LAM / 10; S = 2 * step; r0 = 7 * step; lens = [0.495, 0.468, 0.440, 0.435]
m = Model(); n = int(round(0.3 / step)); ks = np.arange(-n, n + 1) * step
for x in ks:
    for a, b in zip(ks[:-1], ks[1:]): m.wire((x, a, 0), (x, b, 0), 1, step / (2 * np.pi))
for y in ks:
    for a, b in zip(ks[:-1], ks[1:]): m.wire((a, y, 0), (b, y, 0), 1, step / (2 * np.pi))
snap = lambda v: round(v / step) * step; feeds = []; used = set()
for k in range(8):
    a = math.radians(45 * k)
    for i, f in enumerate(lens):
        r = r0 + i * S; x, y = snap(r * math.cos(a)), snap(r * math.sin(a))
        if (x, y) in used: y += step
        used.add((x, y)); h = f * LAM / 2
        t = m.wire((x, y, 0), (x, y, h), seg_count(h, LAM / 30))
        if i == 1: feeds.append(t)
m.finish(); m.feed(feeds[0], 1)
for t in feeds[1:]: m.load50(t, 1)
for el in (1, 3, 10, 20):
    az, g = azcut(m, 90.0 - el, 5); out[f"slim_el{el}"] = [float(v) for v in g]
z = m.z(); out["slim_z"] = [z.real, z.imag]
json.dump(out, open("nec_cuts.json", "w"))
print({k: (round(max(v), 2) if isinstance(v, list) and len(v) > 2 else v) for k, v in out.items()})
