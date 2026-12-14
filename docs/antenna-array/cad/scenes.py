import os
import math, sys
import numpy as np, trimesh
from geom import *
from render import Mat, render

BRASS = Mat((0.86, 0.68, 0.32), spec=0.9, shin=60, metal=True)
COPPER = Mat((0.82, 0.52, 0.36), spec=0.8, shin=50, metal=True, smooth=False)
COAX = Mat((0.08, 0.08, 0.09), spec=0.3, shin=30)
SILVER = Mat((0.75, 0.76, 0.78), spec=0.7, shin=60, metal=True, smooth=False)
GOLD = Mat((0.88, 0.72, 0.30), spec=0.9, shin=70, metal=True)
PCB_B = Mat((0.10, 0.22, 0.45), spec=0.3, shin=30, smooth=False)
PCB_G = Mat((0.08, 0.35, 0.18), spec=0.3, shin=30, smooth=False)
RUBBER = Mat((0.06, 0.06, 0.06), spec=0.1, shin=10)
PLASTIC_T = Mat((0.20, 0.20, 0.21), spec=0.15, shin=20, smooth=False)

def roof_z(X, Y):
    return -(Y ** 2) / (2 * 5000.0) - (X - 60) ** 2 / (2 * 9000.0)

def grid_patch(x0, x1, y0, y1, nx, ny, dz=0.0, corner=0.0):
    xs = np.linspace(x0, x1, nx); ys = np.linspace(y0, y1, ny)
    X, Y = np.meshgrid(xs, ys); Z = roof_z(X, Y) + dz
    v = np.c_[X.ravel(), Y.ravel(), Z.ravel()]
    f = []
    for j in range(ny - 1):
        for i in range(nx - 1):
            a = j * nx + i; f += [[a, a + 1, a + nx + 1], [a, a + nx + 1, a + nx]]
    return trimesh.Trimesh(v, np.array(f))

def roof_patch():
    return grid_patch(-1400, 1600, -1200, 1200, 121, 97)

def sunroof():
    # glass panel ahead of the disc, 10 cm clear of its edge, following the roof
    g = grid_patch(300, 780, -430, 430, 25, 41, dz=0.8)
    return g

def slim_parts(cut=False):
    C = Slim; zc = C.z_cu(); parts = []
    tray = C.tray(holes=False)
    parts.append((tray, PLASTIC_T))
    parts.append((cyl(C.GND_R, zc - C.CU, zc, sections=240), COPPER))
    for k in range(8):
        x, y = polar(C.MAG_RING, 22.5 + 45 * k)
        parts.append((cyl(C.MAG_R, 0.0, C.MAG_T, x, y, 48), RUBBER))
    for k, i, x, y, h in C.elements():
        parts.append((cyl(C.ROD_R, zc, zc + h, x, y, 14), BRASS))
    for k in range(8):
        a = 45 * k
        # coax from the driven element base inward to the LNA input
        p = polar(C.R0 + S, a); q = polar(72, a)
        parts.append((rod((p[0], p[1], zc + 1.3), (q[0], q[1], zc + 1.3), 1.25, 10), COAX))
        # LNA (34 x 25 x 7 shield on a board), radial from r 36 to 70
        cx, cy = polar(53, a); rot = math.radians(a)
        parts.append((box(36, 27, 1.6, cx, cy, zc + 1.6, rot), PCB_B))
        parts.append((box(30, 22, 6.5, cx, cy, zc + 5.6, rot), SILVER))
        for rr in (34.5, 71.5):
            sx, sy = polar(rr, a); ex, ey = polar(rr + (-1 if rr < 50 else 1) * 8, a)
            parts.append((rod((sx, sy, zc + 4.2), (ex, ey, zc + 4.2), 3.1, 16), GOLD))
        # XIAO between sectors
        bx, by = polar(60, a + 22.5); rb = math.radians(a + 22.5)
        parts.append((box(21, 17.5, 1.2, bx, by, zc + 9.0, rb), PCB_B))
        parts.append((box(11, 10, 2.2, *polar(62, a + 22.5), zc + 10.8, rb), SILVER))
        parts.append((box(7.5, 9, 3.2, *polar(48, a + 22.5), zc + 11.2, rb), SILVER))
    # hubs + buck in the middle
    parts.append((box(56, 40, 1.6, 0, 0, zc + 3, 0.3), PCB_G))
    for j in range(3):
        parts.append((box(14, 13, 6, -18 + 18 * j, 12, zc + 7, 0.3), SILVER))
    parts.append((box(56, 40, 1.6, 0, 0, zc + 16, 0.3), PCB_G))
    for j in range(3):
        parts.append((box(14, 13, 6, -18 + 18 * j, -12, zc + 20, 0.3), SILVER))
    shell = C.shell()
    if cut: shell = diff(shell, wedge(-100, 6))
    return parts, shell

