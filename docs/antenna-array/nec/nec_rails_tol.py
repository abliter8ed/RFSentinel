"""v3.1: build errors on the 24-element rail Yagi (free space; worst gain over channels 149-165).
Usage: nec_rails_tol.py"""
import math, numpy as np
from PyNEC import nec_context
from nec_rails import XS, LENS
C0 = 299.792458; RAD = 0.00079; CH = (5745.0, 5785.0, 5825.0)
rng = np.random.default_rng(31)
def worst(xs, ls):
    out = []
    for f in CH:
        c = nec_context(); c.set_extended_thin_wire_kernel(True); g = c.get_geometry()
        for i, (x, L) in enumerate(zip(xs, ls)):
            n = max(5, int(math.ceil(L / 1000 / (C0 / f / 20))) | 1); g.wire(i + 1, n, x / 1000, 0, -L / 2000, x / 1000, 0, L / 2000, RAD, 1, 1)
        c.geometry_complete(0); c.gn_card(-1, 0, 0, 0, 0, 0, 0, 0); c.fr_card(0, 1, f, 0)
        n2 = max(5, int(math.ceil(ls[1] / 1000 / (C0 / f / 20))) | 1); c.ex_card(0, 2, (n2 + 1) // 2, 0, 1.0, 0, 0, 0, 0, 0)
        c.rp_card(0, 1, 1, 0, 5, 0, 0, 90.0, 0.0, 0, 0, 0, 0)
        gg = float(np.array(c.get_radiation_pattern(0).get_gain()).ravel()[0])
        z = complex(c.get_input_parameters(0).get_impedance()[0]); gam = abs((z - 50) / (z + 50))
        out.append(gg + 10 * math.log10(1 - gam ** 2))
    return min(out)
xs = np.array(XS); ls = np.array(LENS)
nom = worst(xs, ls); print(f"nominal worst {nom:.2f} dBi")
for s in (-0.02, -0.01, 0.01, 0.02): print(f"  all lengths {s:+.0%}: {worst(xs, ls * (1 + s)) - nom:+.2f} dB")
for lsd, xsd in ((0.2, 0.3), (0.3, 0.3), (0.4, 0.5)):
    r = np.array([worst(xs + np.concatenate([[0], rng.uniform(-1, 1, len(xs) - 1) * xsd * 3 ** 0.5]),
                        ls + rng.uniform(-1, 1, len(ls)) * lsd * 3 ** 0.5) for _ in range(250)]) - nom
    print(f"  sd {lsd} mm length / {xsd} mm spacing: median {np.median(r):+.2f}, p10 {np.percentile(r, 10):+.2f}, p2 {np.percentile(r, 2):+.2f}")
