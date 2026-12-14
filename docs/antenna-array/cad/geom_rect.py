"""Rectangular roof pod (v2.3): 8 monopole Yagis + two thermal cameras looking out through periscope mirrors.
mm, z = 0 on the roof, x forward, y left. Long axis along x (with the wind)."""
import math
import numpy as np
import trimesh
from geom import cyl, box, rod, union, diff, polar, wedge, S, Slim

def superellipse(theta, a, b, n):
    c, s = np.cos(theta), np.sin(theta)
    r = (np.abs(c / a) ** n + np.abs(s / b) ** n) ** (-1.0 / n)
    return r * c, r * s

def dome(a, b, n, H, m, z0=0.0, nr=60, nt=200, rho_pow=0.5):
    """Closed solid: superellipse planform (a, b, n), height z0 + H*(1-rho^m)^0.5 over it, flat bottom at z0."""
    th = np.linspace(0, 2 * np.pi, nt, endpoint=False)
    bx, by = superellipse(th, a, b, n)
    rhos = np.linspace(0, 1, nr) ** rho_pow          # finer rings near the edge
    rhos = 1 - (1 - np.linspace(0, 1, nr)) ** 2.2
    V = [[0, 0, z0 + H]]
    for rh in rhos[1:]:
        z = z0 + H * max(0.0, 1 - rh ** m) ** 0.5
        for j in range(nt): V.append([rh * bx[j], rh * by[j], z])
    top_last = len(V) - nt
    V.append([0, 0, z0])                               # bottom centre
    bc = len(V) - 1
    F = []
    for j in range(nt): F.append([0, 1 + j, 1 + (j + 1) % nt])
    for i in range(len(rhos) - 2):
        b0 = 1 + i * nt; b1 = b0 + nt
        for j in range(nt):
            j2 = (j + 1) % nt
            F += [[b0 + j, b1 + j, b1 + j2], [b0 + j, b1 + j2, b0 + j2]]
    for j in range(nt): F.append([bc, top_last + (j + 1) % nt, top_last + j])
    m_ = trimesh.Trimesh(np.array(V, float), np.array(F))
    m_.fix_normals()
    if m_.volume < 0: m_.invert()
    return m_

class Rect:
    A = 262.0; B = 190.0; N = 10.0; H = 48.0; M = 24.0; WALL = 2.5
    TRAY_Z0 = 2.5; TRAY_T = 4.0; CU = 0.3
    R0 = 86.0; HEIGHTS = Slim.HEIGHTS; ROD_R = 0.75
    # TC001 (71 x 42 x 14 mm) lying flat, long side along x, lens up near its outer end; 45-degree mirror above the lens
    CAMS = [dict(name="front", x_out=243.0, y=0.0, d=+1), dict(name="rear", x_out=-243.0, y=-130.0, d=-1)]   # 12 mm past the Yagi tips
    @classmethod
    def z_cu(c): return c.TRAY_Z0 + c.TRAY_T + c.CU
    @classmethod
    def outer_z(c, x, y):
        rho = (abs(x / c.A) ** c.N + abs(y / c.B) ** c.N) ** (1 / c.N)
        return c.H * max(0.0, 1 - rho ** c.M) ** 0.5
    @classmethod
    def elements(c):
        out = []
        for k in range(8):
            for i, h in enumerate(c.HEIGHTS):
                x, y = polar(c.R0 + i * S, 45 * k); out.append((k, i, x, y, h))
        return out
    @classmethod
    def windows(c):
        """(centre x, y, z, axis yaw) of the two camera windows."""
        return [(248.0, 0.0, 28.0, 0.0), (-248.0, -130.0, 28.0, 180.0)]
    @classmethod
    def shell(c):
        outer = dome(c.A, c.B, c.N, c.H, c.M, 0.0)
        inner = dome(c.A - c.WALL, c.B - c.WALL, c.N, c.H - c.WALL, c.M, -1.0)
        sh = diff(outer, inner)
        cuts = []
        for (x, y, z, yaw) in c.windows():
            d = 1 if yaw == 0 else -1
            cuts.append(rod((x - d * 25, y, z), (x + d * 25, y, z), 9.0, 40))         # 18 mm clear aperture
            cuts.append(rod((x - d * 1.5, y, z), (x + d * 25, y, z), 12.5, 48))       # 25 mm seat for the window
        cuts.append(box(14, 30, 14, -40, -c.B + 3, 0.0))                              # cable exit, right side
        return diff(sh, union(cuts))
    @classmethod
    def mag_points(c):
        pts = [polar(125.0, 22.5 + 45 * k) for k in range(8)]
        pts += [(200.0, 100.0), (200.0, -100.0), (-200.0, 100.0), (-195.0, 30.0)]
        return pts
    @classmethod
    def tray(c, holes=True):
        t = dome(c.A - c.WALL - 1.0, c.B - c.WALL - 1.0, c.N, c.TRAY_T, 400, c.TRAY_Z0, nr=12)
        cuts = []
        for (x, y) in c.mag_points():
            cuts.append(cyl(21.9, c.TRAY_Z0 - 1, c.TRAY_Z0 + 3.5, x, y, 64))
            cuts.append(cyl(2.8, c.TRAY_Z0 - 1, c.TRAY_Z0 + c.TRAY_T + 1, x, y, 16))
        if holes:
            for k, i, x, y, h in c.elements():
                if i == 1: cuts.append(cyl(1.6, c.TRAY_Z0 - 1, c.TRAY_Z0 + c.TRAY_T + 1, x, y, 16))
                else: cuts.append(cyl(0.85, c.TRAY_Z0 + 1, c.TRAY_Z0 + c.TRAY_T + 1, x, y, 16))
        return diff(t, union(cuts))
    @classmethod
    def clearance_report(c):
        rows = []
        for k, i, x, y, h in c.elements():
            if k in (0, 2):
                rows.append((k, i, round(c.outer_z(x, y) - c.WALL - (c.z_cu() + h), 1)))
        for (x, y, z, yaw) in c.windows():
            rows.append(("window", x, y, round(c.outer_z(x, y), 1)))
        return rows

if __name__ == "__main__":
    print(Rect.clearance_report())
    s = Rect.shell(); print("shell", s.is_watertight, s.bounds.round(1).tolist(), round(s.volume / 1000 * 1.07), "g ASA")
    t = Rect.tray(); print("tray", t.is_watertight, t.bounds.round(1).tolist(), round(t.volume / 1000 * 1.07), "g ASA")
