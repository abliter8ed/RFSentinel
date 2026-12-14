# Field builds: changelog

This fork of [CIS-C0/RFSentinel](https://github.com/CIS-C0/RFSentinel) keeps a set of **unofficial field builds**
of RF Sentinel, made for one setup: the app on an Android phone in a car, with a TP-Link Archer T3U Plus
(RTL8812BU / 8822BU) USB WiFi adapter, aimed at police vehicle WiFi (Sierra Wireless AirLink, Axon, police
Cradlepoints), which the drives found almost entirely on 5 GHz channels 149-165. Everything here is
receive-only, like the app itself. None of it has been reviewed or merged upstream.

Each build lives on its own branch, on top of the upstream release it was made from, so the code that made each
APK is exactly what's on its branch. `main` is upstream's plus this changelog. The APKs, with checksums and install
notes, are on the `field/apk` branch.

| Build | Branch | Based on | APK (on the `field/apk` branch) | What it is |
|---|---|---|---|---|
| **v2.51.0-lockon** (13 Dec 2026) | `field/lockon` | 2.51.0 | `RFSentinel-v2.51.0-lockon.apk` | Police-first channel hopping and lock-on (closer / farther) for the USB WiFi adapter. **Current.** |
| **v2.48.1-antenna-array v2.1** (26 Nov 2026; design notes to 13 Dec) | `field/antenna-array` | 2.48.1 | `RFSentinel-v2.48.1-antenna-array-v2.1-debug.apk` | Direction finding without turning (an ESP32 antenna array), car antenna designs, measurements. |
| **v2.48.1-directional-antenna** (23 Nov 2026) | `field/directional-antenna` | 2.48.1 | `RFSentinel-v2.48.1-directional-antenna-debug.apk` | Locate's direction sweep with a panel or Yagi antenna. Superseded by the antenna-array branch. |

They install next to the official app: the lock-on build as **RF Sentinel Lock-on** (`com.rfsentinel.app.lockon`),
the two 2.48.1 builds as a debug app also labelled RF Sentinel (`com.rfsentinel.app.debug`; one replaces the
other). The official app and its data stay as they are. Don't run two of them scanning with the same USB adapter
at once.

---

## v2.51.0-lockon: police channels first, and lock-on (13 Dec 2026)

**What it's for.** Hearing a police vehicle's WiFi from farther away with one USB adapter, and once one is heard,
telling whether you're getting closer to it or farther from it, without looking at numbers.

- **Police channels first** (new choice under Settings › USB WiFi bands, and the default in this build): every
  channel is still visited, but 5 GHz 149-165 get about 60 % of the adapter's time instead of about 20 %. 149
  (the busiest police channel) comes round about every 0.6 s, 153 / 157 / 161 / 165 within about 1.3 s,
  2.4 GHz 1 / 6 / 11 every ~2.4 s, the rest of 2.4 GHz, 36-48 and the radar channels in turn (all within ~40 s).
  RTL8812BU / 8822BU adapters only; other adapters treat it as All bands.
- **Hot channels:** a channel where a police-type device was just heard gets one more visit a cycle for 20 minutes
  (for the odd unit off 149-165, like an AirLink seen on 40).
- **Faster sweep:** 110 ms per channel (one beacon interval and a little) instead of 200 ms, devices sent to the
  app every 0.5 s instead of 2 s, and a device stays "live" according to how often its own channel comes round.
- **Gain per band:** the adapter's gain floor is kept separately for 2.4 GHz, UNII-1/2, UNII-2e and UNII-3, and the
  false-alarm counters restart on each change, so 2.4 GHz's crowd never desensitizes 5 GHz; with police channels
  first, 149-165's floor can rise at most ~6 dB.
- **Lock-on** (Settings › USB WiFi: lock on to police hits, on by default): when the adapter hears a police-type
  access point (Axon, Sierra AirLink, a possible police vehicle; Cradlepoint / Inseego / Peplink only when up less
  than a day; anything up more than 2 days counts as fixed and is skipped), it holds that channel and reads the
  access point about 8-9 times a second instead of once every ~3 s, with a quick look at two other channels every
  1.2 s. The live read card shows **LOCKED ON · channel · readings/s · dB/s** and **▲ closer / ▼ farther /
  ● steady / past it**, four times a second. Two rising chirps mean closer, a falling sweep farther, two falling
  sweeps passing (spoken too when voice alerts are on). It lets go after 8 s unheard, after 3 minutes (then 1
  minute's rest), or with the card's ✕ (that unit is ignored for 5 minutes).
- **Logging:** while locked, a line a second goes to the USB log and the SDR/USB trace (with GPS when traces
  record it): `lock-on ch 157: 8.6/s, -72 dBm, +1.6 dB/s, closer`, to tune the thresholds from real drives.
- **Build:** a `lockon` build type (release-like, not debuggable), package `com.rfsentinel.app.lockon`, app name
  "RF Sentinel Lock-on", open-source flavour (OpenFreeMap maps, no call transcripts).

Why these numbers, how the lock-on decides, and how to build: `docs/lockon/LOCKON.md` on the `field/lockon` branch.
Status: unit-tested (the hop plan and lock-on logic have their own tests; 489 tests pass), **not yet tried on the
road** as of 13 Dec 2026.

## v2.48.1-antenna-array (app v2.1, 26 Nov 2026; design notes through 13 Dec 2026)

**What it's for.** Knowing which way a device is without turning around with the phone, and getting more range
than a phone or a dash adapter.

- **Antenna array** (Settings › Alerts › Locate direction › Antenna array): fixed directional antennas pointing
  different ways, each on its own ESP32 board running the new RFS-DF sector firmware (or one antenna each of a
  multi-antenna USB adapter). Every packet heard by two antennas gives the device's side at once, so Locate shows
  a live arrow with how sure it is; with the car's GPS course it becomes a compass bearing, and bearings from along
  the way cross on the radar to place the device.
- **Antenna array setup:** each antenna live, which one is loudest, where each points (every 15°), a one-turn
  calibration, and a warning for an antenna that hears far less than the rest.
- **Amplifier** setting for an LNA on every antenna: the direction finder raises its floor and the list and radar
  take the gain back off before judging distance.
- **Firmware:** `firmware/rfs-df-sector` (XIAO ESP32-C3 / S3, ESP32-C5). Written and unit-tested on the app side,
  but **not yet compiled with the real ESP32 toolchain**.
- **Design notes:** `docs/antenna-array/ANTENNA-ARRAY-HANDOFF.md` on the `field/antenna-array` branch:
  roof pod and dash designs (v2-v4), parts and prices, NEC2 antenna models (`nec/`), Python CAD with printable STL
  files and renders (`cad/`), range measured on drives with the dash adapter, a two-ray road-reflection model of
  what more gain and height buy, and what others use for long-range WiFi detection.
- Earlier APKs of this branch (v1, 23 Nov; v2, 26 Nov) aren't published: their exact source wasn't kept, and
  v2.1 replaces them.

## v2.48.1-directional-antenna (23 Nov 2026)

**What it's for.** A sharper, longer-reaching direction from Locate's sweep.

- Settings › Alerts › Locate direction: fix the phone to a panel (~65°) or Yagi (~30°) antenna on the USB WiFi
  adapter or an ESP32 board, choose that radio under *whose readings*, and the sweep, beeps and radar line follow
  only it. The sweep fits the antenna's beam (a sharp peak) instead of the body's shadow; sweeps from two or three
  spots cross on the radar up to ~400 m away.

## Not here

- `RFSentinel-v2.51.0-fastscan.apk` and `-fastscan-range.apk` were made in a separate session whose source isn't
  available here, so they aren't published (GPL-3.0 needs the source with the binary). The lock-on build covers
  what they changed (110 ms per channel, 0.5 s updates, gain per band) and replaces their channel weighting, which
  favoured the busiest channels rather than the police ones (measured in LOCKON.md).
- Drive logs and traces: they hold GPS positions and device addresses, so they stay private. The docs quote only
  summary numbers.

## License

GPL-3.0, as upstream. Upstream's README, docs and everything not listed above are unchanged.
