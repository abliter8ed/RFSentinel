"""v4 (6i) mock-up: the roof-rack array on a plain clay stand-in sedan whose roof follows the C7 S6's curve.

python3 scenes_v4.py car | close | top | drawing [WxH]   -> renders/v4-*.png (top and drawing get labels)

Roof line (from a side photo, scaled to the S6's 1,440 mm): windshield top to rear-window top about 1.30 m, high
point 585 mm behind the windshield top, 45 mm above the windshield end and 70 mm above the rear end; about 48 mm
of crown across the 1.12 m between the door frames (assumed). Crossbars where Thule kit 145083 (A6 4-dr sedan
2011-18, Evo Clamp) puts them: front bar 270 mm behind the windshield top, 720 mm spread, feet 1,056 / 1,041 mm
apart, 1,350 mm WingBar Evo bars; 60 kg including the 7 kg rack. On the rack, everything sits on one level datum:
- two 1.1 m Yagis stacked 150 mm apart in one 18 mm fin each way (the forward pair on the left, y = +230),
- four 24-element rails-type Yagis in 12 mm fins at the corners, aimed 15 degrees off ahead and behind,
- the 6c pod (2.4 GHz ring, cameras, receivers) in the middle on two rails.
The body is a generic clay sedan, not the real car's shape beyond the roof line.
"""
import math, os, sys
import numpy as np, trimesh
from shapely.geometry import Polygon
from PIL import Image, ImageDraw, ImageFont
from geom import box, cyl, rod, diff
from render import Mat, render, look_at
import scenes as S0
import scenes_v31 as V31

OUT = V31.OUT

# ------------------------------------------------------------------------------------------- the roof
X_WS, X_PEAK, X_RW = 173.0, -412.0, -1129.0          # windshield top, high point, rear-window top (car centred)
Z_PEAK, DZ_F, DZ_R = 1440.0, 45.0, 70.0
CROWN, HALF_W = 48.0, 560.0


def zc(x):
    """Roof height on the centre line."""
    x = np.asarray(x, float)
    return np.where(x >= X_PEAK, Z_PEAK - DZ_F * ((x - X_PEAK) / (X_WS - X_PEAK)) ** 2,
                    Z_PEAK - DZ_R * ((x - X_PEAK) / (X_RW - X_PEAK)) ** 2)


def roof(x, y):
    return zc(x) - CROWN * (np.asarray(y, float) / HALF_W) ** 2


def sheet(x0, x1, y0, y1, nx, ny, top, thick):
    """Closed slab whose top follows top(x, y)."""
    xs = np.linspace(x0, x1, nx); ys = np.linspace(y0, y1, ny)
    X, Y = np.meshgrid(xs, ys, indexing="ij"); Zt = top(X, Y)
    n = nx * ny
    V = np.vstack([np.c_[X.ravel(), Y.ravel(), Zt.ravel()], np.c_[X.ravel(), Y.ravel(), (Zt - thick).ravel()]])
    idx = lambda i, j: i * ny + j
    F = []
    for i in range(nx - 1):
        for j in range(ny - 1):
            a, b, c, d = idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1)
            F += [[a, b, c], [a, c, d], [n + a, n + c, n + b], [n + a, n + d, n + c]]
    ring = ([idx(i, 0) for i in range(nx)] + [idx(nx - 1, j) for j in range(1, ny)] +
            [idx(i, ny - 1) for i in range(nx - 2, -1, -1)] + [idx(0, j) for j in range(ny - 2, -1, -1)])
    for p, q in zip(ring, ring[1:] + ring[:1]):
        F += [[p, q, n + q], [p, n + q, n + p]]
    m = trimesh.Trimesh(V, np.array(F), process=True); trimesh.repair.fix_normals(m)
    return m


