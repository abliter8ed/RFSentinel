import numpy as np, sys
from nec_util import *
S = 0.2 * LAM
LENS = [0.495, 0.468, 0.440, 0.435, 0.430]       # reflector, driven, three directors (x LAM)

def yagi(m, x0=0.0, z0=0.0, half=False, lens=LENS):
    """Elements vertical, boom along +x. full: centred on z0+L/2; half: monopoles from z0 up (L/2 tall)."""
    tags = []
    for i, f in enumerate(lens):
        L = f * LAM; x = x0 + i * S
        zc = z0 + max(lens) * LAM / 2            # all elements share one centre height (the boom)
        if half: tags.append(m.wire((x, 0, z0), (x, 0, z0 + L / 2), seg_count(L / 2, LAM / 30)))
        else: tags.append(m.wire((x, 0, zc - L / 2), (x, 0, zc + L / 2), seg_count(L)))
    return tags

def report(m, tags, half, label):
    m.feed(tags[1], 1 if half else (seg_count(LENS[1] * LAM) + 1) // 2)
    th = [60.0, 70.0, 80.0, 85.0, 88.0, 89.5]
    g = [m.gain_at(t, 0.0) for t in th]
    gb = m.gain_at(89.5, 180.0)
    print(f"{label:46s} Z={m.z():.1f}  " + "  ".join(f"el{90 - t:+.1f}:{v:5.1f}" for t, v in zip(th, g)) + f"  back:{gb:5.1f}", flush=True)

if __name__ == "__main__":
    case = sys.argv[1]
    if case == "free":
        m = Model(); t = yagi(m, z0=-0.5 * max(LENS) * LAM); m.finish(); report(m, t, False, "5-el Yagi, free space")
    elif case == "full_pg":
        m = Model(); t = yagi(m, z0=0.005); m.finish(ground=True); report(m, t, False, "full Yagi 5 mm over infinite ground")
    elif case == "half_pg":
        m = Model(); t = yagi(m, z0=0.0, half=True); m.finish(ground=True); report(m, t, True, "half Yagi (monopoles) on infinite ground")
    elif case in ("full_plate", "half_plate"):
        step = LAM / 10; half = case == "half_plate"
        m = Model()
        # plate 0.5 m square centred under the Yagi's middle; grid lines pass through every element position
        x0 = -2 * S; xs_extra = None
        plate_grid(m, -0.25 + 0.0, 0.25, -0.25, 0.25, 0.0, step)
        # snap: elements on grid x positions (grid starts at -0.25 with step LAM/10; S = 2 steps)
        gx = -0.25 + round((x0 + 0.25) / step) * step
        t = yagi(m, x0=gx, z0=(0.0 if half else 0.005), half=half)
        m.finish(); report(m, t, half, ("half Yagi on" if half else "full Yagi 5 mm over") + " 0.5 m plate")
