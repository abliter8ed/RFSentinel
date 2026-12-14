"""Audit sims for the budget redesign: cheap PCB Yagis vs the ALFA panels, antenna count,
pattern mismatch, lumpy real-world patterns, and sparse BLE adverts."""
import math
import numpy as np
from arraysim2 import Pattern, estimate, turn, PANEL

PCB = Pattern(12, 75)          # realistic 416 PCB Yagi: ~7-8 dBi, ~75 deg H-plane, F/B ~12 dB
PCB_NARROW = Pattern(14, 62)   # optimistic copy of the same antenna
PCB_WIDE = Pattern(10, 90)     # pessimistic copy

def ring(n):
    return [i * 360.0 / n for i in range(n)]

def worst_gap(az, pat):
    th = np.radians(np.arange(0, 360, 1.0))
    best = np.min([pat.fb * pat.shape(np.cos(th - np.radians(a))) for a in az], axis=0)
    return best.max()

def lumpy(rnd, n, amp):
    """Per-antenna smooth random ripple in dB, as a function of angle (real patterns have lumps)."""
    k = np.arange(1, 5)
    a = rnd.normal(0, amp / 2, (n, 4)); b = rnd.normal(0, amp / 2, (n, 4))
    def f(i, deg):
        t = math.radians(deg)
        return float((a[i] * np.cos(k * t) + b[i] * np.sin(k * t)).sum())
    return f

def run(az, true, model, L, P, trials=200, seed=3, fade=3.0, static=2.5, cal=1.0, ripple=0.0, floor=-94.0):
    rnd = np.random.default_rng(seed)
    n = len(az); errs = []; confs = []; none = 0
    for _ in range(trials):
        tb = rnd.uniform(0, 360)
        gain = rnd.normal(0, cal, n); stat = rnd.normal(0, static, n)
        rip = lumpy(rnd, n, ripple) if ripple > 0 else None
        loss = np.array([true.fb * true.shape(math.cos(math.radians(tb - a))) for a in az])
        if rip:
            loss = loss + np.array([rip(i, tb - az[i]) for i in range(n)])
        pk = []
        for _p in range(P):
            lev = L - loss + gain + stat + rnd.normal(0, fade, n)
            pk.append([float(round(v)) if v > floor else None for v in lev])
        e = estimate(az, model, pk, floor=floor)
        if e is None:
            none += 1; continue
        errs.append(abs(turn(tb, e[0]))); confs.append(e[2])
    errs = np.array(errs); confs = np.array(confs)
    return np.median(errs), np.percentile(errs, 90), (confs >= 0.5).mean(), none

def line(name, az, true, model, **kw):
    out = []
    for L in (-70, -88):
        m, p, hi, none = run(az, true, model, L, 8, **kw)
        out.append(f"L={L}: med {m:4.1f} p90 {p:5.1f} sure {hi*100:3.0f}%")
    print(f"{name:34s} gap {worst_gap(az, true):4.1f} dB | " + " | ".join(out), flush=True)

if __name__ == "__main__":
    print("== Designs (model = truth) ==")
    line("8 x ALFA APA-M25 (old plan)", ring(8), PANEL, PANEL)
    line("8 x PCB Yagi", ring(8), PCB, PCB)
    line("6 x PCB Yagi", ring(6), PCB, PCB)
    line("4 x PCB Yagi", ring(4), PCB, PCB)
    print("== PCB pattern guessed wrong (model PCB 12/75) ==")
    line("8 x PCB, true optimistic 14/62", ring(8), PCB_NARROW, PCB)
    line("8 x PCB, true pessimistic 10/90", ring(8), PCB_WIDE, PCB)
    line("6 x PCB, true pessimistic 10/90", ring(6), PCB_WIDE, PCB)
    print("== Lumpy real patterns (+-2 dB ripple per antenna) ==")
    line("8 x PCB, ripple 2 dB", ring(8), PCB, PCB, ripple=2.0)
    line("6 x PCB, ripple 2 dB", ring(6), PCB, PCB, ripple=2.0)
    line("4 x PCB, ripple 2 dB", ring(4), PCB, PCB, ripple=2.0)
    line("8 x PCB, ripple 2 dB, cal err 2.5", ring(8), PCB, PCB, ripple=2.0, cal=2.5)
    print("== Sparse BLE adverts (8 x PCB, ripple 2 dB) ==")
    for P in (1, 2, 4, 8):
        for L in (-70, -88):
            m, p, hi, none = run(ring(8), PCB, PCB, L, P, ripple=2.0)
            print(f"P={P} L={L}: med {m:4.1f} p90 {p:5.1f} sure {hi*100:3.0f}% none {none}", flush=True)
