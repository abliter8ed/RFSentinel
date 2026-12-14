"""Full-height Yagi vs monopole half-Yagi on a finite plate (car roof stand-in). Grid centred on the origin so
element bases land on grid nodes. Usage: nec_plate.py full|half PLATE_M STEP_FRAC [TIP_FROM_CENTRE_M]"""
import numpy as np, sys, time
from nec_util import *
from nec_yagi import LENS, S

def grid(m, half_size, step):
    n = int(round(half_size / step)); ks = np.arange(-n, n + 1) * step
    for x in ks:
        for a, b in zip(ks[:-1], ks[1:]): m.wire((x, a, 0), (x, b, 0), 1, step / (2 * np.pi))
    for y in ks:
        for a, b in zip(ks[:-1], ks[1:]): m.wire((a, y, 0), (b, y, 0), 1, step / (2 * np.pi))
    return ks

kind, plate, frac = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
tip = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0
step = LAM * frac
m = Model(); t0 = time.time()
ks = grid(m, plate / 2, step)
spacing_steps = max(1, int(round(S / step)))
sp = spacing_steps * step                                   # element spacing snapped to the grid
x_tip = ks[np.argmin(abs(ks - tip))]
xs = [x_tip - (len(LENS) - 1 - i) * sp for i in range(len(LENS))]
tags = []
for x, f in zip(xs, LENS):
    L = f * LAM
    if kind == "half":
        tags.append(m.wire((x, 0, 0), (x, 0, L / 2), seg_count(L / 2, LAM / 30)))
    else:
        zc = 0.005 + max(LENS) * LAM / 2
        tags.append(m.wire((x, 0, zc - L / 2), (x, 0, zc + L / 2), seg_count(L)))
m.finish()
m.feed(tags[1], 1 if kind == "half" else (seg_count(LENS[1] * LAM) + 1) // 2)
els = [1, 3, 5, 10, 20, 30, 45]
fwd = [m.gain_at(90 - e, 0.0) for e in els]
back = m.gain_at(87, 180.0)
az = np.arange(0, 181, 5.0)
cut = [m.gain_at(87.0, a) for a in az]
pk = max(cut); hp = [a for a, g in zip(az, cut) if g >= pk - 3]
print(f"{kind:4s} plate {plate:.2f} m step λ/{1/frac:.0f} spacing {sp*1000:.1f} mm tip x={x_tip:+.3f}  Z={m.z():.1f}  "
      + " ".join(f"el{e}:{g:5.1f}" for e, g in zip(els, fwd)) + f"  back(el3):{back:5.1f}  HPBW(el3)≈{2*max(hp):.0f}°  "
      f"segs≈{2*len(ks)*(len(ks)-1)}  {time.time()-t0:.0f}s", flush=True)
