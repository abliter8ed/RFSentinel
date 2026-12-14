"""v3.1 renders: the pod with the two 5 GHz rails (6h), a cutaway, and a whole (generic) sedan with the rails and,
for comparison, the 'maximum' option: 0.93 m Yagis along the roof's side edges.

python3 scenes_v31.py D_ext | D_cut | D_car | D_edges [WxH]   -> renders/v31-*.png
The car is a plain clay-model sedan of about the C7's size, not a model of the real car.
"""
import math, os, sys
import numpy as np, trimesh
from shapely.geometry import Polygon
from geom import box, cyl, rod, diff, union, polar
from render import Mat, render
import scenes as S0

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "renders") + "/"
os.makedirs(OUT, exist_ok=True)

# 24-element rails (nec/nec_rails.py): positions from the reflector and dipole lengths, mm
XS = [0.0, 11.8, 17.0, 30.0, 48.0, 69.6, 88.0, 109.8, 131.4, 151.9, 173.3, 186.9, 210.2, 233.6, 256.9, 280.3,
      303.7, 327.0, 350.4, 373.7, 397.1, 420.4, 443.8, 467.1]
LENS = [25.7, 26.57, 20.99, 19.84, 19.64, 18.75, 18.79, 18.04, 18.41, 18.47, 19.07, 17.76, 17.06, 17.04, 17.03,
        17.01, 16.99, 16.98, 16.96, 16.94, 16.92, 16.91, 16.89, 16.87]
RAIL_Y = 100.0; ZC_ABOVE_CU = 58.3; HALF = 233.55
FIN_W = 12.0; FIN_Z0 = 44.0; FIN_Z1 = 84.0; FIN_L = 486.0

FIN = Mat((0.86, 0.87, 0.88), spec=0.45, shin=70)                 # light ASA, hydrophobic-coated
PAINT = Mat((0.36, 0.37, 0.39), spec=0.55, shin=90)
CLAY = Mat((0.58, 0.59, 0.61), spec=0.35, shin=60)
GLASS = Mat((0.07, 0.08, 0.10), spec=1.0, shin=120, smooth=False)
TYRE = Mat((0.05, 0.05, 0.05), spec=0.08, shin=10)
RIM = Mat((0.70, 0.71, 0.73), spec=0.8, shin=80, metal=True)
GROUND = Mat((0.86, 0.87, 0.89), spec=0.02, shin=5, smooth=False)
TUBE = Mat((0.88, 0.89, 0.90), spec=0.5, shin=80)


def side_extrude(pts_xz, y0, y1):
    """Polygon in (x, z), extruded across y from y0 to y1."""
    m = trimesh.creation.extrude_polygon(Polygon(pts_xz), y1 - y0)
    m.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [1, 0, 0]))   # (x, y, z) -> (x, -z, y)
    m.apply_translation([0, y1, 0])
    return m


def fin(y, cut=False):
    """A slim fin on the shell's top: tapered ends, base sunk into the shell, top flat at FIN_Z1."""
    L = FIN_L / 2
    prof = [(-L, FIN_Z0), (L, FIN_Z0), (L - 14, FIN_Z1 - 6), (L - 26, FIN_Z1), (-L + 26, FIN_Z1), (-L + 14, FIN_Z1 - 6)]
    m = side_extrude(prof, y - FIN_W / 2, y + FIN_W / 2)
    if cut:   # half-section: drop the side facing the camera (-y) so the rods show against the far wall
        m = diff(m, box(FIN_L + 10, 40, 80, 0, y + 2.0 - 20, (FIN_Z0 + FIN_Z1) / 2))
    return m


def rail_parts(zc_cu, sign):
    """Rods, the driven element's gap and the coax for one rail. sign +1: looks ahead (+x), at y = +RAIL_Y."""
    y = sign * RAIL_Y; parts = []
    zc = zc_cu + ZC_ABOVE_CU
    for i, (x, L) in enumerate(zip(XS, LENS)):
        X = sign * (x - HALF)
        if i == 1:   # driven: two arms with a 2 mm gap
            parts.append((cyl(1.0, zc - L / 2, zc - 1.0, X, y, 14), S0.BRASS))
            parts.append((cyl(1.0, zc + 1.0, zc + L / 2, X, y, 14), S0.BRASS))
        else:
            parts.append((cyl(1.0, zc - L / 2, zc + L / 2, X, y, 14), S0.BRASS))
    # spine (printed, holds each rod at its middle)
    parts.append((box(FIN_L - 40, 3.0, 4.0, 0, y + 2.6, zc), Mat((0.75, 0.75, 0.76), spec=0.2, smooth=False)))
    # coax: from the driven gap back past the reflector, then down through the shell
    xd = sign * (XS[1] - HALF); xr = sign * (-HALF - 8)
    parts.append((rod((xd, y - 2.4, zc), (xr, y - 2.4, zc), 1.25, 10), S0.COAX))
    parts.append((rod((xr, y - 2.4, zc), (xr, y - 2.4, zc_cu + 2), 1.25, 10), S0.COAX))
    return parts


