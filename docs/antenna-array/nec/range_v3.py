"""v3: reach of the pod designs against what the drives measured with the TP-Link Archer T3U Plus on the dash.

Calibrated on the drives, not on an absolute budget: a police AirLink (5 GHz, channel 149) was first heard about
0.45 mi ahead (0.4-0.5 mi, Waze distance on the video) and last heard about 0.23 mi behind after passing it.
Each design's advantage over the T3U in dB, turned into distance with path-loss exponent n (2 open road, 3 with
traffic and terrain): distance x 10^(dB / (10 n)).

Terms (dB):
  T3U toward ahead     ~4 dBi antenna (sold as "high gain"), less ~5.5 dB for windshield and hood   = -1.5 dBi
  NEC to roof          perfect-ground gain at 3 deg is ~6 dB high (6b: 2.4 GHz ring 13.1 vs 6.5 dBi on a plate)
  radome, build        2.5 mm ASA wall 0.3 dB; rods cut to +-0.15 mm, 1 % short, median 0.35 dB (nec_yagi5_tol.py)
  LNA                  +2.0: 5.8 GHz LNA with filter, NF 2.4 dB, ahead of the ESP32-C5 (about NF 4.5 from its
                       -94 dBm at 6 Mbps); +3.2 with a 1.1-1.3 dB NF LNA
  T3U gain floor       +0.8: false alarms held the T3U's gain floor up 0.8 steps (~1 dB each) on 149-165 on average
  listening            +2.2 (1.4-3.4): 5 channels at 110 ms against 24 (dwell_sim.py)
Usage: range_v3.py   -> table, and range_v3.json
"""
import json
BASE_AHEAD, BASE_BEHIND = 0.45, 0.23
T3U = -1.5; ROOF = -6.0; RADOME = -0.3; LNA = 2.0; FLOOR = 0.8; LISTEN = 2.2
designs = {
    # perfect-ground NEC gain toward the road ahead (dBi), build loss
    "v2.6: 8 x 2-element 5 GHz ring (two sectors at +-22.5 deg)": (8.1, -0.2),     # nec_dual.json, 22.5 deg off a sector
    "v3: 8-element Yagi ahead / behind": (16.4, -0.35),                             # nec_foreaft_8.json, 5745-5825 MHz
}
out = {}
for name, (g, build) in designs.items():
    roof = g + ROOF + RADOME + build
    db = roof - T3U + LNA + FLOOR + LISTEN
    row = {"roof_dbi": round(roof, 1), "db_over_t3u_ahead": round(db, 1)}
    for n in (2.0, 2.5, 3.0):
        row[f"mi_n{n}"] = round(BASE_AHEAD * 10 ** (db / (10 * n)), 2)
    out[name] = row
    print(f"{name}\n   {roof:.1f} dBi on the roof, {db:+.1f} dB over the T3U ahead: "
          + ", ".join(f"n {n}: {row[f'mi_n{n}']:.2f} mi (x{row[f'mi_n{n}'] / BASE_AHEAD:.1f})" for n in (2.0, 2.5, 3.0)))
behind_db = 25 * __import__("math").log10(BASE_AHEAD / BASE_BEHIND)
print(f"T3U behind is {behind_db:.1f} dB down on its ahead (n 2.5); the pod designs are the same both ways,")
print("so behind they gain that much more over the T3U.")
for n in (2.0, 2.5, 3.0):
    print(f"   n {n}: v3 behind x{out['v3: 8-element Yagi ahead / behind'][f'mi_n{n}'] / BASE_BEHIND:.1f} the T3U's")
json.dump(out, open("range_v3.json", "w"), indent=1)
