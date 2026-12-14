"""Reach for the two new pods in the same link budget as the doc's range table (range4.py): BLE 0 dBm tag,
street n 2.7, SPF5189Z chain, S23 Ultra BT -8.7 dBi. Gains: NEC (nec_cuts.json) at 3 deg (roof) / 0 deg (dash)."""
import json, math
N = 2.7; PHONE_BT = -8.7; CHAIN = 2.91; PHONE_M = 47.0
C = json.load(open("nec_cuts.json"))
def mism(z):
    z = complex(*z); g = abs((z - 50) / (z + 50)); return -10 * math.log10(1 - g * g)
def at(cut, a): return float(__import__("numpy").interp(a % 360, list(range(0, 360, 5)), cut, period=360))
def reach(g): return PHONE_M * 10 ** ((g + CHAIN - PHONE_BT) / (10 * N))
rows = []
ref_ahead, ref_worst = 7.0, 5.4                     # the 6.5 cm pod as the doc models it (416 PCB Yagis)
ms = mism(C["slim_z"]); s_ahead = at(C["slim_el3"], 0) - ms; s_worst = at(C["slim_el3"], 22.5) - ms
md = mism(C["dash_z"]); d_pk = at(C["dash_el0"], 0) - md; d_x = at(C["dash_el0"], 22.5) - md
HOOD, GLASS = 1.5, 2.0                               # dash: grazing over the hood/cowl, clean laminated windshield (V-pol)
car = {"ahead": HOOD + GLASS, "right": 5.0, "left": 12.0, "behind": 10.0}
print(f"6.5 cm pod (doc):  ahead {reach(ref_ahead):4.0f} m  worst {reach(ref_worst):4.0f} m")
print(f"slim disc:         ahead {reach(s_ahead):4.0f} m  worst {reach(s_worst):4.0f} m   (gain {s_ahead:.1f}/{s_worst:.1f} dBi, mismatch {ms:.2f})"
      f"  ratio {reach(s_ahead)/reach(ref_ahead):.2f}/{reach(s_worst)/reach(ref_worst):.2f}")
for k, loss in car.items():
    a, w = reach(d_pk - loss), reach(d_x - loss)
    print(f"dash puck {k:7s}: on-axis {a:4.0f} m  between beams {w:4.0f} m   ratio vs 6.5 cm pod {a/reach(ref_ahead):.2f}/{w/reach(ref_worst):.2f}"
          f"  open road x{math.sqrt(1.05/1.45):.2f}")
print(f"dash gains {d_pk:.1f}/{d_x:.1f} dBi free space, mismatch {md:.2f}")
print("vs phone in the car (6 dB car loss): x", round(10 ** (6 / 27), 2))
for name, g in (("6.5 cm pod ahead", ref_ahead), ("slim disc ahead", s_ahead), ("dash puck ahead", d_pk - car["ahead"])):
    print(f"   {name:18s} {reach(g) / PHONE_M * 10 ** (6 / 27):4.1f}x")
