"""
First-detection simulation for USB WiFi hop plans (RTL8822BU, e.g. TP-Link Archer T3U Plus).

A police access point beacons every 102.4 ms on one channel; a car closes on it at v m/s from 2.5 km.
Signal: two-ray road reflection (40 dB per decade) with the adapter's floor calibrated to the measured
first-heard distance (0.45 mi = 724 m at -87 dBm), 3 dB slow shadowing per pass, Rayleigh fading per
beacon. The adapter hears a beacon only while it sits on that channel (110 ms visits, ~4 ms retune within
a band, ~40 ms across bands). Police channels are drawn from what the drives found (Nov 29 - Dec 13 2026).

Plans: the even 24-channel fast-scan sweep, the fast-scan + range build's weighting as measured from its
logs, and this branch's police-first plan (usb/HopPlan.kt). Prints each plan's share of time and how often
each police channel comes round, then the median distance at first detection and its gain over the even
sweep in dB.

    python3 hop_sim.py [per-beacon threshold dBm, default -88.5]
"""
import numpy as np, sys
rng=np.random.default_rng(1)
BI=0.1024; DW=0.110; RT_IN=0.004; RT_BAND=0.040; BEACON=0.0006
def band(c): return 0 if c<=14 else 1
def schedule(plan_fn, cycles=400):
    """list of (ch, start, end) for listening windows"""
    t=0.0; out=[]; prev=None
    for k in range(cycles):
        for c in plan_fn(k):
            t += (RT_BAND if (prev is not None and band(c)!=band(prev)) else RT_IN)
            out.append((c,t,t+DW)); t+=DW; prev=c
    return out, t
H24=[1,6,11,3,9,2,7,13,4,10,5,8,12]; H5=[36,40,44,48,149,153,157,161,165]
DFS=[52,56,60,64,100,104,108,112,116,120,124,128,132,136,140,144]
def even(k):
    i=(2*k)%16; return H24+H5+[DFS[i],DFS[(i+1)%16]]
# range patch as measured: build a cycle with shares close to the Dec 13 measurements
def rangep(k):
    # matched to the Dec 13 RX-report shares: 2.4 49%, UNII-1 18%, UNII-3 25%, DFS 7.5%
    o=[3,9,2,7,13,4,10,5,8,12]
    l24=[1,6,11,1,6,11,1,6,11]+[o[(4*k+j)%10] for j in range(4)]
    u1=[44,36,40,44,48]
    u3=[149,157,153,149,157,161,165]
    i=(2*k)%16
    return l24+u1+u3+[DFS[i],DFS[(i+1)%16]]
R24=[3,9,13,4,8,2,7,10,5,12]
def police(k):
    u3a=[149,157,153,161,165,149,157]
    l24=[1,6,11,R24[k%10]]
    u3b=[153,149,161,165,157,149]
    u1=[[36,44],[40,48]][k%2]+[DFS[k%16]]
    return u3a+l24+u3b+u1
PLANS={'fast-scan (even)':even,'range patch (as measured)':rangep,'new police plan':police}
for name,fn in PLANS.items():
    S,T=schedule(fn,50)
    tot={}
    for c,a,b in S: tot[c]=tot.get(c,0)+(b-a)
    u3=sum(v for c,v in tot.items() if c>=149)/T; l=sum(v for c,v in tot.items() if c<=14)/T
    revisit={c:T/sum(1 for x in S if x[0]==c) for c in (149,153,157,161,165,1,40)}
    print(f"{name:28s} cycle {T/50:.2f}s  U3 {100*u3:.0f}%  2.4 {100*l:.0f}%  revisit s: "+' '.join(f"{c}:{v:.1f}" for c,v in revisit.items()))
# detection simulation
PRIOR={149:11.5,153:6.5,157:7.5,161:4.5,165:2.5,40:1.25,36:.25,44:.25,48:.25,6:1.25,1:.25,11:.25}
chs=list(PRIOR); pr=np.array([PRIOR[c] for c in chs]); pr/=pr.sum()
def rssi_at(d, shadow): return -87 - 40*np.log10(d/724.0) + shadow
SENS=float(sys.argv[1]) if len(sys.argv)>1 else -88.5  # per-beacon decode threshold before fading
def run(fn, v, n=1500):
    S,T=schedule(fn,400); S=np.array([(c,a,b) for c,a,b in S])
    dets=[]
    for _ in range(n):
        ch=rng.choice(chs,p=pr); sh=rng.normal(0,3.0); off=rng.uniform(0,T/2); ph=rng.uniform(0,BI)
        win=S[S[:,0]==ch]; win=win[(win[:,1]>off)]
        d0=2500.0; found=None
        # beacons from t=off
        t=off+ph
        while True:
            d=d0-v*(t-off)
            if d<30: break
            # is t inside a listening window?
            j=np.searchsorted(win[:,1],t)-1
            if j>=0 and t>=win[j,1] and t+BEACON<=win[j,2]:
                fade=10*np.log10(rng.exponential(1.0))
                if rssi_at(d,sh)+fade>SENS: found=d; break
            t+=BI
        dets.append(found if found else 0.0)
    return np.array(dets)
for v in (30.0,50.0):
    base=None
    for name,fn in PLANS.items():
        dd=run(fn,v)
        med=np.median(dd); p10=np.percentile(dd,10)
        if base is None: base=med
        print(f"v={v:4.0f} m/s {name:28s} median first-heard {med:5.0f} m ({med/1609:.2f} mi) p10 {p10:5.0f} m  vs even {40*np.log10(med/base):+.1f} dB")