def rf_corner(zc_cu, sign):
    """LNA, three 2-way splitters and four XIAO C5s in the corner under a rail's feed: front-right for the rear-
    looking rail (sign -1), rear-left for the forward-looking one (sign +1). Clear of the cameras and of the 2.4 GHz
    diagonal sectors' rods."""
    m = -sign                       # (x, y) as laid out for the front-right group; mirrored through the centre
    z = zc_cu; parts = []
    P = lambda x, y: (m * x, m * y)
    parts.append((box(30, 22, 6.5, *P(218, -108), z + 3.6), S0.SILVER))                       # LNA (filtered)
    for (x, y) in ((218, -80), (218, -58), (186, -58)):                                        # splitters
        parts.append((box(24, 14, 4, *P(x, y), z + 2.4), S0.PCB_G))
        a = P(x + 12, y); b = P(x + 16, y)
        parts.append((rod((a[0], a[1], z + 3), (b[0], b[1], z + 3), 3.1, 12), S0.GOLD))
    for (x, y) in ((186, -82), (186, -104), (158, -82), (158, -104)):                           # XIAO ESP32-C5
        parts.append((box(21, 17.5, 1.2, *P(x, y), z + 6.0), S0.PCB_B))
        parts.append((box(11, 10, 2.2, *P(x + 2, y), z + 7.8), S0.SILVER))
    return parts


def pod_v31(cut=False, with_fins=True):
    """The 6c pod (S0.rect_parts) plus the rails. Returns (parts, shell)."""
    from geom_rect import Rect
    parts, shell = S0.rect_parts(cut)
    zc = Rect.z_cu()
    extra = []
    if with_fins:
        for sign in (1, -1):
            if not (cut and sign == -1):          # the cutaway drops the near (rear-looking) fin to show its rods
                extra.append((fin(sign * RAIL_Y, cut=cut), FIN))
            if cut:
                extra += rail_parts(zc, sign) + rf_corner(zc, sign)
    return parts + extra, shell


def render_pod(which, size):
    cut = which == "D_cut"
    parts, shell = pod_v31(cut)
    shellmat = Mat((0.40, 0.41, 0.43), spec=0.75, shin=110)
    scene = [(S0.roof_patch(), PAINT), (S0.sunroof(), Mat((0.05, 0.06, 0.08), spec=1.0, shin=60, smooth=False)),
             (S0.shark_fin(-340, -510), Mat((0.30, 0.31, 0.33), spec=0.6, shin=90))]
    pod = [(shell, shellmat)]
    if cut: pod += parts
    else: pod += [p for p in parts if (p[1].spec >= 1.0 and p[1].color[0] < 0.2) or p[1] is FIN]
    for m, _ in pod: m.apply_translation([-40.0, 0, -2.0])
    scene += pod
    if not cut:
        render(scene, (760, -820, 520), (-60, 0, 30), OUT + "v31-rails-on-roof.png", size=size, fov=33, key=(0.3, -0.6, 1.0))
    else:
        render(scene, (420, -560, 520), (-70, 0, 40), OUT + "v31-rails-cutaway.png", size=size, fov=42, key=(0.3, -0.6, 1.0))


# ------------------------------------------------------------------------------------------ a plain sedan
ROOF_Z = 1452.0; POD_X = -700.0