def sedan_s6():
    parts = []
    body = [(2465, 330), (2465, 640), (2330, 760), (1100, 985), (-1760, 1060), (-2330, 1085), (-2465, 1000),
            (-2465, 360), (-2230, 190), (2230, 190)]
    b = V31.side_extrude(body, -937, 937)
    plan = Polygon(V31.rounded_rect(4930, 1874, 420))
    b = trimesh.boolean.intersection([b, trimesh.creation.extrude_polygon(plan, 1300)], engine="manifold")
    for x in (1480, -1435):
        b = diff(b, rod((x, -1000, 345), (x, 1000, 345), 395, 64))
    parts.append((b, V31.CLAY))
    xs = np.linspace(X_WS, X_RW, 40)
    gh = [(1100, 985)] + [(x, float(zc(x)) - 52) for x in xs] + [(-1760, 1060)]
    g = V31.side_extrude(gh, -715, 715)
    v = g.vertices.copy(); t = np.clip((v[:, 2] - 985) / (Z_PEAK - 52 - 985), 0, 1); v[:, 1] *= 1 - 0.235 * t
    g.vertices = v
    parts.append((g, V31.GLASS))
    parts.append((sheet(X_RW - 6, X_WS + 6, -HALF_W, HALF_W, 60, 41, roof, 24), V31.CLAY))           # roof skin
    parts.append((sheet(X_WS - 670, X_WS - 110, -410, 410, 30, 31, lambda X, Y: roof(X, Y) + 1.2, 2),
                  Mat((0.05, 0.06, 0.08), spec=1.0, shin=60, smooth=False)))                         # sunroof
    for s in (1, -1):
        e = s * (HALF_W - 4)
        parts.append((rod((1100, s * 722, 985), (X_WS, e, float(roof(X_WS, e)) - 8), 26, 12), V31.CLAY))   # A
        parts.append((rod((-330, s * 715, 1010), (-330, e, float(roof(-330, e)) - 8), 24, 12), V31.CLAY))  # B
        parts.append((rod((-1760, s * 715, 1060), (X_RW, e, float(roof(X_RW, e)) - 8), 40, 12), V31.CLAY))  # C
        parts.append((rod((1100, s * 905, 985), (-1760, s * 905, 1060), 18, 10), V31.CLAY))
    for x in (1480, -1435):
        for s in (1, -1):
            parts.append((rod((x, s * 690, 345), (x, s * 945, 345), 340, 64), V31.TYRE))
            parts.append((rod((x, s * 940, 345), (x, s * 950, 345), 230, 48), V31.RIM))
    parts.append((box(30000, 30000, 2, 0, 0, -1), V31.GROUND))
    sf = S0.shark_fin(-985, -1125); sf.apply_translation([0, 0, float(zc(-1055)) - 4])
    parts.append((sf, Mat((0.30, 0.31, 0.33), spec=0.6, shin=90)))
    return parts


# ------------------------------------------------------------------------------------------- the rack
X_FB = X_WS - 270.0; X_RB = X_FB - 720.0; X_MID = (X_FB + X_RB) / 2       # -97, -817, -457
FEET_Y = {X_FB: 528.0, X_RB: 520.5}
BAR_CLEAR, BAR_T, BAR_W, BAR_L = 30.0, 25.0, 79.0, 1350.0
bar_bot = lambda x: float(zc(x)) + BAR_CLEAR
bar_top = lambda x: bar_bot(x) + BAR_T
Z_D = bar_top(X_FB) + 35.0                       # level datum on top of the rails and fin brackets
SHIM = bar_top(X_FB) - bar_top(X_RB)             # extra height under everything at the rear bar
BAR = Mat((0.20, 0.21, 0.23), spec=0.6, shin=80)
FOOT = Mat((0.09, 0.09, 0.10), spec=0.25, shin=30)
ALU = Mat((0.72, 0.73, 0.75), spec=0.6, shin=60, metal=True, smooth=False)
SPINE = Mat((0.75, 0.75, 0.76), spec=0.2, smooth=False)
FINM = V31.FIN


