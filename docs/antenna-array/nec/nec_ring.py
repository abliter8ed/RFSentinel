"""Embedded element patterns (one fed, the rest loaded 50 ohm) for the two pod designs.
  roof: 8 radial monopole Yagis on perfect ground (azimuth shape), optional folded driven element
  dash: 8 vertical half-wave dipoles around an octagonal metal can (wire cage), free space
Usage: nec_ring.py roof [nel] [r0_cm] [folded 0/1] [drv_scale]
       nec_ring.py dash [Rc_mm] [Hc_mm] [gap_mm] [dip_frac]"""
import numpy as np, sys, math
from nec_util import *

S = 0.2 * LAM
LENS4 = [0.495, 0.468, 0.440, 0.435]          # full lengths (x LAM); monopoles are half

def azcut(m, theta, step=5):
    az = np.arange(0, 360, step, dtype=float)
    g = np.array(m.pattern([theta], list(az))[0])
    return az, g

def summary(az, g):
    pk = g.max(); i0 = int(np.argmax(g))
    hp = az[g >= pk - 3]
    def at(a): return float(np.interp(a % 360, az, g, period=360))
    w = 0
    for d in np.arange(0, 180.5, 0.5):
        if at(d) < pk - 3 or at(-d) < pk - 3: w = 2 * d; break
    return pk, w, pk - max(at(a) for a in np.arange(150, 211, 5)), at(22.5), at(-22.5), at(45), at(90)

def roof(nel=4, r0=0.10, folded=False, drv_scale=1.0, gap=0.007):
    m = Model(); lens = LENS4 if nel == 4 else [0.495, 0.468, 0.440, 0.435, 0.430][:nel]
    feeds = []
    for k in range(8):
        a = math.radians(45 * k); c, s = math.cos(a), math.sin(a)
        for i, f in enumerate(lens):
            r = r0 + i * S; h = f * LAM / 2 * (drv_scale if i == 1 else 1.0)
            x, y = r * c, r * s
            if i == 1 and folded:
                # folded monopole: fed leg at r, grounded leg at r + gap (radially outward), joined at the top
                x2, y2 = (r + gap) * c, (r + gap) * s
                t1 = m.wire((x, y, 0), (x, y, h), seg_count(h, LAM / 30))
                m.wire((x, y, h), (x2, y2, h), 1)
                m.wire((x2, y2, h), (x2, y2, 0), seg_count(h, LAM / 30))
                feeds.append(t1)
            else:
                t = m.wire((x, y, 0), (x, y, h), seg_count(h, LAM / 30))
                if i == 1: feeds.append(t)
    m.finish(ground=True)
    m.feed(feeds[0], 1)
    for t in feeds[1:]: m.load50(t, 1)
    return m

def dash(Rc=0.065, Hc=0.065, gap=0.031, dip=0.47, wire_step=LAM / 10):
    m = Model()
    verts = [(Rc * math.cos(math.radians(22.5 + 45 * k)), Rc * math.sin(math.radians(22.5 + 45 * k))) for k in range(8)]
    # cage: points along the perimeter, vertical wires + rings
    pts = []
    for k in range(8):
        (x1, y1), (x2, y2) = verts[k], verts[(k + 1) % 8]
        side = math.hypot(x2 - x1, y2 - y1); n = max(1, int(math.ceil(side / wire_step)))
        for j in range(n): pts.append((x1 + (x2 - x1) * j / n, y1 + (y2 - y1) * j / n))
    nz = max(1, int(math.ceil(Hc / wire_step))); zs = [Hc * j / nz for j in range(nz + 1)]
    rad = wire_step / (2 * math.pi) * 0.5
    for (x, y) in pts: m.wire((x, y, 0), (x, y, Hc), nz, rad)
    for z in zs:
        for j in range(len(pts)):
            (xa, ya), (xb, yb) = pts[j], pts[(j + 1) % len(pts)]
            m.wire((xa, ya, z), (xb, yb, z), 1, rad)
    for z in (0.0, Hc):              # caps: spokes from the centre
        for (x, y) in pts: m.wire((0, 0, z), (x, y, z), max(1, int(math.ceil(Rc / wire_step))), rad)
    ap = Rc * math.cos(math.radians(22.5)); L = dip * LAM; feeds = []
    for k in range(8):
        a = math.radians(45 * k); r = ap + gap
        t = m.wire((r * math.cos(a), r * math.sin(a), Hc / 2 - L / 2), (r * math.cos(a), r * math.sin(a), Hc / 2 + L / 2), seg_count(L))
        feeds.append(t)
    m.finish()
    mid = (seg_count(L) + 1) // 2
    m.feed(feeds[0], mid)
    for t in feeds[1:]: m.load50(t, mid)
    return m

if __name__ == "__main__":
    kind = sys.argv[1]
    if kind == "roof":
        nel = int(sys.argv[2]) if len(sys.argv) > 2 else 4
        r0 = float(sys.argv[3]) / 100 if len(sys.argv) > 3 else 0.10
        folded = len(sys.argv) > 4 and sys.argv[4] == "1"
        sc = float(sys.argv[5]) if len(sys.argv) > 5 else 1.0
        m = roof(nel, r0, folded, sc); th = 87.0
        label = f"roof ring {nel}-el r0={r0*100:.0f}cm folded={int(folded)} drv x{sc:.3f}"
    else:
        Rc = float(sys.argv[2]) / 1000 if len(sys.argv) > 2 else 0.065
        Hc = float(sys.argv[3]) / 1000 if len(sys.argv) > 3 else 0.065
        gap = float(sys.argv[4]) / 1000 if len(sys.argv) > 4 else 0.031
        dip = float(sys.argv[5]) if len(sys.argv) > 5 else 0.47
        m = dash(Rc, Hc, gap, dip); th = 90.0
        label = f"dash can R{Rc*1000:.0f} H{Hc*1000:.0f} gap{gap*1000:.0f} dip{dip:.3f}"
    az, g = azcut(m, th)
    pk, w, fb, p22, m22, p45, p90 = summary(az, g)
    z = m.z()
    gam = abs((z - 50) / (z + 50)); ml = -10 * math.log10(1 - gam ** 2)
    els = []
    for e in (10, 20, 30):
        els.append(m.gain_at(th - e, 0.0))
    print(f"{label:44s} Z={z.real:5.1f}{z.imag:+6.1f}j mism {ml:4.2f} dB | peak {pk:5.2f} dBi HPBW {w:4.0f}° F/B {fb:5.1f} | "
          f"±22.5: {p22:5.2f}/{m22:5.2f}  45: {p45:5.2f}  90: {p90:5.2f} | up10/20/30: " + "/".join(f"{v:.1f}" for v in els), flush=True)