def arrow(z_of_r):
    # small embossed FRONT arrow on the top, pointing +x
    from shapely.geometry import Polygon
    pts = [(128, 0), (108, 11), (108, 4), (88, 4), (88, -4), (108, -4), (108, -11)]
    m = trimesh.creation.extrude_polygon(Polygon(pts), 1.0)
    m.apply_translation([0, 0, float(z_of_r(120)) - 0.2]); return m

def puck_parts(cut=False):
    C = Puck; parts = []
    parts.append((C.base(), Mat((0.16, 0.16, 0.17), spec=0.1, smooth=False)))
    can = union([C.can_frame(), C.can_lid()])
    if cut: can = diff(can, wedge(140, 230))
    parts.append((can, COPPER))
    zc = C.BASE_T + C.CAN_H / 2
    for k in range(8):
        x, y = polar(C.dip_r(), 45 * k)
        parts.append((cyl(0.75, zc - C.DIP / 2, zc - 1.0, x, y, 12), BRASS))       # lower arm (to the shield)
        parts.append((cyl(0.75, zc + 1.0, zc + C.DIP / 2, x, y, 12), BRASS))       # upper arm (to the centre pin)
        ix, iy = polar(C.can_apothem() + 0.2, 45 * k); ox, oy = polar(C.dip_r() - 1.0, 45 * k)
        parts.append((rod((ox, oy, zc), (ix, iy, zc), 1.25, 12), COAX))            # coax straight into the can
    if cut:   # electronics visible through the cut (simplified)
        z1 = C.BASE_T + 4
        parts.append((box(70, 44, 1.6, 0, 0, z1 + 1, 0.4), PCB_G))
        for j in range(3): parts.append((box(14, 13, 6, -18 + 18 * j, 10, z1 + 5, 0.4), SILVER))
        z2 = C.BASE_T + 26
        parts.append((cyl(56, z2 - 1.2, z2, sections=8), Mat((0.25, 0.25, 0.27), spec=0.1, smooth=False)))
        for k in range(8):
            a = 45 * k; rot = math.radians(a)
            parts.append((box(30, 22, 6.5, *polar(34, a), z2 + 3.3, rot), SILVER))
            sx, sy = polar(50.5, a); ex, ey = polar(57, a)
            parts.append((rod((sx, sy, z2 + 3), (ex, ey, z2 + 3), 3.1, 14), GOLD))
            parts.append((box(21, 17.5, 1.2, *polar(40, a + 22.5), z1 + 14, math.radians(a + 22.5)), PCB_B))
    dome = C.radome()
    if cut: dome = diff(dome, wedge(135, 235))
    return parts, dome

def dash_context():
    from shapely.geometry import Polygon
    parts = []
    dashmat = Mat((0.21, 0.21, 0.22), spec=0.06, shin=10, smooth=False)
    parts.append((box(1100, 1060, 10, -290, 270, -5.0), dashmat))            # dash top, x -840..260, y -260..800
    ang = math.radians(27); L = 900
    g = box(L, 1060, 4, 0, 0, 0)                                              # windshield (bright: daylight through it)
    g.apply_transform(trimesh.transformations.rotation_matrix(ang, [0, 1, 0]))
    g.apply_translation([260 - L / 2 * math.cos(ang), 270, L / 2 * math.sin(ang) + 2])
    parts.append((g, Mat((0.80, 0.86, 0.92), spec=0.3, shin=200, smooth=False, emit=(0.74, 0.80, 0.87), occluder=False)))
    frit = box(80, 1060, 5, 0, 0, 0)
    frit.apply_transform(trimesh.transformations.rotation_matrix(ang, [0, 1, 0]))
    frit.apply_translation([260 - 40 * math.cos(ang), 270, 40 * math.sin(ang) + 4])
    parts.append((frit, Mat((0.04, 0.04, 0.05), spec=0.5, shin=80, smooth=False, occluder=False)))
    pil = box(L, 90, 40, 0, 0, 0)                                              # A-pillar trim on the right
    pil.apply_transform(trimesh.transformations.rotation_matrix(ang, [0, 1, 0]))
    pil.apply_translation([260 - L / 2 * math.cos(ang), -300, L / 2 * math.sin(ang) + 18])
    parts.append((pil, Mat((0.12, 0.12, 0.13), spec=0.1, smooth=False)))
    parts.append((box(18, 980, 3, 236, 290, 0.6), Mat((0.05, 0.05, 0.05), spec=0.1, smooth=False)))  # defrost vent strip
    parts.append((box(1100, 40, 130, -290, -285, 55), Mat((0.13, 0.13, 0.14), spec=0.05, smooth=False)))  # door top trim
    sw = box(1100, 6, 700, -290, -300, 470)
    parts.append((sw, Mat((0.8, 0.85, 0.9), spec=0.2, smooth=False, emit=(0.70, 0.76, 0.83), occluder=False)))  # side glass
    # passenger airbag door + its path to the windshield (keep-out), outlined in red, inboard of the puck
    seam = Mat((0.62, 0.16, 0.14), spec=0.05, smooth=False)
    x0, x1, y0, y1 = -170, 232, 150, 520
    for sx, sy, cx, cy in ((x1 - x0, 3, (x0 + x1) / 2, y0), (x1 - x0, 3, (x0 + x1) / 2, y1),
                           (3, y1 - y0, x0, (y0 + y1) / 2), (3, y1 - y0, x1, (y0 + y1) / 2)):
        parts.append((box(sx, sy, 0.6, cx, cy, 0.3), seam))
    return parts

