import os, math
import numpy as np, trimesh
from geom import *
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stl") + "/"; os.makedirs(OUT, exist_ok=True)
def save(m, name):
    m.export(OUT + name); print(f"{name:34s} {m.bounds[1] - m.bounds[0]} mm  watertight={m.is_watertight}  {m.volume / 1000 * 1.07:.0f} g ASA")
def quarters(m, base, labels=("front-left", "rear-left", "rear-right", "front-right")):
    for q, lab in enumerate(labels):
        a0 = 11.25 + 90 * q - 90 + 90   # q0: 11.25..101.25 (front-left), ...
        w = wedge(a0, a0 + 90, rmax=420)
        q4 = trimesh.boolean.intersection([m, w], engine="manifold")
        q4.apply_transform(trimesh.transformations.rotation_matrix(math.radians(-a0), [0, 0, 1]))  # straight edges on X/Y
        save(q4, f"{base}-quarter-{lab}.stl")
shell = Slim.shell()
# FRONT arrow, embossed 1 mm
from shapely.geometry import Polygon
arr = trimesh.creation.extrude_polygon(Polygon([(128, 0), (108, 11), (108, 4), (88, 4), (88, -4), (108, -4), (108, -11)]), 1.2)
arr.apply_translation([0, 0, float(Slim.outer_z(120)) - 0.3])
shell = union([shell, arr])
save(shell, "slim-shell.stl"); quarters(shell, "slim-shell")
# splice strip for each shell seam (glue inside): 4 deg of the inner surface, 2 mm thick
c = Slim; rs = np.linspace(20, c.R_OUT - 6, 120); zo = c.outer_z(rs)
dz = np.gradient(zo, rs); nz = 1 / np.sqrt(1 + dz ** 2); sx = dz / np.sqrt(1 + dz ** 2)
r1 = rs + c.WALL * sx; z1 = zo - c.WALL * nz; r2 = rs + (c.WALL + 2) * sx; z2 = zo - (c.WALL + 2) * nz
prof = list(zip(r1, z1)) + list(zip(r2, z2))[::-1] + [(r1[0], z1[0])]
band = trimesh.creation.revolve(np.array(prof), sections=240)
if band.volume < 0: band.invert()
strip = trimesh.boolean.intersection([band, wedge(-2, 2, rmax=420)], engine="manifold")
save(strip, "slim-shell-splice-x4.stl")
tray = Slim.tray(); save(tray, "slim-tray.stl"); quarters(tray, "slim-tray")
save(Puck.radome(), "puck-radome.stl"); save(Puck.base(), "puck-base.stl")
save(Puck.can_frame(), "puck-can-frame.stl"); save(Puck.can_lid(), "puck-can-lid.stl")