def wingbar(x):
    ts = np.linspace(0, 2 * np.pi, 48, endpoint=False)
    zb = bar_bot(x)
    pts = [(x + BAR_W / 2 * math.cos(t), zb + BAR_T / 2 + BAR_T / 2 * math.sin(t) * (1.0 if math.cos(t) > 0 else 0.6 + 0.4 * (1 + math.cos(t))))
           for t in ts]
    return V31.side_extrude(pts, -BAR_L / 2, BAR_L / 2)


def foot(x, y):
    """Clamp foot: a tapered tower from the door frame up to the bar, and the clamp over the frame."""
    zb, zt = float(roof(x, y)), bar_bot(x) + 4
    s = 1 if y > 0 else -1
    lo = [(x - 55, y - 32, zb), (x + 55, y - 32, zb), (x + 55, y + 32, zb), (x - 55, y + 32, zb)]
    hi = [(x - 42, y - 22, zt), (x + 42, y - 22, zt), (x + 42, y + 22, zt), (x - 42, y + 22, zt)]
    tower = trimesh.convex.convex_hull(np.array(lo + hi))
    clamp = box(70, 10, 46, x, y + s * 40, zb - 12)
    return [(tower, FOOT), (clamp, FOOT)]


def rack():
    parts = []
    for x, yf in FEET_Y.items():
        parts.append((wingbar(x), BAR))
        for s in (1, -1):
            parts += foot(x, s * yf)
    # four longitudinal rails (20 x 30 mm) on brackets: inner pair carries the pod, outer pair the corner fins
    for y in (-400, -120, 120, 400):
        parts.append((box(-X_RB + X_FB + 120, 30, 20, X_MID, y, Z_D - 10), ALU))
        for x in (X_FB, X_RB):
            parts.append((box(44, 30, Z_D - 20 - bar_top(x), x, y, (Z_D - 20 + bar_top(x)) / 2), ALU))
    for y in (-230, 230):                         # brackets for the stacked fins
        for x in (X_FB, X_RB):
            parts.append((box(60, 34, Z_D - bar_top(x), x, y, (Z_D + bar_top(x)) / 2), ALU))
    return parts


# ------------------------------------------------------------------------------------------- antennas
XS_L = V31.XS + [467.1 + 23.35 * k for k in range(1, 28)]        # 51 elements over 1,098 mm
LENS_L = V31.LENS + [16.87 - 0.01 * k for k in range(1, 28)]
CF_L, CF_H, CF_W = 1150.0, 250.0, 18.0                            # stacked fin
Z_LO, Z_HI = 62.0, 212.0                                          # boom heights above the datum (150 mm apart)
KF_L, KF_H, KF_W = 486.0, 72.0, 12.0                              # corner fin
Z_K = 46.0


def fin_shape(L, H, W, chamfer, cut=0):
    """Fin along +x centred on the origin, base at z = 0. cut = +1 / -1: drop that side (local y), keeping a
    2.5 mm far wall, to show what's inside."""
    a = L / 2
    prof = [(-a, 0), (a, 0), (a - chamfer[0], H * 0.72), (a - chamfer[1], H), (-a + chamfer[1], H), (-a + chamfer[0], H * 0.72)]
    m = V31.side_extrude(prof, -W / 2, W / 2)
    if cut:
        keep = W / 2 - 2.5
        m = diff(m, box(L + 20, 2 * W, H + 20, 0, cut * (W - keep), H / 2))
    return m


def near_side(yaw):
    """Local side (+1 / -1 in y) that faces a camera on the car's right (-y)."""
    return -1 if math.cos(math.radians(yaw)) > 0 else 1


def place(m, x, y, yaw_deg, z=0.0):
    m.apply_transform(trimesh.transformations.rotation_matrix(math.radians(yaw_deg), [0, 0, 1]))
    m.apply_translation([x, y, z]); return m


