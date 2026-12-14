import os, math
import numpy as np, trimesh
from geom import box, union, diff
from geom_rect import Rect
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stl-rect") + "/"; os.makedirs(OUT, exist_ok=True)
def save(m, name):
    m.export(OUT + name); print(f"{name:34s} {np.round(m.bounds[1] - m.bounds[0], 1)} mm  watertight={m.is_watertight}  {m.volume/1000*1.07:.0f} g solid ASA", flush=True)
def tiles(m, base):
    xs = [-300, -87.3, 87.3, 300]; ys = [-220, 0, 220]
    names = {0: "rear", 1: "middle", 2: "front"}
    for i in range(3):
        for j in range(2):
            cut = box(xs[i + 1] - xs[i], ys[j + 1] - ys[j], 200, (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2, 50)
            piece = trimesh.boolean.intersection([m, cut], engine="manifold")
            save(piece, f"{base}-{names[i]}-{'left' if j == 1 else 'right'}.stl")
shell = Rect.shell(); save(shell, "rect-shell.stl"); tiles(shell, "rect-shell")
tray = Rect.tray(); save(tray, "rect-tray.stl"); tiles(tray, "rect-tray")