if __name__ == "__main__" and sys.argv[1].startswith("C_"):
    render_rect(sys.argv[1], (1400, 1000) if len(sys.argv) < 3 else tuple(map(int, sys.argv[2].split("x"))))
elif __name__ == "__main__":
    which = sys.argv[1]; size = (1400, 1000) if len(sys.argv) < 3 else tuple(map(int, sys.argv[2].split("x")))
    OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "renders") + os.sep
    if which in ("A_ext", "A_cut"):
        cut = which == "A_cut"
        parts, shell = slim_parts(cut)
        paint = Mat((0.36, 0.37, 0.39), spec=0.55, shin=90)          # grey roof paint
        shellmat = Mat((0.40, 0.41, 0.43), spec=0.75, shin=110)       # body colour, glossier
        scene = [(roof_patch(), paint), (sunroof(), Mat((0.05, 0.06, 0.08), spec=1.0, shin=60, smooth=False))]
        pod = [(shell, shellmat), (arrow(Slim.outer_z), Mat((0.42, 0.43, 0.45), spec=0.4))]
        if cut: pod += parts
        for m, _ in pod: m.apply_translation([0, 0, -2.0])
        scene += pod
        eye = (-760, -820, 470) if not cut else (250, -330, 330)
        tgt = (60, 0, 8) if not cut else (60, -70, 8)
        render(scene, eye, tgt, OUT + f"{which}.png", size=size, fov=30 if not cut else 40, key=(0.3, -0.6, 1.0))
    else:
        cut = which == "B_cut"
        parts, dome = puck_parts(cut)
        scene = dash_context() + [(dome, Mat((0.34, 0.34, 0.35), spec=0.15, shin=25))] + parts
        eye = (-640, 230, 340) if not cut else (-420, -40, 300)
        tgt = (30, 10, 35) if not cut else (0, 0, 26)
        render(scene, eye, tgt, OUT + f"{which}.png", size=size, fov=38 if not cut else 34, key=(0.6, 0.3, 1.0),
               bg=((0.92, 0.93, 0.95), (0.78, 0.80, 0.84)))

