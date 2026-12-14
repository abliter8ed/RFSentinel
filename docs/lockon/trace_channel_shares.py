"""
Share of time per channel, from RF Sentinel "SDR/USB activity" trace CSVs (Settings: log everything the USB
WiFi adapter hears). The adapter logs an RX line every 3 s naming the channel it is on at that moment; that
clock is independent of the hops, so the counts are each channel's share of the time. Also prints the
gain floor (IGI) per band.

    python3 trace_channel_shares.py rf_sentinel_sdr_Trace_*.csv
"""
import csv, re, collections, sys, datetime as dt
for fn in sys.argv[1:]:
    rx=[]; 
    with open(fn, newline='') as f:
        r=csv.reader(f); next(r)
        for row in r:
            m=re.search(r': RX (\d+) bufs / (\d+) B ch (\d+) IGI 0x([0-9a-f]+) FA (\d+)', row[3])
            if m: rx.append((dt.datetime.strptime(row[0],'%Y-%m-%d %H:%M:%S'), int(m[3]), int(m[4],16), int(m[5])))
    print('=====',fn,'RX lines',len(rx))
    gaps=collections.Counter(int((b[0]-a[0]).total_seconds()) for a,b in zip(rx,rx[1:]))
    print('report spacing (s):', sorted(gaps.items())[:10])
    c=collections.Counter(x[1] for x in rx); n=len(rx)
    tot=0
    for ch in sorted(c): 
        print(f"ch {ch:4d}: {c[ch]:5d} {100*c[ch]/n:5.1f}%", end=' | ')
    print()
    b24=sum(v for k,v in c.items() if k<=14); b5=sum(v for k,v in c.items() if k in (36,40,44,48)); u3=sum(v for k,v in c.items() if k>=149); dfs=n-b24-b5-u3
    print(f"2.4: {100*b24/n:.1f}%  UNII-1: {100*b5/n:.1f}%  UNII-3: {100*u3/n:.1f}%  DFS: {100*dfs/n:.1f}%")
    ig=collections.defaultdict(list)
    for t,ch,igi,fa in rx: ig['2.4' if ch<=14 else ('U3' if ch>=149 else ('U1' if ch<=48 else 'DFS'))].append(igi)
    for k,v in ig.items():
        v=sorted(v); print(k,'IGI median 0x%02x p10 0x%02x p90 0x%02x'%(v[len(v)//2],v[len(v)//10],v[9*len(v)//10]))
