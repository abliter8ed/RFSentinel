"""v4 check: how fast the 1.1 m Yagi's gain falls off to the side, against the 467 mm rails (6i: do the angled
corner antennas earn their keep?). The rails' 24-element series of nec_rails.py, extended with the same director
rule to 51 elements (1,098 mm); feet 45 mm above a perfect ground, two Yagis side by side (ahead and behind) at
y = +-230 mm as on the rack; gain at 3 deg up, 5,785 MHz.
Usage: nec_longrail.py   -> table, and nec_longrail.json
"""
import json
import numpy as np
import nec_rails as R

ANG = (0, 5, 7.5, 10, 12.5, 15, 20, 25, 30)


def series(n):
    xs = list(R.X12); lens = [2 * h for h in R.H12]
    while len(xs) < n:
        k = len(xs) - 11; xs.append(xs[-1] + R.SP); lens.append(R.L0 * (1 - R.TAPER * k))
    return [round(x, 1) for x in xs], [round(0.99 * L, 2) for L in lens]


def run(n, f=5785.0):
    R.XS, R.LENS = series(n); R.BOOM = R.XS[-1]; R.Y = 230.0; R.ZC = R.FOOT + max(R.LENS) / 2
    p = R.RailPod(True, False, False, f)
    az, g, z = p.run5(f, "ahead", az_step=1.0)
    at = lambda d: float(np.interp(d % 360, az, g, period=360))
    return R.BOOM, {a: round(min(at(a), at(-a)), 2) for a in ANG}


if __name__ == "__main__":
    out = {}
    for n in (24, 51):
        boom, g = run(n)
        rel = {a: round(g[a] - g[0], 1) for a in ANG}
        out[str(n)] = {"boom_mm": boom, "gain_dbi": g, "rel_db": rel}
        print(f"{n} elements, {boom:.0f} mm: " + "  ".join(f"{a}°:{rel[a]:+.1f}" for a in ANG) + f"  (on axis {g[0]:.1f} dBi)")
    json.dump(out, open("nec_longrail.json", "w"), indent=1)
