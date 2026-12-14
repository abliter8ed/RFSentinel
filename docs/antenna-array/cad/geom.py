"""Geometry for the two pods (mm). z = 0 is the roof / dash surface. Sector 0 points +x (FRONT)."""
import math
import numpy as np
import trimesh
from shapely.geometry import Polygon

LAM = 299.792458 / 2440.0 * 1000          # 122.9 mm
S = 0.2 * LAM                             # Yagi element spacing, 24.6 mm

def cyl(r, z0, z1, x=0.0, y=0.0, sections=48):
    m = trimesh.creation.cylinder(radius=r, height=z1 - z0, sections=sections)
    m.apply_translation([x, y, (z0 + z1) / 2]); return m

def box(sx, sy, sz, cx=0.0, cy=0.0, cz=0.0, rot=0.0):
    m = trimesh.creation.box(extents=[sx, sy, sz])
    m.apply_transform(trimesh.transformations.rotation_matrix(rot, [0, 0, 1]))
    m.apply_translation([cx, cy, cz]); return m

def rod(p, q, r, sections=16):
    p, q = np.asarray(p, float), np.asarray(q, float)
    m = trimesh.creation.cylinder(radius=r, segment=[p, q], sections=sections); return m

def revolve(profile, sections=180):
    m = trimesh.creation.revolve(np.asarray(profile, float), sections=sections)
    if m.volume < 0: m.invert()
    return m

def wedge(a0, a1, rmax=400, z0=-20, z1=200):
    """Pie wedge between angles a0..a1 (degrees) for cutaways."""
    pts = [(0, 0)] + [(rmax * math.cos(math.radians(a)), rmax * math.sin(math.radians(a)))
                      for a in np.linspace(a0, a1, 24)]
    m = trimesh.creation.extrude_polygon(Polygon(pts), z1 - z0); m.apply_translation([0, 0, z0]); return m

def union(ms): return trimesh.boolean.union(ms, engine="manifold")
def diff(a, b): return trimesh.boolean.difference([a, b], engine="manifold")
def polar(r, deg): return r * math.cos(math.radians(deg)), r * math.sin(math.radians(deg))

# ---------------------------------------------------------------- A: slim roof disc
class Slim:
    R_OUT = 200.0; H_OUT = 42.7; WALL = 2.5
    TRAY_R = 194.0; TRAY_Z0 = 2.5; TRAY_T = 4.0
    GND_R = 175.0; CU = 0.3
    R0 = 86.0                                         # reflector radius (7 x lambda/10)
    HEIGHTS = [30.4, 28.8, 27.0, 26.7]                # reflector, driven, D1, D2 (lambda/4 x 0.990/0.936/0.880/0.870)
    ROD_R = 0.75                                      # 1.5 mm brass rod
    MAG_R = 21.5; MAG_T = 6.0; MAG_RING = 125.0       # 8 rubber-coated 43 mm (1.69 in) magnets, M5, between sectors
    @classmethod
    def z_cu(c): return c.TRAY_Z0 + c.TRAY_T + c.CU
    @classmethod
    def outer_z(c, r):
        x = np.clip(np.asarray(r) / c.R_OUT, 0, 1)
        return c.H_OUT * np.clip(1 - x ** 8.5, 0, 1) ** 0.5
    @classmethod
    def shell(c, n=160):
        rs = np.concatenate([np.linspace(0, 170, 40), np.linspace(170, c.R_OUT, n)[1:]])
        zo = c.outer_z(rs)
        # inner surface: offset along the normal of the outer profile
        dz = np.gradient(zo, rs); nr = -dz / np.sqrt(1 + dz ** 2); nz = 1 / np.sqrt(1 + dz ** 2)
        ri = rs - c.WALL * (-nr) * -1; ri = rs - c.WALL * (dz / np.sqrt(1 + dz ** 2)) * -1
        ri = rs + c.WALL * (dz / np.sqrt(1 + dz ** 2)); zi = zo - c.WALL * nz
        keep = (ri >= 0) & (zi >= 0)
        ri, zi = ri[keep], zi[keep]
        ri[0] = 0.0
        prof = [(0.0, c.H_OUT)] + [(r, z) for r, z in zip(rs[1:], zo[1:])]
        prof += [(c.R_OUT, 0.0), (c.R_OUT - c.WALL, 0.0)]
        inner = [(r, z) for r, z in zip(ri, zi) if r < c.R_OUT - c.WALL - 0.2]
        prof += inner[::-1]
        if prof[-1][0] != 0.0: prof.append((0.0, inner[0][1]))
        m = revolve(prof, 240)
        # cable exit at the back (180 deg): 12 x 7 mm notch in the rim
        notch = box(30, 12, 14, -c.R_OUT + 5, 0, 0.0)
        return diff(m, notch)
    @classmethod
    def inner_clearance(c):
        out = []
        for i, h in enumerate(c.HEIGHTS):
            r = c.R0 + i * S + c.ROD_R
            zo = float(c.outer_z(r)); out.append((round(r, 1), round(c.z_cu() + h, 1), round(zo - c.WALL - (c.z_cu() + h), 1)))
        return out
    @classmethod
    def elements(c):
        """(sector, index, x, y, height) for every rod."""
        out = []
        for k in range(8):
            for i, h in enumerate(c.HEIGHTS):
                x, y = polar(c.R0 + i * S, 45 * k); out.append((k, i, x, y, h))
        return out
    @classmethod
    def tray(c, holes=True):
        t = cyl(c.TRAY_R, c.TRAY_Z0, c.TRAY_Z0 + c.TRAY_T, sections=240)
        cuts = []
        for k in range(8):                                    # magnet pockets from below, 3.5 mm deep
            x, y = polar(c.MAG_RING, 22.5 + 45 * k)
            cuts.append(cyl(c.MAG_R + 0.4, c.TRAY_Z0 - 1, c.TRAY_Z0 + 3.5, x, y, 64))
            cuts.append(cyl(2.8, c.TRAY_Z0 - 1, c.TRAY_Z0 + c.TRAY_T + 1, x, y, 16))   # M5 screw or stud
        if holes:
            for k, i, x, y, h in c.elements():                # rod sockets 3 mm deep (driven: through, for the coax)
                if i == 1: cuts.append(cyl(1.6, c.TRAY_Z0 - 1, c.TRAY_Z0 + c.TRAY_T + 1, x, y, 16))
                else: cuts.append(cyl(0.85, c.TRAY_Z0 + 1, c.TRAY_Z0 + c.TRAY_T + 1, x, y, 16))
            cuts.append(cyl(4.0, c.TRAY_Z0 - 1, c.TRAY_Z0 + c.TRAY_T + 1, *polar(c.TRAY_R - 12, 180), 24))  # cable gland
        return diff(t, union(cuts))

