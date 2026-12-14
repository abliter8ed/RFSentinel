"""v3: how build errors move the 5 GHz Yagis' worst gain over channels 149-165 (perfect ground, 3 deg up).
Systematic (all rods long or short) and random (uniform, given standard deviation) errors; the 8-element Yagi is
also run with every rod 1 % under the optimum, the heights the doc gives.
Usage: nec_yagi5_tol.py"""
import numpy as np
from nec_yagi5 import evaluate
rng=np.random.default_rng(5)
D={7:([0.0,9.8,14.4,26.7,45.8,65.0,80.0],[12.31,13.59,10.56,10.21,9.77,9.68,9.79]),
   8:([0.0,11.4,16.7,29.2,48.7,68.3,88.1,104.1],[12.35,13.39,10.53,10.16,9.71,9.61,9.56,9.74])}
CH=(5745.0,5765.0,5785.0,5805.0,5825.0)
for n,(xs,hs) in D.items():
    xs=np.array(xs)/1000; hs=np.array(hs)/1000
    nom=min(q['net'] for q in evaluate(xs,hs,freqs=CH))
    print(f"{n}-el nominal worst over ch 149-165: {nom:.2f} dBi")
    for sys_err in (-0.02,-0.01,0.01,0.02):
        r=min(q['net'] for q in evaluate(xs,hs*(1+sys_err),freqs=CH)); print(f"   all heights {sys_err:+.0%}: {r:.2f} ({r-nom:+.2f})")
    for hsd,xsd in ((0.15e-3,0.3e-3),(0.3e-3,0.5e-3)):
        res=[]
        for _ in range(400):
            h=hs+rng.uniform(-1,1,len(hs))*hsd*np.sqrt(3); x=xs+np.concatenate([[0],rng.uniform(-1,1,len(xs)-1)*xsd*np.sqrt(3)])
            res.append(min(q['net'] for q in evaluate(x,h,freqs=CH,az_step=10.0)))
        res=np.array(res)
        print(f"   random errors sd {hsd*1e3:.2f} mm height, {xsd*1e3:.1f} mm spacing: median {np.median(res)-nom:+.2f} dB, p10 {np.percentile(res,10)-nom:+.2f}, worst {res.min()-nom:+.2f}")

xs=np.array(D[8][0])/1000; hs=np.array(D[8][1])/1000*0.99
nom=min(q['net'] for q in evaluate(np.array(D[8][0])/1000,np.array(D[8][1])/1000,freqs=CH))
print("8-el, every rod 1 % short:", round(min(q['net'] for q in evaluate(xs,hs,freqs=CH))-nom,2), "dB")
for hsd,xsd in ((0.1e-3,0.3e-3),(0.15e-3,0.3e-3),(0.2e-3,0.5e-3)):
    res=[]
    for _ in range(500):
        h=hs+rng.uniform(-1,1,len(hs))*hsd*np.sqrt(3); x=xs+np.concatenate([[0],rng.uniform(-1,1,len(xs)-1)*xsd*np.sqrt(3)])
        res.append(min(q['net'] for q in evaluate(x,h,freqs=CH,az_step=10.0)))
    res=np.array(res)-nom
    print(f"   sd {hsd*1e3:.2f} mm / {xsd*1e3:.1f} mm: median {np.median(res):+.2f}  p10 {np.percentile(res,10):+.2f}  p2 {np.percentile(res,2):+.2f}")
