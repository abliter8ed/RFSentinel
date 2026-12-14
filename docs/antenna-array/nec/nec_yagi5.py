"""v3: monopole Yagi on perfect ground for UNII-3 (5735-5835 MHz), helpers for nec_yagi5_opt.py and nec_yagi5_tol.py."""
import math, numpy as np
from PyNEC import nec_context
C0=299.792458
F0=5785.0; LAM=C0/F0            # metres (C0 in Mm/s over MHz): 51.8 mm
RAD=0.00079                     # 1/16 in brass rod
FREQS=(5735.0,5785.0,5835.0)
def segn(h): return 3 if h<0.0145 else 5
def add_yagi(g, tag, xs, hs, y0=0.0, dirx=1.0, x0=0.0, rad=RAD):
    """elements at x = x0 + dirx*xs[i], y=y0, standing 0..hs[i]. returns (next tag, driven tag)."""
    drv=None
    for i,(x,h) in enumerate(zip(xs,hs)):
        tag+=1; X=x0+dirx*x
        g.wire(tag, segn(h), X, y0, 0.0, X, y0, h, rad, 1, 1)
        if i==1: drv=tag
    return tag, drv
def evaluate(xs, hs, freqs=FREQS, extra=None, elev=87.0, az_step=5.0, return_pattern=False):
    """gain ahead (+x) at elev (theta deg), F/B (vs worst of 150-210 deg), mismatch dB, Z, for each freq."""
    out=[]
    for f in freqs:
        c=nec_context(); c.set_extended_thin_wire_kernel(True); g=c.get_geometry()
        tag, drv = add_yagi(g, 0, xs, hs)
        loads=[]
        if extra: tag, loads = extra(g, tag)
        c.geometry_complete(1); c.gn_card(1,0,0,0,0,0,0,0); c.fr_card(0,1,f,0)
        for t,s in loads: c.ld_card(4,t,s,s,50.0,0,0)
        c.ex_card(0,drv,1,0,1.0,0,0,0,0,0)
        n=int(360/az_step)
        c.rp_card(0,1,n,0,5,0,0,elev,0.0,0,az_step,0,0)
        gg=np.array(c.get_radiation_pattern(0).get_gain()).ravel()
        z=complex(c.get_input_parameters(0).get_impedance()[0])
        gam=abs((z-50)/(z+50)); ml=-10*math.log10(max(1e-9,1-gam**2))
        az=np.arange(0,360,az_step)
        back=max(gg[(az>=150)&(az<=210)])
        r=dict(f=f, ahead=float(gg[0]), fb=float(gg[0]-back), ml=ml, z=z, net=float(gg[0]-ml))
        if return_pattern: r['az']=az; r['g']=gg
        out.append(r)
    return out