# ---------------------------------------------------------------- B: dash puck
class Puck:
    R_OUT = 93.0; H_OUT = 63.0; WALL = 2.5; FILLET = 14.0
    BASE_T = 3.0
    CAN_RC = 65.0; CAN_H = 55.0                        # octagon, circumradius 65 (120 mm across flats)
    GAP = 18.0; DIP = 54.0                             # dipole 0.44 lambda, 18 mm off each face
    @classmethod
    def can_apothem(c): return c.CAN_RC * math.cos(math.radians(22.5))
    @classmethod
    def dip_r(c): return c.can_apothem() + c.GAP
    @classmethod
    def octagon(c, rc, z0, z1):
        pts = [polar(rc, 22.5 + 45 * k) for k in range(8)]
        m = trimesh.creation.extrude_polygon(Polygon(pts), z1 - z0); m.apply_translation([0, 0, z0]); return m
    @classmethod
    def radome(c, vents=True):
        R, H, t, f = c.R_OUT, c.H_OUT, c.WALL, c.FILLET
        a = np.linspace(0, math.pi / 2, 24)
        outer = [(0.0, H)] + [(R - f + f * math.sin(v), H - f + f * math.cos(v)) for v in a] + [(R, 0.0)]
        fi = f - t
        inner = [(R - t, 0.0)] + [(R - f + fi * math.sin(v), H - f + fi * math.cos(v)) for v in a[::-1]] + [(0.0, H - t)]
        m = revolve(outer + inner, 200)
        if vents:
            cuts = []
            for k in range(24):                                # top ring of 4 mm holes (warm air out)
                cuts.append(cyl(2.0, H - 12, H + 2, *polar(58, 360 / 24 * k), 16))
            for k in range(32):                                # low ring of 4 mm holes in the side (cool air in)
                ang = 360 / 32 * k
                cuts.append(rod((*polar(R - 6, ang), 8.0), (*polar(R + 2, ang), 8.0), 2.0, 16))
            m = diff(m, union(cuts))
        return m
    @classmethod
    def base(c):
        b = cyl(c.R_OUT - c.WALL - 0.3, 0.0, c.BASE_T, sections=200)
        cuts = [cyl(1.0, c.BASE_T - 2.0, c.BASE_T + 1, *polar(c.dip_r(), 45 * k), 16) for k in range(8)]   # dipole foot sockets
        cuts += [cyl(1.7, -1, c.BASE_T + 1, *polar(c.CAN_RC - 12, 22.5 + 90 * k), 16) for k in range(4)]
        return diff(b, union(cuts))
    @classmethod
    def can_frame(c):
        """Printed octagonal box, 1.6 mm walls, open top (lid separate); wrap in copper tape."""
        outer = c.octagon(c.CAN_RC, c.BASE_T, c.BASE_T + c.CAN_H - 1.6)
        inner = c.octagon(c.CAN_RC - 1.6 / math.cos(math.radians(22.5)), c.BASE_T + 1.6, c.BASE_T + c.CAN_H + 1)
        m = diff(outer, inner)
        cuts = []
        zm = c.BASE_T + c.CAN_H / 2
        for k in range(8):                                     # coax entry holes, one per face, at mid-height
            x, y = polar(c.can_apothem(), 45 * k); cuts.append(rod((x * 0.95, y * 0.95, zm), (x * 1.05, y * 1.05, zm), 1.6))
        cuts.append(rod((-c.can_apothem() * 0.9, 18, c.BASE_T + 6), (-c.can_apothem() * 1.1, 18, c.BASE_T + 6), 3.2))  # USB/power
        return diff(m, union(cuts))
    @classmethod
    def can_lid(c):
        return c.octagon(c.CAN_RC, c.BASE_T + c.CAN_H - 1.6, c.BASE_T + c.CAN_H)
