# Lock-on build: police channels first, and lock-on

Field build of RF Sentinel 2.51.0 for a TP-Link Archer T3U Plus (RTL8812BU / 8822BU) USB WiFi adapter in a car.
Two changes: the adapter spends most of its time where police vehicle WiFi actually is, and once it hears one it
stays on that channel and reads it about ten times a second, so the app can say whether you're getting closer.

## What the drives showed

Drives between 29 Nov and 13 Dec 2026 with the T3U Plus on the dash, logging everything the adapter heard.

**Where police vehicle WiFi sits.** Sierra AirLink and Axon units in vehicles (their beacon clocks said up less than
48 h, so not fixed sites): 30 of 32 on UNII-3.

| Channel | 149 | 157 | 153 | 161 | 165 | 40 | 6 |
|---|---|---|---|---|---|---|---|
| Units | 11 | 7 | 6 | 4 | 2 | 1 | 1 |

Police Cradlepoints sit mostly on 2.4 GHz 1 / 11 / 6 and also beacon on 149-161.

**How the time was spent.** The adapter logs an RX line every 3 s naming its channel at that moment; the clock is
independent of the hops, so the counts give each channel's share of the time (`trace_channel_shares.py`).

| Share of time | Even sweep (fast-scan build) | Fast-scan + range build | This build |
|---|---|---|---|
| 2.4 GHz | 50 % (each channel ~3.8 %) | 49 % (1 / 6 / 11 ~11 % each) | 19 % |
| UNII-1 (36-48) | 14 % | 18 % (44: 7 %) | 10 % |
| UNII-3 (149-165) | 24 % (each ~4.8 %) | 25 % (149 / 157 8 %, 153 4 %, 161 3-5 %, 165 2 %) | ~60 % |
| DFS | 11 % | 7.5 % | 5 % |

The range build weighted the busiest channels, where most ordinary WiFi is, not the police ones: UNII-3 barely
moved and 165 got less. Its gain reset per band helped 36-48 (weakest first-heard signal -86 / -87 → -88 / -89
dBm) but not 149-165, which was already at full gain: -87 dBm there on every drive, the T3U's limit on the dash.

**What that's worth.** `hop_sim.py` simulates a car closing on a beaconing access point (two-ray road reflection,
fading, the adapter's floor calibrated to the measured 0.45 mi first-heard distance) and records where each plan
first hears it. Against the even sweep: the range build about +0.7 dB; this plan about +2.5 dB, a median
first-heard distance of ~0.52-0.57 mi instead of ~0.45-0.49 mi, and the worst 10 % of passes ~20 % farther.
Simulated, not yet measured on the road.

Most police passes on the Dec 13 drives were in range for only 3-22 s, first heard at -78 to -86 dBm. At highway
closing speeds a channel that comes round every ~2.8 s loses 100+ m of warning.

## Police channels first (Settings › USB WiFi bands)

`usb/HopPlan.kt`. One cycle is 20 visits of 110 ms, about 2.4 s:

1. UNII-3: 149, 157, 153, 161, 165, 149, 157
2. 2.4 GHz: 1, 6, 11 and one of the other ten in turn
3. UNII-3: 153, 149, 161, 165, 157, 149
4. Two of 36-48 (36 + 44, or 40 + 48) and one radar channel (52-144) in turn

Two band changes a cycle (each is a full channel set, the slow kind). Per cycle: 149 four times, 157 three, 153 /
161 / 165 twice, 1 / 6 / 11 once. Longest gaps: 149 ~0.9 s, the other UNII-3 channels ~1.3 s, 1 / 6 / 11
~2.4 s, the rest of 2.4 GHz ~24 s, radar channels ~38 s.

- **Hot channels.** A police-type hit on a channel adds one visit a cycle there for 20 minutes (at most three
  channels, the newest).
- **Freshness.** A device stays "live" for 1.8 × the longest gap of its own channel (2.5-20 s), so one on a
  channel visited less often doesn't drop out between visits; while locked on, other channels' devices stay
  live six times longer (they come round less often).
- **Gain per band.** The RTL8822BU's initial gain (IGI) is kept per group (2.4 GHz, UNII-1/2, UNII-2e,
  UNII-3); the OFDM / CCK false-alarm counters restart on a change of group, so 2.4 GHz's false alarms never raise
  5 GHz's floor. In this mode UNII-3's IGI never goes above 0x22 (about 6 dB above the 0x1c minimum).
