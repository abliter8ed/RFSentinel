"""v3: optimise a monopole Yagi on perfect ground for UNII-3 (channels 149-165) with 0.5 % margin each side.
Maximises the worst net gain (gain at 3 deg up, less mismatch) over 5705-5865 MHz with front-to-back >= 14 dB.
Usage: nec_yagi5_opt.py   -> table, and nec_yagi5_opt.json (scipy, a few minutes per length)"""
import json, math, numpy as np
from scipy.optimize import differential_evolution
from nec_yagi5 import *
BAND=(5705.0,5745.0,5785.0,5825.0,5865.0)   # UNII-3 plus ~0.5 % margin each side for build error
def unpack(p, N, Lmax):
    s=np.array(p[:N-1]); f=np.array(p[N-1:])
    tot=s.sum()*LAM
    if tot>Lmax: s=s*Lmax/tot
    xs=np.concatenate([[0],np.cumsum(s)])*LAM
    return xs, f*LAM/4
def cost(p, N, Lmax):
    xs,hs=unpack(p,N,Lmax)
    r=evaluate(xs,hs,freqs=BAND,az_step=10.0)
    worst=min(q['net'] for q in r)
    pen=sum(max(0,14-q['fb'])*0.5 for q in r)+sum(max(0,q['ml']-0.5)*3 for q in r)
    return -worst+pen
res={}
for N,Lmax in [(7,0.080),(8,0.110)]:
    b=[(0.12,0.30)]+[(0.10,0.45)]*(N-2)+[(0.95,1.12),(0.85,1.05)]+[(0.55,0.98)]*(N-2)
    best=differential_evolution(cost,b,args=(N,Lmax),seed=7,maxiter=300,popsize=20,tol=1e-7,polish=True,updating='deferred')
    xs,hs=unpack(best.x,N,Lmax)
    r=evaluate(xs,hs,freqs=BAND)
    print(f"N={N} Lmax={Lmax*1000:.0f}mm len={xs[-1]*1000:.1f} worst net={-best.fun:.2f}")
    for q in r: print(f"   {q['f']:.0f}: ahead {q['ahead']:.2f} dBi  F/B {q['fb']:.1f}  ML {q['ml']:.2f}  Z {q['z']:.1f}")
    print('   x mm', np.round(xs*1000,1).tolist()); print('   h mm', np.round(hs*1000,2).tolist())
    res[f"{N}_{int(Lmax*1000)}"]=dict(xs=xs.tolist(),hs=hs.tolist())
json.dump(res,open('nec_yagi5_opt.json','w'),indent=1)
