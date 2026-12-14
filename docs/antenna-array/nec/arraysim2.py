"""Prototype of the sweep-free array estimator (ArrayDf) and a Monte-Carlo check of its accuracy."""
import math, random
import numpy as np

class Pattern:
    def __init__(s, fb, bw):
        s.fb = fb; s.bw = bw
        half = (1 - math.cos(math.radians(max(10, min(170, bw)) / 2))) / 2
        s.e = min(1.0, max(0.1, math.log(3.0 / max(4, fb)) / math.log(half)))
    def shape(s, c):
        v = np.clip((1 - c) / 2, 0, 1)
        return v ** s.e

PANEL = Pattern(15, 65); YAGI = Pattern(16, 30); WIDE = Pattern(14, 90)

STEP = 2
SIGMA_FADE = 3.0
SIGMA_STATIC = 2.7
CONTRAST_PRIOR = 0.75
CONTRAST_SPREAD = 0.35
MISS_MARGIN = 3.0
MISS_CAP = 12.0
SILENT_WEIGHT = 1.0
MIN_SILENT_PACKETS = 3
MIN_SPREAD = 8.0; MAX_SPREAD = 60.0

def estimate(az, pat, packets, alive=None, floor=-94.0):
    n = len(az)
    steps = 360 // STEP
    th = np.arange(steps) * STEP
    X = pat.shape(np.cos(np.radians(th[:, None] - np.array(az)[None, :])))  # steps x n
    use = [p for p in packets if sum(v is not None for v in p) > 0][-60:]
    if not use: return None
    heard = np.zeros(n, int)
    for p in use:
        for i, v in enumerate(p):
            if v is not None: heard[i] += 1
    multi = [p for p in use if sum(v is not None for v in p) >= 2]
    silent = [i for i in range(n) if heard[i] == 0 and (alive is None or alive[i])]
    silence = len(use) >= MIN_SILENT_PACKETS and silent
    if not multi and not silence: return None
    c0 = CONTRAST_PRIOR * pat.fb; sc = CONTRAST_SPREAD * pat.fb; cmax = 1.5 * pat.fb
    k = SIGMA_FADE**2 / (SIGMA_FADE**2 + max(1, len(multi)) * SIGMA_STATIC**2)
    dof = sum(sum(v is not None for v in p) - 1 for p in multi) - 1
    syy = 0.0
    for p in multi:
        r = np.array([v for v in p if v is not None]); syy += ((r - r.mean()) ** 2).sum()

    def run(sig2):
        logp = np.zeros(steps); cs = np.zeros(steps); res = np.zeros(steps)
        for s in range(steps):
            x = X[s]
            syz = 0.0; szz = 0.0
            for p in multi:
                idx = [i for i, v in enumerate(p) if v is not None]
                r = np.array([p[i] for i in idx]); xx = x[idx]
                y = r - r.mean(); z = xx - xx.mean()
                syz += (y * z).sum(); szz += (z * z).sum()
            wp = 1 / sc ** 2
            c = (-k * syz / sig2 + c0 * wp) / (k * szz / sig2 + wp)
            c = min(max(c, 0.0), cmax)
            rr = syy + 2 * c * syz + c * c * szz
            lp = -k * rr / (2 * sig2) - (c - c0) ** 2 * wp / 2
            if silence:
                top = -1e9
                for p in use:
                    idx = [i for i, v in enumerate(p) if v is not None]
                    top = max(top, np.mean([p[i] + c * x[i] for i in idx]))
                for j in silent:
                    over = top - c * x[j] - (floor + MISS_MARGIN)
                    if over > 0: lp -= SILENT_WEIGHT * min(over, MISS_CAP) ** 2 / (2 * sig2)
            logp[s] = lp; cs[s] = c; res[s] = rr
        return logp, cs, res

    sig2 = SIGMA_FADE ** 2
    logp, cs, res = run(sig2)
    b = int(np.argmax(logp))
    expect = SIGMA_FADE**2 + SIGMA_STATIC**2
    if dof > 0 and res[b] / dof > 1.5 * expect:
        sig2 = sig2 * min(4.0, res[b] / dof / expect)
        logp, cs, res = run(sig2)
        b = int(np.argmax(logp))
    a, m, c = logp[(b - 1) % steps], logp[b], logp[(b + 1) % steps]
    den = a - 2 * m + c
    off = 0.5 * (a - c) / den if den < 0 else 0.0
    bearing = ((b + off) * STEP) % 360
    w = np.exp(logp - logp[b])
    R = math.hypot((w * np.cos(np.radians(th))).sum(), (w * np.sin(np.radians(th))).sum()) / w.sum()
    spread = 180.0 if R <= 1e-9 else min(180.0, math.degrees(math.sqrt(max(0.0, -2 * math.log(min(1.0, R))))))
    conf = min(1, max(0, (MAX_SPREAD - spread) / (MAX_SPREAD - MIN_SPREAD)))
    return bearing, spread, conf, cs[b]

def turn(a, b): return ((b - a) % 360 + 540) % 360 - 180

def simulate(az, pat_true, pat_model, L, P, fade=3.0, static=2.5, cal=1.0, floor=-94.0, trials=300, seed=1):
    rnd = np.random.default_rng(seed)
    errs = []; spreads = []; confs = []; nones = 0
    n = len(az)
    for t in range(trials):
        tb = rnd.uniform(0, 360)
        gain = rnd.normal(0, cal, n)
        stat = rnd.normal(0, static, n)
        loss = pat_true.fb * pat_true.shape(np.cos(np.radians(tb - np.array(az))))
        packets = []
        for p in range(P):
            lev = L - loss + gain + stat + rnd.normal(0, fade, n)
            packets.append([float(round(v)) if v > floor else None for v in lev])
        e = estimate(az, pat_model, packets, floor=floor)
        if e is None: nones += 1; continue
        errs.append(abs(turn(tb, e[0]))); spreads.append(e[1]); confs.append(e[2])
    errs = np.array(errs); confs = np.array(confs); spreads=np.array(spreads)
    cover = (errs <= spreads).mean()
    hi = errs[confs >= 0.5] if (confs >= 0.5).any() else np.array([np.nan])
    return dict(n=len(errs), none=nones, med=np.median(errs), p90=np.percentile(errs, 90),
                medSpread=np.median(spreads), medConf=np.median(confs), hiFrac=(confs >= 0.5).mean(),
                hiMed=np.median(hi), hiP90=np.percentile(hi, 90), cover=cover)

if __name__ == "__main__":
    four = [0, 90, 180, 270]
    six = [0, 60, 120, 180, 240, 300]
    for name, az, pt in [("4 panels", four, PANEL), ("4 wide", four, WIDE), ("6 panels", six, PANEL), ("4 yagis", four, YAGI)]:
        for L in (-60, -75, -85, -90):
            for P in (1, 5, 15):
                r = simulate(az, pt, pt, L, P, trials=200)
                print(f"{name:9s} L={L:4d} P={P:2d}: n={r['n']:3d} none={r['none']:3d} med={r['med']:5.1f} p90={r['p90']:5.1f} "
                      f"spread~{r['medSpread']:5.1f} conf~{r['medConf']:.2f} conf>=.5: {r['hiFrac']*100:4.0f}% med={r['hiMed']:5.1f} p90={r['hiP90']:5.1f} cover={r['cover']:.2f}")