- **Timing.** 110 ms a visit (one 102.4 ms beacon interval and a little, so every visit holds one whole beacon),
  devices to the app every 0.5 s. Bring-up still starts on channel 1.

The other choices (All bands, Mostly 2.4 GHz, 2.4 GHz only, 5 and 6 GHz only) keep the even sweep, now at 110 ms.
Other adapter drivers treat Police channels first as All bands.

## Lock-on (Settings › USB WiFi: lock on to police hits)

`usb/LockOn.kt`, hooked into the 8822BU driver, the frame tracker and the scan service.

**When it locks.** An access point heard by the USB adapter whose best match is a body camera or public-safety
category (Axon, Sierra AirLink, a possible police vehicle, a police network name), not on the whitelist, not quiet
as a fixed router, on 2.4 or 5 GHz. Its beacon clock must say up 48 h or less (vehicle gear restarts with the car);
Cradlepoint / Inseego / Peplink and other routers also found in shops and buses need up 24 h or less. A stronger
lead (Axon / AirLink / possible police) takes over from a weaker one (a router).

**What the adapter does.** It holds the target's channel for 1.2 s, visits the next two channels of the plan
(110 ms each), and comes back: about 83 % of the time on the target, roughly 8-9 readings a second.

**How it reads the trend.** Readings from the last 6 s go into 0.5 s bins (power mean), and a least-squares line
through the bins gives the slope in dB per second. ▲ closer at +0.7 dB/s or more, ▼ farther at -0.7 or less,
holding until the slope falls back past ±0.3; ● steady between. "Past it" when the last second is 6 dB or more
under the strongest second of the lock and it isn't getting closer. In deep (Rayleigh) fading the slope's spread is
about ±0.4 dB/s; near the edge of range a car closing at 30 m/s gives about +1 dB/s at 500 m (two-ray: 17.4 ×
closing speed / distance dB/s).

**What you see and hear.** The live read card: LOCKED ON · ch 157 · 9/s · +1.8 dB/s, the level bar and ▲ / ▼ /
● / past it, updated four times a second. On a turn (at most every 4 s): two rising chirps for closer, one falling
sweep for farther, two falling sweeps for passing; spoken as "Closer", "Farther", "Passing" when voice alerts are
on. Same mute rules as alerts.

**When it lets go.** Unheard for 8 s (not locked again for 10 s), held 3 minutes (then 1 minute without any lock),
or the card's ✕ (that unit isn't locked again for 5 minutes). Switching the setting off releases it at once.

**Log lines** (USB log, and the SDR/USB trace when traces are on):

```
lock-on: Axon … on ch 157 - holding the channel
#123 lock-on ch 157: 8.6/s, -72 dBm, +1.6 dB/s, closer      (once a second)
lock-on released (not heard for 8 s) after 41 s, 352 readings, peak -61 dBm
```

## Build and install

```
./gradlew -Prfs.foss=true :app:assembleFossLockon
```

The `lockon` build type is release-like (not debuggable, not shrunk), package `com.rfsentinel.app.lockon`, app name
"RF Sentinel Lock-on". It signs with `lockon-keystore.properties` at the project root when present (`storeFile`,
`storePassword`, `keyAlias`, `keyPassword`; keep it out of git), otherwise with the debug key. The published APK is
signed with a key kept off this repo: later builds signed with the same key install over it.

On the phone: install it next to the official app, grant its permissions, and pick it when Android asks which app
opens the USB adapter. For traces like the ones above, turn on *Log every sighting in traces*, *Record a trace
whenever scanning starts*, *Save GPS position with matches* and *Log everything the USB WiFi adapter hears*.

## Tests

`HopPlanTest` (visit counts, two band changes a cycle, every channel within 80 cycles, gaps and UNII-3 share, hot
channels, adapters missing channels) and `LockOnTest` (closer / farther / steady told apart in simulated Rayleigh
fading at least 85 % of the time, unbiased slope, hysteresis, too few readings, letting go, a stronger lead taking
over, dismiss and rest timers, "past it").

```
./gradlew -Prfs.foss=true :app:testFossDebugUnitTest --tests 'com.rfsentinel.app.usb.*'
```
