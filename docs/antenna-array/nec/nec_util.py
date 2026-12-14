"""Small PyNEC helpers for the antenna checks (2.44 GHz)."""
import numpy as np
from PyNEC import nec_context
F_MHZ = 2440.0
LAM = 299.792458 / F_MHZ          # metres

class Model:
    def __init__(self):
        self.c = nec_context(); self.g = self.c.get_geometry(); self.tag = 0; self.rp = 0
    def wire(self, p1, p2, segs, rad=0.0005):
        self.tag += 1
        self.g.wire(self.tag, int(segs), p1[0], p1[1], p1[2], p2[0], p2[1], p2[2], rad, 1.0, 1.0)
        return self.tag
    def finish(self, ground=False):
        self.c.geometry_complete(1 if ground else 0)
        if ground: self.c.gn_card(1, 0, 0, 0, 0, 0, 0, 0)
        else: self.c.gn_card(-1, 0, 0, 0, 0, 0, 0, 0)
        self.c.fr_card(0, 1, F_MHZ, 0)
    def feed(self, tag, seg): self.c.ex_card(0, tag, seg, 0, 1.0, 0, 0, 0, 0, 0)
    def load50(self, tag, seg): self.c.ld_card(4, tag, seg, seg, 50.0, 0.0, 0.0)
    def pattern(self, thetas, phis):
        t0, p0 = thetas[0], phis[0]
        dt = thetas[1] - thetas[0] if len(thetas) > 1 else 0.0
        dp = phis[1] - phis[0] if len(phis) > 1 else 0.0
        self.c.rp_card(0, len(thetas), len(phis), 0, 5, 0, 0, t0, p0, dt, dp, 0.0, 0.0)
        rp = self.c.get_radiation_pattern(self.rp); self.rp += 1
        g = np.array(rp.get_gain()).reshape(len(thetas), len(phis))
        return g
    def gain_at(self, theta, phi):
        return float(self.pattern([theta], [phi])[0][0])
    def z(self):
        ip = self.c.get_input_parameters(0)
        return complex(ip.get_impedance()[0])

def seg_count(length, max_seg=LAM / 20):
    return max(3, int(np.ceil(length / max_seg)) | 1)   # odd, so there's a centre segment

def plate_grid(m, x0, x1, y0, y1, z, step, rad=None):
    """Wire-grid plate in the z plane (equal-area radius step/(2*pi))."""
    rad = rad or step / (2 * np.pi)
    xs = np.arange(x0, x1 + 1e-9, step); ys = np.arange(y0, y1 + 1e-9, step)
    for x in xs:
        for a, b in zip(ys[:-1], ys[1:]): m.wire((x, a, z), (x, b, z), 1, rad)
    for y in ys:
        for a, b in zip(xs[:-1], xs[1:]): m.wire((a, y, z), (b, y, z), 1, rad)
    return xs, ys
