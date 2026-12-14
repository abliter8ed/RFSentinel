"""v3: first-detection simulation. How much does listening time on the police channels buy, in dB?

A beacon every 102.4 ms; a beacon the receiver is listening for decodes if its faded SNR >= threshold (0 dB here).
Mean SNR (relative to the threshold) rises at s dB/s as the car approaches; Rician fading, independent per beacon.
The gain column is how many dB less link budget each schedule needs for the same median first detection.
Usage: dwell_sim.py"""
import numpy as np
rng=np.random.default_rng(1)
BI=0.1024
def schedules():
    # (name, list of (period_s, dwell_s)) per channel of interest: the receiver is on the channel for 'dwell' every 'period'
    return {
      'T3U all 24 ch (110 ms, ~3.0 s cycle)': (3.0, 0.110),
      'UNII-3 only, 1 receiver (5 ch, ~0.6 s)': (0.60, 0.110),
      '2 receivers (3 + 2 ch)': (0.36, 0.110),   # worst of the two
      'continuous (1 receiver per channel)': (None, None),
    }
def beacon_times(T, period, dwell, phase_b, phase_r):
    tb=np.arange(phase_b, T, BI)
    if period is None: return tb
    # receiver on channel during [k*period+phase_r, k*period+phase_r+dwell)
    m=((tb-phase_r) % period) < dwell
    return tb[m]
def fade(K_db, n):
    K=10**(K_db/10)
    s=np.sqrt(K/(K+1)); sig=np.sqrt(1/(2*(K+1)))
    x=s+sig*rng.standard_normal(n); y=sig*rng.standard_normal(n)
    return x*x+y*y   # mean 1
def run(K_db, rate, trials=4000, start=-25.0, T=None):
    T = T or (40.0/rate)  # ramp from -25 dB to +15 dB
    out={}
    for name,(per,dw) in schedules().items():
        res=[]
        for _ in range(trials):
            tb=beacon_times(T, per, dw, rng.uniform(0,BI), rng.uniform(0, per or 1))
            mean_db=start+rate*tb
            inst=mean_db+10*np.log10(fade(K_db, len(tb)))
            hit=np.nonzero(inst>=0)[0]
            res.append(mean_db[hit[0]] if len(hit) else np.nan)
        out[name]=np.nanmedian(res)
    return out
for rate in (0.25, 0.5, 1.0):
    for K in (0, 6, 10):
        r=run(K, rate)
        base=r['T3U all 24 ch (110 ms, ~3.0 s cycle)']
        print(f"rate {rate} dB/s K {K:2d} dB: " + " | ".join(f"{k.split(' (')[0]}: {v:+.1f} dB (gain {base-v:+.1f})" for k,v in r.items()))
