"""Bearing error for the two new pods, using NEC's embedded patterns as the truth and the app's pattern settings
as the model. Slim roof disc: roof-like errors; dash puck: cabin errors plus the car's loss by direction."""
import json, math, sys
import numpy as np
from arraysim2 import Pattern, estimate, turn
from arraysim5 import lumpy
C = json.load(open("nec_cuts.json"))
EIGHT = [0, 45, 90, 135, 180, 225, 270, 315]
def truth(cut):
    g = np.array(cut); az = np.arange(0, 360, 5.0); pk = g.max()
    return lambda d: pk - float(np.interp(d % 360, az, g, period=360))
APP = {"PANEL 65": Pattern(15, 65), "PCB 75": Pattern(12, 75), "WIDE 90": Pattern(14, 90)}
def car_loss(tb):          # dash: common loss by device direction (0 ahead, +90 right), dB
    a = (tb + 180) % 360 - 180
    pts = [(-180, 10), (-135, 11), (-90, 12), (-45, 3), (0, 2), (45, 2.5), (90, 5), (135, 8), (180, 10)]
    xs, ys = zip(*pts); return float(np.interp(a, xs, ys))
def run(tl, model, L, P, trials, lo, hi, ripple, static, fade, common=None, seed=31):
    rnd = np.random.default_rng(seed); n = 8; errs = []; none = 0
    for _ in range(trials):
        tb = rnd.uniform(lo, hi) * rnd.choice([-1, 1])
        gain = rnd.normal(0, 1.0, n); stat = rnd.normal(0, static, n); rip = lumpy(rnd, n, ripple)
        extra = common(tb) if common else 0.0
        loss = np.array([tl(tb - a) + rip(i, tb - a) + extra for i, a in enumerate(EIGHT)])
        pk = [[float(round(v)) if v > -94 else None for v in (L - loss + gain + stat + rnd.normal(0, fade, n))] for _ in range(P)]
        e = estimate(EIGHT, model, pk, floor=-94.0)
        if e is None: none += 1; continue
        errs.append(abs(turn(tb % 360, e[0])))
    e = np.array(errs)
    if len(e) == 0: return "none heard"
    return f"med {np.median(e):4.1f} p90 {np.percentile(e, 90):5.1f}" + (f" (no fix {none})" if none else "")
T = int(sys.argv[1]) if len(sys.argv) > 1 else 150
ROOF = dict(ripple=2.0, static=2.5, fade=3.0); CABIN = dict(ripple=4.0, static=4.0, fade=4.0)
for name, cut, env, common, models in (("slim roof disc (el 3)", C["slim_el3"], ROOF, None, ("PANEL 65", "PCB 75")),
                                       ("dash puck (el 0)", C["dash_el0"], CABIN, car_loss, ("PCB 75", "WIDE 90"))):
    tl = truth(cut)
    print(f"{name}: truth HPBW≈{2*min(d for d in range(0,180) if tl(d) > 3):d}°, F/B {tl(180):.1f} dB", flush=True)
    for mn in models:
        for sec, lo, hi in (("ahead ±45", 0, 45), ("sides", 45, 135), ("behind", 135, 180)):
            s = run(tl, APP[mn], -72, 8, T, lo, hi, common=common, **env)
            w = run(tl, APP[mn], -86, 8, T, lo, hi, common=common, **env)
            print(f"   app '{mn}'  {sec:10s} strong {s} | weak {w}", flush=True)