def yagi(xs, lens, zc_, far=1):
    """Rods, spine, LNA and coax of one Yagi along +x in fin coordinates, reflector at -xs[-1]/2; far: the side
    (local y) the spine and LNA sit on."""
    parts = []; x0 = -xs[-1] / 2
    for i, (x, L) in enumerate(zip(xs, lens)):
        X = x0 + x
        if i == 1:
            parts.append((cyl(1.0, zc_ - L / 2, zc_ - 1.0, X, 0, 12), S0.BRASS))
            parts.append((cyl(1.0, zc_ + 1.0, zc_ + L / 2, X, 0, 12), S0.BRASS))
        else:
            parts.append((cyl(1.0, zc_ - L / 2, zc_ + L / 2, X, 0, 12), S0.BRASS))
    parts.append((box(xs[-1] + 20, 3.0, 4.0, 0, far * 2.6, zc_), SPINE))
    parts.append((box(26, 6, 14, x0 - 2, far * 3.2, zc_ - 22), S0.SILVER))                  # LNA at the feed
    parts.append((rod((x0 + xs[1], far * 1.2, zc_), (x0 - 2, far * 3.2, zc_ - 15), 1.25, 8), S0.COAX))
    parts.append((rod((x0 - 2, far * 3.2, zc_ - 29), (x0 - 2, far * 3.2, 4), 1.25, 8), S0.COAX))
    return parts


def stacked_fin(sign, cut=False, rods=False):
    """sign +1: the forward pair at y = +230; -1: the rear pair at y = -230."""
    y = 230.0 * sign; yaw = 0.0 if sign > 0 else 180.0; ns = near_side(yaw)
    out = [(fin_shape(CF_L, CF_H, CF_W, (20, 95), ns if cut else 0), FINM)]
    if rods:
        out += yagi(XS_L, LENS_L, Z_LO, -ns) + yagi(XS_L, LENS_L, Z_HI, -ns)
    return [(place(m, X_MID, y, yaw, Z_D), mat) for m, mat in out]


CORNERS = {"FL": (X_FB - 90, 400.0, 15.0), "FR": (X_FB - 90, -400.0, -15.0),
           "RL": (X_RB + 90, 400.0, 165.0), "RR": (X_RB + 90, -400.0, 195.0)}


def corner_fin(name, cut=False, rods=False):
    x, y, yaw = CORNERS[name]; ns = near_side(yaw)
    out = [(fin_shape(KF_L, KF_H, KF_W, (12, 30), ns if cut else 0), FINM)]
    if rods:
        out += yagi(V31.XS, V31.LENS, Z_K, -ns)
    return [(place(m, x, y, yaw, Z_D), mat) for m, mat in out]


def pod():
    parts, shell = V31.pod_v31(cut=False, with_fins=False)
    p = [(shell, Mat((0.40, 0.41, 0.43), spec=0.75, shin=110))]
    p += [q for q in parts if q[1].spec >= 1.0 and q[1].color[0] < 0.2]
    for m, _ in p: m.apply_translation([X_MID, 0, Z_D])
    return p


def array(cut=(), rods=()):
    parts = rack() + pod()
    for s, nm in ((1, "F0"), (-1, "R0")):
        parts += stacked_fin(s, cut=nm in cut, rods=nm in rods)
    for nm in CORNERS:
        parts += corner_fin(nm, cut=nm in cut, rods=nm in rods)
    return parts


# ------------------------------------------------------------------------------------------- views + labels
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def project(P, eye, target, size, fov):
    e, f, r, u = look_at(eye, target)
    d = np.asarray(P, float) - e
    tanh = math.tan(math.radians(fov) / 2); W, H = size
    xi = (d @ r) / (d @ f) / (tanh * W / H); yi = (d @ u) / (d @ f) / tanh
    return ((xi + 1) / 2 * W, (1 - yi) / 2 * H)


def label(img, items, size_px=22):
    d = ImageDraw.Draw(img, "RGBA"); f = ImageFont.truetype(FONT, size_px)
    for kind, *a in items:
        if kind == "line":
            (p, q, col) = a; d.line([p, q], fill=col, width=3)
        elif kind == "text":
            (p, s, col) = a
            w, h = d.textbbox((0, 0), s, font=f)[2:]
            d.rectangle([p[0] - 6, p[1] - 4, p[0] + w + 6, p[1] + h + 6], fill=(255, 255, 255, 215))
            d.text(p, s, font=f, fill=col)
        elif kind == "poly":
            (pts, col) = a; d.polygon(pts, fill=col)
    return img