def sedan():
    parts = []
    body = [(2465, 330), (2465, 640), (2300, 770), (960, 905), (-1640, 965), (-2300, 990), (-2465, 905),
            (-2465, 360), (-2230, 190), (2230, 190)]
    b = side_extrude(body, -937, 937)
    plan = Polygon([(x, y) for x, y in rounded_rect(4930, 1875, 420)])
    b = trimesh.boolean.intersection([b, trimesh.creation.extrude_polygon(plan, 1200)], engine="manifold")
    for x in (1480, -1435):
        b = diff(b, rod((x, -1000, 345), (x, 1000, 345), 395, 64))
    parts.append((b, CLAY))
    gh = [(960, 905), (300, ROOF_Z - 14), (-300, ROOF_Z), (-1150, ROOF_Z - 8), (-1640, 965)]
    g = side_extrude(gh, -720, 720)
    v = g.vertices.copy(); t = np.clip((v[:, 2] - 905) / (ROOF_Z - 905), 0, 1); v[:, 1] *= 1 - 0.22 * t
    g.vertices = v
    parts.append((g, GLASS))
    # roof skin over the glasshouse top, with the sunroof glass in its front half
    rf = [(330, ROOF_Z - 16), (-300, ROOF_Z + 2), (-1170, ROOF_Z - 6), (-1170, ROOF_Z - 26), (-300, ROOF_Z - 18), (330, ROOF_Z - 34)]
    r = side_extrude(rf, -560, 560)
    parts.append((r, CLAY))
    parts.append((box(600, 820, 3, -60, 0, ROOF_Z + 1.5), GLASS))                             # sunroof, x +240..-360
    # pillars (body colour) and the belt line
    for s in (1, -1):
        parts.append((rod((960, s * 708, 905), (300, s * 556, ROOF_Z - 22), 26, 12), CLAY))  # A
        parts.append((rod((-250, s * 703, 925), (-250, s * 558, ROOF_Z - 20), 24, 12), CLAY))  # B
        parts.append((rod((-1640, s * 708, 965), (-1150, s * 556, ROOF_Z - 20), 40, 12), CLAY))  # C
        parts.append((rod((960, s * 905, 905), (-1640, s * 905, 965), 18, 10), CLAY))
    for x in (1480, -1435):
        for s in (1, -1):
            parts.append((rod((x, s * 690, 345), (x, s * 945, 345), 340, 64), TYRE))
            parts.append((rod((x, s * 940, 345), (x, s * 950, 345), 230, 48), RIM))
    parts.append((box(14000, 14000, 2, 0, 0, -1), GROUND))
    return parts


def rounded_rect(L, W, r, n=12):
    pts = []
    for cx, cy, a0 in ((L / 2 - r, W / 2 - r, 0), (-L / 2 + r, W / 2 - r, 90), (-L / 2 + r, -W / 2 + r, 180), (L / 2 - r, -W / 2 + r, 270)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n); pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def edge_yagi(sign):
    """0.93 m Yagi in a 25 mm tube on three feet, along a roof side edge. sign +1: left, looks ahead."""
    y = sign * 515.0; zt = ROOF_Z + 58.0; x1 = 300.0; x0 = x1 - 960.0
    parts = [(rod((x0, y, zt), (x1, y, zt), 12.5, 32), TUBE)]
    parts.append((trimesh.creation.icosphere(2, 12.5).apply_translation([x1, y, zt]), TUBE))
    parts.append((trimesh.creation.icosphere(2, 12.5).apply_translation([x0, y, zt]), TUBE))
    for xf in (x0 + 80, (x0 + x1) / 2, x1 - 80):
        parts.append((cyl(7, ROOF_Z - 30, zt - 10, xf, y, 20), TUBE))
        parts.append((cyl(22, ROOF_Z - 30, ROOF_Z + 4, xf, y, 32), S0.RUBBER))               # magnet foot
    return parts


def render_car(which, size):
    scene = sedan()
    parts, shell = pod_v31(cut=False, with_fins=(which == "D_car"))
    pod = [(shell, Mat((0.40, 0.41, 0.43), spec=0.75, shin=110))]
    pod += [p for p in parts if (p[1].spec >= 1.0 and p[1].color[0] < 0.2) or p[1] is FIN]
    for m, _ in pod: m.apply_translation([POD_X, 0, ROOF_Z])
    scene += pod
    fin_ = S0.shark_fin(-340, -510)
    fin_.apply_translation([POD_X - 300 + 40, 0, ROOF_Z - 4])
    scene.append((fin_, Mat((0.30, 0.31, 0.33), spec=0.6, shin=90)))
    if which == "D_edges":
        scene += edge_yagi(1) + edge_yagi(-1)
        render(scene, (3400, -4000, 4200), (100, 0, 900), OUT + "v31-max-roof-edge-yagis.png", size=size, fov=36, key=(0.4, -0.5, 1.0))
    else:
        render(scene, (3400, -4000, 4200), (100, 0, 900), OUT + "v31-rails-on-car.png", size=size, fov=36, key=(0.4, -0.5, 1.0))


if __name__ == "__main__":
    which = sys.argv[1]; size = (1400, 1000) if len(sys.argv) < 3 else tuple(map(int, sys.argv[2].split("x")))
    if which in ("D_ext", "D_cut"): render_pod(which, size)
    else: render_car(which, size)