# ---------------------------------------------------------------- v2.3 rectangular pod with two thermal cameras
def rect_parts(cut=False):
    from geom_rect import Rect, dome
    C = Rect; zc = C.z_cu(); parts = []
    parts.append((C.tray(holes=False), PLASTIC_T))
    cu = dome(C.A - 22, C.B - 22, C.N, C.CU, 400, zc - C.CU, nr=10)
    parts.append((cu, COPPER))
    for (x, y) in C.mag_points():
        parts.append((cyl(21.5, 0.0, 6.0, x, y, 48), RUBBER))
    for k, i, x, y, h in C.elements():
        parts.append((cyl(C.ROD_R, zc, zc + h, x, y, 14), BRASS))
    for k in range(8):
        a = 45 * k
        p = polar(C.R0 + S, a); q = polar(72, a)
        parts.append((rod((p[0], p[1], zc + 1.3), (q[0], q[1], zc + 1.3), 1.25, 10), COAX))
        cx, cy = polar(53, a); rot = math.radians(a)
        parts.append((box(36, 27, 1.6, cx, cy, zc + 1.6, rot), PCB_B))
        parts.append((box(30, 22, 6.5, cx, cy, zc + 5.6, rot), SILVER))
        for rr in (34.5, 71.5):
            sx, sy = polar(rr, a); ex, ey = polar(rr + (-1 if rr < 50 else 1) * 8, a)
            parts.append((rod((sx, sy, zc + 4.2), (ex, ey, zc + 4.2), 3.1, 16), GOLD))
        bx, by = polar(60, a + 22.5); rb = math.radians(a + 22.5)
        parts.append((box(21, 17.5, 1.2, bx, by, zc + 9.0, rb), PCB_B))
        parts.append((box(11, 10, 2.2, *polar(62, a + 22.5), zc + 10.8, rb), SILVER))
    parts.append((box(56, 40, 1.6, 0, 0, zc + 3, 0.3), PCB_G))
    for j in range(3): parts.append((box(14, 13, 6, -18 + 18 * j, 12, zc + 7, 0.3), SILVER))
    parts.append((box(56, 40, 1.6, 0, 0, zc + 16, 0.3), PCB_G))
    for j in range(3): parts.append((box(14, 13, 6, -18 + 18 * j, -12, zc + 20, 0.3), SILVER))
    TC = Mat((0.16, 0.22, 0.40), spec=0.35, shin=40, smooth=False)      # TC001 navy body
    MIRROR = Mat((0.92, 0.93, 0.95), spec=1.0, shin=150, metal=True, smooth=False)
    WIN = Mat((0.10, 0.10, 0.12), spec=1.0, shin=120, smooth=False)
    for cam in C.CAMS:
        d = cam["d"]; xo = cam["x_out"]; y = cam["y"]
        xc = xo - d * 35.5
        parts.append((box(71, 42, 14, xc, y, zc + 7.0), TC))
        lx = xo - d * 9
        parts.append((cyl(3.5, zc + 14, zc + 15.2, lx, y, 24), Mat((0.05, 0.05, 0.06), spec=0.8, shin=80)))
        # mirror: 22 x 18 mm plate at 45 deg above the lens, reflective face toward the window
        mp = box(18, 22, 0.8, 0, 0, 0)
        mp.apply_transform(trimesh.transformations.rotation_matrix(math.radians(-45 * d), [0, 1, 0]))
        mp.apply_translation([lx + d * 2, y, zc + 15.2 + 9])
        parts.append((mp, MIRROR))
        # USB-C lead from the camera's inner end toward the hubs
        xi = xo - d * 71
        parts.append((rod((xi, y + 8, zc + 3), (d * 60, y * 0.3 + 8, zc + 3), 1.6, 10), COAX))
    for (x, y, z, yaw) in C.windows():
        dd = 1 if yaw == 0 else -1
        w = rod((x + dd * 0.5, y, z), (x + dd * 2.5, y, z), 12.4, 48)
        parts.append((w, WIN))
    shell = C.shell()
    if cut: shell = diff(shell, wedge(-168, 12, rmax=700))
    return parts, shell

def shark_fin(x_front, x_back):
    """Simple fin on the roof centreline: half-ellipsoid, taller at the front."""
    L = x_front - x_back
    f = trimesh.creation.icosphere(subdivisions=4)
    f.apply_scale([L / 2, 34, 66])
    f.apply_translation([(x_front + x_back) / 2, 0, -2])
    v = f.vertices.copy(); t = (v[:, 0] - x_back) / L          # lean back: lower toward the tail
    v[:, 2] *= 0.55 + 0.45 * np.clip(t, 0, 1)
    f.vertices = v
    return trimesh.boolean.intersection([f, box(L + 20, 90, 120, (x_front + x_back) / 2, 0, 58)], engine="manifold")

def render_rect(which, size):
    import os
    OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "renders") + "/"; os.makedirs(OUT, exist_ok=True)
    cut = which == "C_cut"
    parts, shell = rect_parts(cut)
    paint = Mat((0.36, 0.37, 0.39), spec=0.55, shin=90)
    shellmat = Mat((0.40, 0.41, 0.43), spec=0.75, shin=110)
    scene = [(roof_patch(), paint), (sunroof(), Mat((0.05, 0.06, 0.08), spec=1.0, shin=60, smooth=False)),
             (shark_fin(-340, -510), Mat((0.30, 0.31, 0.33), spec=0.6, shin=90))]
    pod = [(shell, shellmat)]
    if cut: pod += parts
    else: pod += [p for p in parts if p[1].spec >= 1.0 and p[1].color[0] < 0.2]   # windows only
    for m, _ in pod: m.apply_translation([-40.0, 0, -2.0])
    scene += pod
    if which == "C_ext":
        render(scene, (700, -720, 430), (-60, 0, 10), OUT + "rect-pod-on-roof.png", size=size, fov=34, key=(0.3, -0.6, 1.0))
    elif which == "C_rear":
        render(scene, (-1050, -620, 420), (-260, -40, 20), OUT + "rect-pod-rear-camera.png", size=size, fov=34, key=(0.3, -0.6, 1.0))
    else:
        render(scene, (380, -560, 560), (-80, -50, 10), OUT + "rect-pod-cutaway.png", size=size, fov=42, key=(0.3, -0.6, 1.0))
