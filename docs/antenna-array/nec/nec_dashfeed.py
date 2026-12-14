"""Dash puck: does a centre-fed dipole whose coax runs straight into the can (shield bonded to the can)
spoil the pattern? Compare with the ideal balanced feed."""
import math, sys
from nec_util import *
from nec_ring import azcut, summary
def build(shield, Rc=0.065, Hc=0.055, gap=0.018, dip=0.44, z0=0.0):
    m = Model(); wire_step = LAM / 10
    verts = [(Rc * math.cos(math.radians(22.5 + 45 * k)), Rc * math.sin(math.radians(22.5 + 45 * k))) for k in range(8)]
    pts = []
    for k in range(8):
        (x1, y1), (x2, y2) = verts[k], verts[(k + 1) % 8]
        n = max(1, int(math.ceil(math.hypot(x2 - x1, y2 - y1) / wire_step)))
        for j in range(n): pts.append((x1 + (x2 - x1) * j / n, y1 + (y2 - y1) * j / n))
    nz = max(1, int(math.ceil(Hc / wire_step))); zs = [Hc * j / nz for j in range(nz + 1)]
    rad = wire_step / (2 * math.pi) * 0.5
    for (x, y) in pts: m.wire((x, y, 0), (x, y, Hc), nz, rad)
    for z in zs:
        for j in range(len(pts)):
            (xa, ya), (xb, yb) = pts[j], pts[(j + 1) % len(pts)]
            m.wire((xa, ya, z), (xb, yb, z), 1, rad)
    for z in (0.0, Hc):
        for (x, y) in pts: m.wire((0, 0, z), (x, y, z), max(1, int(math.ceil(Rc / wire_step))), rad)
    ap = Rc * math.cos(math.radians(22.5)); L = dip * LAM; zc = Hc / 2; g = 0.002; feeds = []
    for k in range(8):
        a = math.radians(45 * k); c, s = math.cos(a), math.sin(a); r = ap + gap
        lo = m.wire((r * c, r * s, zc - L / 2), (r * c, r * s, zc - g / 2), seg_count(L / 2 - g / 2, LAM / 25))
        fd = m.wire((r * c, r * s, zc - g / 2), (r * c, r * s, zc + g / 2), 1, 0.0005)
        up = m.wire((r * c, r * s, zc + g / 2), (r * c, r * s, zc + L / 2), seg_count(L / 2 - g / 2, LAM / 25))
        if shield:   # coax outer surface: from the feed (lower arm's top) straight in to the can wall
            m.wire((r * c, r * s, zc - g / 2), (ap * c, ap * s, zc - g / 2), max(3, int(gap / (LAM / 40))), 0.00125)
        feeds.append(fd)
    m.finish(); m.feed(feeds[0], 1)
    for t in feeds[1:]: m.load50(t, 1)
    return m
for shield in (False, True):
    m = build(shield)
    res = []
    for el in (0, 10, 20, -10):
        az, gg = azcut(m, 90.0 - el, 5); pk, w, fb, p22, m22, p45, p90 = summary(az, gg)
        res.append(f"el{el:+d}: {gg[0]:5.2f}/x{p22:5.2f} bw{w:3.0f} fb{fb:4.1f}")
    z = m.z(); gam = abs((z - 50) / (z + 50)); ml = -10 * math.log10(1 - gam ** 2)
    hp = m.pattern([90.0], [90.0])[0][0]
    print(f"{'coax into can' if shield else 'balanced feed':14s} Z={z.real:.1f}{z.imag:+.1f}j mism {ml:.2f} | " + " | ".join(res), flush=True)
