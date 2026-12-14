"""Cell-booster outside antenna next to the 6b/6c 2.4 GHz Yagi ring (perfect ground, conservative).

1. Coupling: the booster's whip transmits (uplink bands); each of the 8 driven Yagi elements is a 50 ohm
   receiver (the LNA input). Coupling = power into that 50 ohm load / power accepted by the whip.
2. 2.4 GHz: each sector's gain 3 deg above the horizon at its own bearing, with the whip present
   (terminated in 50 ohm) vs. without.

Geometry (metres, x forward, y left, pod centre at the origin): 8 x 4-element monopole Yagis,
reflector r = 86 mm, spacing 0.2 lambda(2.44 GHz), heights 30.4/28.8/27.0/26.7 mm.
Whip: weBoost Drive Reach's 4 in mini magnet antenna modelled as a 102 mm vertical wire.

Usage: nec_cell.py            -> table for the candidate spots
"""
import numpy as np, math, sys, json
from PyNEC import nec_context

LAM24 = 299.792458 / 2440.0
LENS4 = [0.495, 0.468, 0.440, 0.435]
R0 = 0.086; S = 0.2 * LAM24
UPLINK = [("B12/17 up", 707.0), ("B13 up", 782.0), ("B5 up", 836.0), ("B4 up", 1732.0), ("B2/25 up", 1882.0)]
# weBoost Drive Reach max uplink per band, conducted (dBm), from its manual
PMAX = {"B12/17 up": 25.4, "B13 up": 25.6, "B5 up": 25.6, "B4 up": 26.7, "B2/25 up": 26.9}

def segn(length, maxseg):
    return max(3, int(math.ceil(length / maxseg)) | 1)

def build(whip=None, whip_h=0.102, whip_rad=0.001):
    c = nec_context(); g = c.get_geometry(); tag = 0; feeds = []
    for k in range(8):
        a = math.radians(45 * k); ca, sa = math.cos(a), math.sin(a)
        for i, f in enumerate(LENS4):
            r = R0 + i * S; h = f * LAM24 / 2; tag += 1
            g.wire(tag, segn(h, LAM24 / 30), r * ca, r * sa, 0, r * ca, r * sa, h, 0.0005, 1.0, 1.0)
            if i == 1: feeds.append(tag)
    wtag = None
    if whip is not None:
        tag += 1; wtag = tag
        g.wire(tag, segn(whip_h, LAM24 / 30), whip[0], whip[1], 0, whip[0], whip[1], whip_h, whip_rad, 1.0, 1.0)
    c.geometry_complete(1)
    c.gn_card(1, 0, 0, 0, 0, 0, 0, 0)
    return c, feeds, wtag

def coupling(pos, f_mhz):
    c, feeds, wtag = build(pos)
    c.fr_card(0, 1, f_mhz, 0)
    for t in feeds: c.ld_card(4, t, 1, 1, 50.0, 0.0, 0.0)
    c.ex_card(0, wtag, 1, 0, 1.0, 0, 0, 0, 0, 0)
    c.xq_card(0)
    pin = float(c.get_input_parameters(0).get_power()[0])
    sc = c.get_structure_currents(0)
    cur = np.array(sc.get_current()); tg = np.array(sc.get_current_segment_tag()); sg = np.array(sc.get_current_segment_number())
    out = []
    for t in feeds:
        idx = np.where(tg == t)[0]; i = int(idx[np.argmin(sg[idx])])
        out.append(10 * math.log10(0.5 * abs(cur[i]) ** 2 * 50.0 / pin))
    z = complex(c.get_input_parameters(0).get_impedance()[0])
    return out, z

def sector_gains(pos):
    """Gain (dBi) of each sector at its own bearing, 3 deg up, 2.44 GHz; whip (if any) loaded 50 ohm."""
    gains = []
    for k in range(8):
        c, feeds, wtag = build(pos)
        c.fr_card(0, 1, 2440.0, 0)
        for j, t in enumerate(feeds):
            if j != k: c.ld_card(4, t, 1, 1, 50.0, 0.0, 0.0)
        if wtag: c.ld_card(4, wtag, 1, 1, 50.0, 0.0, 0.0)
        c.ex_card(0, feeds[k], 1, 0, 1.0, 0, 0, 0, 0, 0)
        c.rp_card(0, 1, 1, 0, 5, 0, 0, 87.0, 45.0 * k, 0, 0, 0, 0)
        gains.append(float(np.array(c.get_radiation_pattern(0).get_gain()).ravel()[0]))
    return gains

SPOTS = {
    "in pod, rear-left corner (0.27 m)": (-0.225, 0.150),
    "in pod, front-left corner (0.27 m)": (0.225, 0.150),
    "0.5 m ahead-left": (0.5 * math.cos(math.radians(29)), 0.5 * math.sin(math.radians(29))),
    "roof front corner (0.92 m)": (0.80, 0.45),
    "1.5 m behind (trunk lid, flat-ground worst case)": (-1.50, 0.0),
}

if __name__ == "__main__":
    res = {}
    base = sector_gains(None)
    print("baseline sector gains (dBi, 3 deg up):", " ".join(f"{g:5.2f}" for g in base), flush=True)
    for name, pos in SPOTS.items():
        row = {"pos": pos, "coupling": {}, "zwhip": {}}
        for band, f in UPLINK:
            cpl, z = coupling(pos, f)
            row["coupling"][band] = cpl; row["zwhip"][band] = [z.real, z.imag]
        gs = sector_gains(pos)
        row["sector_gain"] = gs; row["delta"] = [a - b for a, b in zip(gs, base)]
        res[name] = row
        worst = max((max(v), b) for b, v in row["coupling"].items())
        lna = max(PMAX[b] + max(v) for b, v in row["coupling"].items())
        print(f"\n{name}  pos=({pos[0]:+.3f},{pos[1]:+.3f}) m")
        for band, v in row["coupling"].items():
            print(f"  {band:10s} coupling per sector (dB): " + " ".join(f"{x:6.1f}" for x in v)
                  + f" | worst {max(v):6.1f} -> LNA in {PMAX[band] + max(v):6.1f} dBm")
        print("  2.44 GHz gain change per sector (dB): " + " ".join(f"{d:+5.2f}" for d in row["delta"]), flush=True)
    json.dump({"base": base, "spots": res}, open("nec_cell.json", "w"), indent=1)