def main(which, size):
    scene = sedan_s6()
    if which == "car":
        scene += array()
        render(scene, (4300, -4700, 3500), (-150, 0, 950), OUT + "v4-rack-on-car.png", size=size, fov=34, key=(0.4, -0.5, 1.0))
    elif which == "close":
        scene += array(cut=("R0", "FR"), rods=("R0", "FR"))
        render(scene, (1450, -1950, 2400), (-440, -40, 1500), OUT + "v4-rack-closeup.png", size=size, fov=40, key=(0.35, -0.55, 1.0))
    elif which == "top":
        scene += array()
        eye, tgt, fov = (X_MID, -1.0, 21000), (X_MID, 0, 0), 6.6
        out = OUT + "v4-rack-top.png"
        render(scene, eye, tgt, out, size=size, fov=fov, key=(0.3, -0.4, 1.0), edges=0.3)
        z = Z_D + 100
        P = lambda x, y: project((x, y, z), eye, tgt, size, fov)
        beams = [((X_MID + 575, 230), 0.0, 13.0, (220, 50, 30, 95)), ((X_MID - 575, -230), 180.0, 13.0, (220, 50, 30, 95))]
        for nm, (x, y, yaw) in CORNERS.items():
            tip = (x + 243 * math.cos(math.radians(yaw)), y + 243 * math.sin(math.radians(yaw)))
            beams.append((tip, yaw, 20.0, (40, 90, 210, 80)))
        items = []
        for (x, y), yaw, w, col in beams:
            R = 6000.0
            pts = [P(x, y)] + [P(x + R * math.cos(math.radians(yaw + a)), y + R * math.sin(math.radians(yaw + a)))
                               for a in np.linspace(-w / 2, w / 2, 9)]
            items.append(("poly", pts, col))
        img = label(Image.open(out).convert("RGB"), items)
        red, blue = (170, 30, 20, 255), (25, 60, 150, 255)
        W, H = size
        img = label(img, [
            ("text", (W - 150, H // 2 - 22), "ahead →", (40, 40, 40, 255)),
            ("text", (24, H // 2 - 22), "← behind", (40, 40, 40, 255)),
            ("text", (24, 24), "red: stacked pairs, 13° beams straight ahead and behind", red),
            ("text", (24, H - 58), "blue: corner antennas, 20° beams aimed 15° to each side", blue),
        ], size_px=max(16, W // 58))
        img.save(out, optimize=True)


def drawing(size):
    """Side and front elevations with dimensions, to scale (mm), as one PNG."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon as MPoly, Ellipse, Rectangle, FancyBboxPatch
    W, H = size
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100)
    axs = fig.add_axes([0.02, 0.45, 0.96, 0.50]); axf = fig.add_axes([0.12, 0.0, 0.76, 0.40])
    clay, dark, fin_c, blue, red = "#8f9196", "#24262b", "#d9dadc", "#1f4fa0", "#b22a1d"

    def dim(ax, p, q, text, off=(0, 0), col=blue, fs=11):
        ax.annotate("", p, q, arrowprops=dict(arrowstyle="<->", color=col, lw=1.2))
        ax.text((p[0] + q[0]) / 2 + off[0], (p[1] + q[1]) / 2 + off[1], text, color=col, fontsize=fs,
                ha="center", va="center", bbox=dict(fc="white", ec="none", pad=1.5))

    # ---- side elevation (front of the car to the right)
    ax = axs
    xs = np.linspace(X_RW, X_WS, 200)
    ax.plot(xs, zc(xs), color=clay, lw=3.5, solid_capstyle="round")
    ax.plot(xs, zc(xs) - CROWN, color=clay, lw=1.2, ls="--")
    ax.plot([X_WS, X_WS + 640], [float(zc(X_WS)), float(zc(X_WS)) - 247], color=dark, lw=3)          # windshield
    ax.plot([X_RW, X_RW - 470], [float(zc(X_RW)), float(zc(X_RW)) - 230], color=dark, lw=3)          # rear window
    sx = np.linspace(X_WS - 670, X_WS - 110, 50); ax.plot(sx, zc(sx) + 2, color=dark, lw=5)          # sunroof
    fx = np.linspace(-1125, -985, 30); ax.fill_between(fx, zc(fx), zc(fx) + 62 * np.sqrt(np.clip(1 - ((fx + 1055) / 70) ** 2, 0, 1)), color="#4a4c52")
    for x in (X_FB, X_RB):
        zb = float(zc(x)) - CROWN * (FEET_Y[x] / HALF_W) ** 2
        ax.add_patch(MPoly([(x - 55, zb), (x + 55, zb), (x + 42, bar_bot(x)), (x - 42, bar_bot(x))], color="#3a3c40", alpha=0.45))
        ax.add_patch(Ellipse((x, bar_bot(x) + BAR_T / 2), BAR_W, BAR_T, color=dark))
        ax.add_patch(Rectangle((x - 30, bar_top(x)), 60, Z_D - bar_top(x), color="#9ea2a8"))
    ax.plot([X_MID - 700, X_MID + 700], [Z_D, Z_D], color="#9ea2a8", lw=1, ls=":")
    a = CF_L / 2
    prof = [(-a, 0), (a, 0), (a - 20, CF_H * 0.72), (a - 95, CF_H), (-a + 95, CF_H), (-a + 20, CF_H * 0.72)]
    ax.add_patch(MPoly([(X_MID + p, Z_D + q) for p, q in prof], fc=fin_c, ec="#6d7076", lw=1.2))
    for zb_ in (Z_LO, Z_HI):
        x0 = X_MID - XS_L[-1] / 2
        ax.plot([x0, x0 + XS_L[-1]], [Z_D + zb_] * 2, color="#9a9ca0", lw=1)
        for x, L in zip(XS_L, LENS_L):
            ax.plot([x0 + x] * 2, [Z_D + zb_ - L / 2, Z_D + zb_ + L / 2], color="#b8892f", lw=1)
    zt = Z_D + CF_H; xr = X_MID - a - 175
    ax.plot([X_PEAK, xr - 20], [Z_PEAK, Z_PEAK], color=red, lw=0.8, ls=":")
    dim(ax, (X_FB, 1318), (X_WS, 1318), "27 cm", off=(0, -26))
    dim(ax, (X_RB, 1318), (X_FB, 1318), "72 cm (rack spread)", off=(0, -26))
    dim(ax, (xr, Z_PEAK), (xr, zt), f"{(zt - Z_PEAK) / 10:.0f} cm above\nthe roof's\nhigh point", off=(-150, 0), col=red, fs=10)
    dim(ax, (X_MID + a + 40, Z_D + Z_LO), (X_MID + a + 40, Z_D + Z_HI), "15 cm", off=(62, 0), col=red)
    dim(ax, (X_MID - a, zt + 34), (X_MID + a, zt + 34), "fins 115 cm", off=(0, 26), col=red)
    ax.text(X_RB - 42, Z_D - 6, f"{SHIM:.0f} mm shim", ha="right", va="top", fontsize=10, color=dark)
    ax.text(X_WS + 30, float(zc(X_WS)) + 26, "windshield top", ha="left", fontsize=10, color=dark)
    ax.text(X_RW - 110, float(zc(X_RW)) + 6, "rear window top", ha="right", va="bottom", fontsize=10, color=dark)
    ax.text(X_PEAK, Z_PEAK - 52, "roof high point", ha="center", va="top", fontsize=10, color=dark)
    ax.text(X_WS - 390, float(zc(X_WS - 390)) - 52, "sunroof", ha="center", va="top", fontsize=10, color=dark)
    ax.text(-1055, float(zc(-1055)) + 78, "shark fin", ha="center", va="bottom", fontsize=10, color=dark)
    ax.text(X_MID + 700, Z_D + 8, "level line", ha="right", va="bottom", fontsize=9, color="#6d7076")
    fig.text(0.04, 0.975, "Side, front to the right: the roof rises 4.5 cm to its high point, then falls 7 cm. "
             "Dashed: the door-frame edge, 4.8 cm lower.", fontsize=12, color=dark, ha="left", va="top")
    ax.set_xlim(X_RW - 560, X_WS + 640); ax.set_ylim(1150, 1850); ax.set_aspect("equal"); ax.axis("off")

    # ---- front elevation at the front bar (seen from ahead: the car's left on the right)
    ax = axf
    ys = np.linspace(-HALF_W, HALF_W, 200); zr = float(zc(X_FB))
    ax.plot(-ys, zr - CROWN * (ys / HALF_W) ** 2, color=clay, lw=3.5)
    for s_ in (1, -1):
        ax.plot([-s_ * HALF_W, -s_ * (HALF_W + 150)], [zr - CROWN, zr - CROWN - 260], color=dark, lw=3)
        yf = FEET_Y[X_FB] * s_; zb = zr - CROWN * (yf / HALF_W) ** 2
        ax.add_patch(MPoly([(-yf - 32, zb), (-yf + 32, zb), (-yf + 22, bar_bot(X_FB)), (-yf - 22, bar_bot(X_FB))], color="#3a3c40"))
    ax.add_patch(FancyBboxPatch((-BAR_L / 2, bar_bot(X_FB)), BAR_L, BAR_T, boxstyle="round,pad=0,rounding_size=10", color=dark))
    ax.add_patch(FancyBboxPatch((-190, Z_D), 380, 48, boxstyle="round,pad=0,rounding_size=14", fc="#5b5e64", ec="none"))
    for yy in (-400, -120, 120, 400):
        ax.add_patch(Rectangle((yy - 15, bar_top(X_FB)), 30, Z_D - bar_top(X_FB), color="#9ea2a8"))
    for yy in (-230, 230):
        ax.add_patch(Rectangle((yy - 17, bar_top(X_FB)), 34, Z_D - bar_top(X_FB), color="#9ea2a8"))
        ax.add_patch(Rectangle((yy - CF_W / 2, Z_D), CF_W, CF_H, fc=fin_c, ec="#6d7076", lw=1))
        for zb_ in (Z_LO, Z_HI):
            ax.plot([yy], [Z_D + zb_], marker="o", ms=3, color="#b8892f")
    for yy in (-400, 400):
        ax.add_patch(Rectangle((yy - KF_W / 2, Z_D), KF_W, KF_H, fc=fin_c, ec="#6d7076", lw=1))
    dim(ax, (-HALF_W - 60, zr - CROWN), (-HALF_W - 60, zr), "4.8 cm\ncrown", off=(-95, 0))
    dim(ax, (0, zr), (0, bar_bot(X_FB)), "", col=blue)
    ax.text(26, (zr + bar_bot(X_FB)) / 2, "3 cm", color=blue, fontsize=10, va="center")
    dim(ax, (-230, Z_D + CF_H + 30), (230, Z_D + CF_H + 30), "46 cm apart", off=(0, 24), col=red)
    ax.text(0, Z_D + 78, "pod", ha="center", fontsize=10, color=dark)
    fig.text(0.04, 0.43, "Front, at the front bar (the car's left on the right): the feet clamp the door frames "
             "106 cm apart;\nstacked fins 46 cm apart, corner fins 80 cm apart, the pod in the middle.", fontsize=12, color=dark,
             ha="left", va="top")
    ax.set_xlim(-760, 760); ax.set_ylim(1300, 1840); ax.set_aspect("equal"); ax.axis("off")
    out = OUT + "v4-rack-drawing.png"
    fig.savefig(out, dpi=100, facecolor="white"); plt.close(fig)
    print("drew", out, flush=True)


if __name__ == "__main__":
    which = sys.argv[1]; size = (1400, 1000) if len(sys.argv) < 3 else tuple(map(int, sys.argv[2].split("x")))
    drawing(size) if which == "drawing" else main(which, size)
