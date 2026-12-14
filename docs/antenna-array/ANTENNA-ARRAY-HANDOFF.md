# Antenna array (direction without turning): design notes and handoff

This branch adds sweep-free direction finding to RF Sentinel's Locate: several directional antennas fixed
pointing different ways, back-to-back around one post (the method needs no spacing; a tight cluster avoids
blocking, reflections and flex), each heard by its own receiver, so the app shows the located device's direction
live from every packet, WiFi or Bluetooth. Nobody turns anything.

**v2 (budget redesign).** The recommended build is now eight ~$2 PCB Yagis on eight ~$4.35 Seeed XIAO ESP32-C3
boards (about $100 all in, versus about $285 for the v1 kit of ALFA panels and XIAO ESP32-S3s). See *Parts*.

**v2.1 (car build).** An SPF5189Z LNA (about $1.70) between every Yagi and its board, and the whole array in one
sealed box on four magnets at the front of the roof. The app gained an *Amplifier* setting (array setup): with it
on, the direction finder raises its floor to match, and the device list and radar take the gain back off before
judging distance. Build, placement options (grille, trunk, dash, inside, lower pod) and checks: task 6 and
*Parts (car build)*.

**v2.2 designs (C7 Audi S6).** Two compact housings for the same electronics, no app or firmware change: a slim
roof disc (40 cm round, 4.3 cm tall, monopole Yagis on a copper ground) and a dash puck (18.6 cm round, 6.3 cm
tall, dipoles round a copper can). NEC-modelled, with printable CAD: task 6b, `cad/`, `nec/`.

**v2.3 design (rectangular pod + thermal cameras).** The roof pod as a rounded rectangle, 52 × 38 cm and 4.8 cm
tall, long side along the car, with two TOPDON TC001 thermal cameras (256 × 192, 25 Hz, 56°) looking ahead and
behind through periscope mirrors, plus the wiring route into the car: task 6c.

**v2.4 (cell booster).** A weBoost Drive Reach for the car, with its antenna on the trunk lid rather than in the
pod (NEC: in the pod its transmissions would overload the LNAs), and a 2.4 GHz band-pass filter after each LNA
so no placement can swamp the boards: task 6d.

**v2.5 (v2.6 and v3 change the 5 GHz part).** The roof pod stays 6c's 2.4 GHz ring with 6d's
filters. 5 GHz WiFi and long-range Bluetooth come from one USB adapter (ALFA AWUS036AXML, MT7921AU) on the inside
of the sunroof glass, not from a second ring in the pod: NEC says a 5 GHz ring wouldn't hurt the 2.4 GHz one, but
it costs heat, power, USB ports and app work for targets that are mostly on 2.4 GHz and Bluetooth. Optionally the
thermal cameras get their own Android host to feed AR glasses: task 6e.

**v2.6 (first drives, police radio).** Four drives with a TP-Link Archer T3U Plus showed the patrol-car networks
are 5 GHz-only, almost all on channels 149-165, and heard at the adapter's floor: 6e's 5 GHz ring is now in the
build, weighted to those channels. Why real patrol cars still scored as weak matches, and four scoring rules
that would have made them certain (not written yet). Police radio: what the app's RTL-SDR support already does,
whether a list of radio systems is needed (no, only to name them), a $70 first stage and a KrakenSDR stage for
direction: task 6f.

**v3 (range first).** v2.6's ring of eight short 5 GHz Yagis gives way to two long
ones, 8 elements each, looking ahead and behind (on a road that's where the patrol cars are), each through a
filtered 5.8 GHz LNA to an ESP32-C5 that listens only to channels 149-165. Calibrated on the drives: a police
in-car router heard about 2 miles ahead and behind on an open road (1.6-2.9 mi; 1.3-1.4 mi with the road's
reflection, 6i), against 0.45 mi ahead and
0.23 mi behind for the T3U on the dash and about 1 mile for v2.6's ring; about $55 instead of $150-200, 1.5 W
instead of 6-8 W. The 2.4 GHz ring, Bluetooth and the cameras are unchanged: task 6g.

**v3.1 (twice v3's reach; current recommended setup).** The two 5 GHz Yagis move out of the pod onto it:
24-element Yagis in slim fins on the shell's top, one looking ahead and one behind, their elements 4.5 cm clear of
the copper, where a low antenna's loss toward the horizon (about 7 dB in NEC) goes away; four ESP32-C5s per fin
listen to channels 149-165 almost nonstop. Calibrated on the drives: about 4.3 mi (3.0-7.6) on an open road,
2.15× v3, for about $85-120 more (2.0-2.2 mi, 1.6× v3, once the road's reflection is counted: 6i); the pod becomes about 8.2 cm tall at the fins. What's on the market, and why
nothing off the shelf beats it: task 6h.

The app side and the ESP32 firmware are written and unit-tested. **None of it has run on real hardware yet.**
Your job: build it, flash the boards, prove it on hardware, and fix what the hardware shows. The sections below
list what to check, in order, with pass criteria.

## Where things stand

- Base: `CIS-C0/RFSentinel` 2.48.1 (commit `a810bf2`).
- First patch (already applied in this branch): **directional-antenna sweep**, a turning Yagi/panel (Settings →
  Alerts → Locate direction). Files: `Sweep.kt` (`Sweep.Pattern`), `RadioReadings.kt`, `RadarTrack.kt` antenna lines.
- This patch: **antenna array**, a new choice under *Locate direction: what turns* → "Antenna array: nothing turns".
- Build: `./gradlew -Prfs.foss=true :app:assembleFossDebug`. Unit tests: `:app:testFossDebugUnitTest`.
  On a small machine add `--no-daemon -Pkotlin.compiler.execution.strategy=in-process`.

### What v2 changed, and why (the audit)

| v1 | Problem | v2 |
|---|---|---|
| 8 × ALFA APA-M25 panels ($22 each on Amazon) | Paid for 5 GHz, which ESP32-C3/S3 can't receive. About 8 dBi at 2.4 GHz | 8 × PCB Yagi "416" ($1.92 each in a 10-pack on AliExpress). Measured PCB Yagis that size: 6-8 dBi, so about the same gain |
| XIAO ESP32-S3 (3-packs, $7.20 each on Amazon) | Dual core and PSRAM aren't needed to report packets | XIAO ESP32-C3 ($4.35 each from Seeed's own AliExpress store). Same native USB, U.FL jack. No LED |
| U.FL → RP-SMA pigtails | Fit the ALFA panels | U.FL → **SMA male** ("IPX to SMA-J"). The Yagi has an SMA socket; RP-SMA screws on but doesn't connect |
| arduino-cli `--fqbn …XIAO_ESP32S3:CDCOnBoot=cdc` | **Bug**: in boards.txt `cdc` means *Disabled*, so Serial left USB and the boards looked dead to the app | Fixed: see task 1 |
| Positions every 45° | No six-antenna layout | Every 15° (3, 4, 6, 8, 12 or 24 antennas) |
| 3 s window | A Bluetooth tag advertising every 2 s gives 1-2 packets: no confident bearing | Up to 10 s for sparse devices, unless the array moved more than 20 m |
| The array assumed to keep still within a window | Turning it during the 3 s smeared the bearing (90° of turn: median error 44°) | Each packet carries the turn since; turning now *helps* (half a turn while listening: median 5°) |
| Blink to identify boards | The XIAO ESP32-C3 has no LED | The setup screen marks the LOUDEST row: hold a phone against an antenna |
| — | A pigtail that doesn't mate (−20 dB) would silently bend every bearing | Calibration flags any antenna ≥ 6 dB off the rest, naming the likely connector fault |
| Direction 4×/s, each packet held 250 ms before use; every device reported once a second; WiFi sweep 200 ms per channel (2.6 s for 1-13) | Slower than it needs to be | Direction 10×/s; a packet goes into the estimate as soon as every live antenna has reported it; every device 4×/s (once a second on USB-UART boards); 110 ms per channel (1.4 s for 1-13, still over one 102.4 ms beacon interval each) |

### Also in this patch: the phone's own WiFi scan, back to back

Settings → Scanning → WiFi interval now takes **0 = back to back** (anything under 5 s): with "Wi-Fi scan
throttling" off in Developer options, each scan is asked for as soon as the last one's results are in
(`SCAN_RESULTS_AVAILABLE_ACTION`, then a 250 ms gap), instead of every 5 s at best. Throttled, 0 waits Android's
30 s. Pacing logic is `service/WifiPacing.kt` (pure, `WifiPacingTest`). `WifiScanEngine.requestScan()` now returns
whether Android accepted, and the engine signals each finished scan (`scanDone`); the radar line turns once per
measured scan. Check on the phone: with throttling off and 0 set, the "WiFi: scanning" log shows a request every
few seconds, results keep coming, and the phone's own WiFi connection stays usable. This can't make the phone
listen nonstop: Android only lets apps ask for whole scans of access points.

Note: `SpeedLimitsTest.theLimitAlongARouteArrivesAfterItIsAskedForAndFollowsTheRoad` (base app, untouched here)
races its own background fetch and sometimes fails right after a compile; it passes on a rerun.

### Why amplitude comparison (and not phase)

- **Phase / interferometry** needs phase-coherent receivers sharing one clock (KrakenSDR, ESPARGOS). ESP32s
  and USB WiFi adapters don't expose usable phase, and Bluetooth angle-of-arrival needs the target to send a CTE,
  which AirTags, phones and body cams don't.
- **Time difference** across a foot is about 1 ns, far below what these radios can timestamp.
- **Signal strength across spaced omni antennas** is the same within fading at any real range.
- **Amplitude comparison across directional antennas** works with cheap parts. Each antenna hears the same
  packet at a different level depending on where it points. That's what this patch does.
- **One receiver per antenna, not one radio and an RF switch**: a switched array hears each packet on one
  antenna only, so it needs many packets per bearing. Phones probing every 30-60 s and tags advertising every
  2 s don't send that many. Eight receivers hear every packet eight ways at once, and cost $4.35 each.

## Architecture

```
ESP32 sector boards (one per antenna) ──USB serial──▶ EspReader.pollDf ─┐
  firmware/rfs-df-sector                                                │  ArrayReadings (service/)
USB WiFi adapter, 2-4 chains ──RX descriptor per-chain power──▶ MonitorFrames.frame ─┤  ├─ ArrayPackets (ui/): group per packet
                                                                        │  ├─ calibration (one slow turn)
Other ESP32 firmware (OUI-Spy, Marauder…) ─per-device reports──▶ EspBoards ┘  └─ which antennas are alive
                                                                                    │
LiveRead (Locate) ──▶ ArrayLocate (ui/): window (3 s, or ≤ 10 s for sparse devices) + each packet's turn
                         │                ──▶ ArrayDf (ui/): bearing + spread + confidence
                         │  heading: phone compass / car GPS course (HeadingFusion) / none
                         ├─▶ SweepGuide "ARRAY" step (live ring + arrow), live read card text
                         └─▶ RadarTrack.line / reading (lines cross while you move → placed on radar & map)
Settings → Antenna array setup (ArraySetupActivity): positions (15°), beam, front, LOUDEST / Blink, Calibrate
```

### Files

| File | What it does |
|---|---|
| `ui/ArrayDf.kt` | The estimator (pure). For each candidate bearing (2° grid), it fits each antenna's beam (`Sweep.Pattern`) to the levels, with each packet's level free, so the device's power and distance cancel. The contrast is fitted, pulled toward 0.75 × front-to-back. Antennas that stayed silent count against bearings that would point them at the device. Each `Packet` carries `turn` (how far clockwise the array faced then, from the way it faces now): the bearing grid is shifted per packet, so a turning array averages each antenna's own errors instead of smearing. Uncertainty comes from the spread of the likelihood over bearings. Per-packet fading (σ 3 dB) averages out across packets; per-antenna static error (σ 2.7 dB: reflections, calibration) doesn't, unless the array turns. Also `calibrate()` (offsets from one turn) and `side()`. |
| `ui/ArrayPackets.kt` | Groups per-antenna reports into packets (pure). WiFi frames are matched by 802.11 sequence number (250 ms window), BLE adverts by time (30 ms, using board clocks aligned to the phone), and other firmware's per-device reports by 1.5 s windows; a packet every live antenna has reported goes out at once instead of waiting out its window. Adapter chains arrive whole. |
| `service/ArrayReadings.kt` | Runtime hub (any thread). Holds the layout, which MACs are followed, antenna liveness and rates, grouped packets with calibration applied (kept 30 s), calibration maxima, the merge filter (strongest board per second goes to the device list), and the `Target` that DF boards are told to follow (bumped version). Also sets `AntennaCheck.locateChannel` so WiFi adapters hold the target's channel. |
| `esp/DfSector.kt` | RFS-DF firmware line protocol: parser and the commands to send (pure). |
| `esp/EspReader.kt` | Detects `#RFSDF` hello in the first 4 s → `pollDf()`: parses lines, sends `TARGET/MODE/CH` on change (and every 15 s), `BLINK` on request. |
| `esp/EspBoards.kt` | Board key = USB serial (ESP32 MAC). Non-DF boards feed `ArrayReadings.reports` (rough REPORT antennas). |
| `usb/MonitorFrames.kt` | `frame(..., pathC, pathD)`. Every frame with chain powers → `ArrayReadings.chains` (cheap byte compare unless watched or calibrating). |
| `usb/Rtl8814auMonitor.kt` | `forEachFrame4`: paths C/D from jaguar PHY status bytes 23/24 (`gain_trsw_cd`, phydm), only when DRVINFO ≥ 32 bytes and OFDM. **Unverified on hardware.** |
| `usb/AntennaCheck.kt` + `Mt7921uMonitor`, `Rtl8822buMonitor` | `locateChannel` / `heldChannel`: every driver holds Locate's channel like the antenna check does. |
| `ui/ArrayLocate.kt` | Locate's array logic. Records the array's facing and position 20 times a second. An estimate every 100 ms (10 a second): over the last 3 s if 6+ packets there were heard by two antennas, else over up to 10 s (`pick()`, pure), dropping packets from before the array moved 20 m; each packet gets its turn. The shown bearing is smoothed and turned with the array. Buzz once sure (≥ 0.6). Absolute bearing via phone compass (PHONE), HeadingFusion GPS course (VEHICLE) or none. RadarTrack lines when confidence ≥ 0.5, every 3 s (or the window's span, so lines don't share packets) or 10 m moved, plus the best antenna's level as a RadarTrack reading. `position()` names a direction ("Front-right, 30°"). |
| `ui/LiveRead.kt` | Creates `ArrayLocate` when *what turns* = ARRAY. Beeps go by any radio, the sample loop delegates, `sweepText` and `sweptBearing` come from the array. |
| `ui/SweepGuide.kt` | `ARRAY` step: ring of antennas (heat = level, dim = not reporting), arrow ± spread, N marker, live text; neutral button "Array setup". |
| `ui/ArraySetupActivity.kt` | Antennas live (strongest dBm, readings/s, **LOUDEST** marker when one hears ≥ 8 dB more than the next), position spinner (every 15°), Blink, antenna type, **amplifier**, front reference, Calibrate (≥ 20 s, compass coverage shown) / Reset, and a warning for any antenna ≥ 6 dB off the rest after calibration. The rows show raw board levels (amplifier included). |
| `util/Prefs.kt` | `SweepAntenna.ARRAY`, `arrayAntennas` (`key=az;…`), `arrayOffsets`, `ArrayBeam` (**PCB_YAGI 75°, the default** / WIDE 90° / PANEL 65° / YAGI 30°), `ArrayAmp` (NONE / ONE +10 dB / TWO +19 dB), `ArrayFront`. |
| Amplifier (v2.1) | `ArrayReadings.ampDb` (set by the service at start, by Locate, and by the setup screen) and `withoutAmp()`: `EspReader` hands the device list levels without the gain, and `ArrayLocate` gives the radar the same. `ArrayDf.floorWithAmp(gain)`: the silent-antenna floor as boards report it, −94 dBm + gain − what the LNA hears better (Friis: board NF 5.75 dB behind its 1 dB pigtail vs. an NF 1.5 dB amp right at the antenna; +10 dB → −88.0 dBm, +19 dB → −79.8 dBm). Without it a silent antenna would count against bearings it couldn't have heard. |
| `ui/Sweep.kt` | `Sweep.Pattern.PCB_YAGI` = front-to-back 12 dB, 75° wide. |
| `settings/SettingsActivity.kt` | "Antenna array setup" button shown when ARRAY is picked (whose-readings group hidden). Help text. |
| `firmware/rfs-df-sector/` | Arduino sketch (core 3.x), `platformio.ini` (envs `xiao_esp32c3`, `xiao_esp32s3`, `esp32dev`, `esp32c3`), README with the protocol. |
| Tests | `ArrayDfTest` (17), `ArrayPacketsTest` (5), `DfSectorTest` (4), `ArrayReadingsTest` (5). |
| `docs/antenna-array/cad/` (v2.2) | Housings for task 6b, as code: `geom.py` (dimensions; `Slim`, `Puck`), `export_stl.py` (STLs into `stl/`), `scenes.py` + `render.py` (renders). Not part of the app build. |
| `docs/antenna-array/cad/geom_rect.py`, `export_rect.py` (v2.3) | The rectangular pod with camera bays (task 6c). |
| `docs/antenna-array/cad/scenes_v31.py` (v3.1) | Renders of 6h into `renders/v31-*.png`: the rails on the pod (outside and cutaway, with the rods, LNA, splitters and four C5s per rail), the pod on a plain stand-in sedan, and the 0.93 m roof-edge Yagis for comparison. Looks only; the fins aren't printable CAD yet. |
| `docs/antenna-array/cad/scenes_v4.py` (v4 concept) | The roof-rack array of 6i on a stand-in sedan with the S6's roof line: `car`, `close` (a stacked fin and a corner fin cut open), `top` (beams) and `drawing` (side and front elevations with dimensions) → `renders/v4-*.png`. Looks only. |
| `docs/antenna-array/nec/` (v2.2) | NEC2 models behind task 6b (`nec_ring.py`, `nec_ringplate.py`, `nec_dashfeed.py`, `nec_cuts.py` → `nec_cuts.json`), the DF check with NEC patterns (`df_designs.py`, needs `arraysim2.py`/`arraysim5.py`) and the reach figures (`designs_range.py`); v2.3 adds `nec_camera.py` / `nec_camera2.py` (cameras in front of a Yagi); v2.4 adds `nec_cell.py` → `nec_cell.json` (a cell booster's antenna near the ring); v2.5 adds `nec_dual.py` → `nec_dual.json` (a 5 GHz ring between the 2.4 GHz beams); v3 adds `nec_yagi5.py` + `nec_yagi5_opt.py` (the long 5 GHz Yagi, scipy) and `nec_yagi5_tol.py` (build errors), `nec_foreaft.py` → `nec_foreaft_7.json` / `nec_foreaft_8.json` (the two Yagis in the pod), `dwell_sim.py` (listening time) and `range_v3.py` → `range_v3.json` (reach calibrated on the drives); v3.1 adds `nec_lift.py` → `nec_lift.json` (a low antenna's horizon loss on a finite plate, and lifting it), `nec_foreaft_lift.py` (lifted 12-element Yagis in the pod), `nec_rails.py` → `nec_rails.json` and `nec_rails_tol.py` (the 24-element rails), and `range_v31.py` → `range_v31.json`; v4 adds `range_v4.py` → `range_v4.json` (reach with the road's reflection, 6i) and `nec_longrail.py` → `nec_longrail.json` (beam width of a 1.1 m Yagi). `pip install PyNEC`. |

### What's been verified (no hardware)

- All unit tests pass (whole suite, FOSS debug), and the FOSS debug APK builds.
- Estimator Monte-Carlo (Python prototype of the same model; fading σ 3 dB per packet, each antenna's own
  reflections σ 2.5 dB + calibration σ 1 dB, 8 packets):

| Array | Lost between beams | Median / 90th pct, strong (−70 dBm) | Median / 90th pct, weak (−88 dBm) |
|---|---|---|---|
| 8 × ALFA APA-M25 (v1) | 1.8 dB | 7.8° / 20° | 11.4° / 28° |
| **8 × PCB Yagi (v2)** | 1.6 dB | 9.6° / 25° | 12.9° / 34° |
| 6 × PCB Yagi | 2.3 dB | 12.1° / 32° | 14.5° / 39° |
| 4 × PCB Yagi | 3.7 dB | 16.0° / 41° | 18.9° / 60° |

- Robustness, 8 × PCB Yagi: real beam narrower (62°, F/B 14) than modelled → 8.1°; wider (90°, F/B 10) →
  11.5°. Lumpy real patterns (±2 dB ripple per antenna): 10.8° (31° p90); plus 2.5 dB calibration error: 13.7°.
- Turning during the window (8 × PCB Yagi, 10 packets): no turn 9.0°; 45° turn 9.1° (v1: 21°); 90° 8.6° (v1:
  44°); half a turn **5.2°** (v1: 89°). Turning the array slowly while it listens is a free accuracy boost.
- Sparse Bluetooth (8 × PCB Yagi, lumpy): 1 packet 15° strong / 36° weak; 2 packets 13° / 28°; 4 packets
  15° / 17°; 8 packets 11° / 14°. Hence the long window: a tag every 2 s needs about 8 s for 4 packets.
- Firmware logic was run on the host with fake radios and serial (stub headers; `g++ -fsyntax-only` clean). It
  produced correct hello, `D`, and `P` lines, plus `TARGET`, `MODE`, `CH`, `BLINK` and `*` rate limiting. **It
  hasn't been compiled with the real ESP32 toolchain** (the session that wrote it couldn't download the
  toolchain). Checked against arduino-esp32 `boards.txt` and pioarduino board files: the XIAO ESP32-C3 variant
  defines no `LED_BUILTIN` (BLINK is a no-op there; the `#ifndef` guard handles it), and both XIAO PlatformIO
  boards already set `ARDUINO_USB_MODE=1` and `ARDUINO_USB_CDC_ON_BOOT=1`. The ESP32-C3 is single-core; the
  sketch pins no task to a core, so nothing changes for it.

## Tasks, in order

### 1. Compile and flash the firmware

PlatformIO: `pio run -d firmware/rfs-df-sector -e xiao_esp32c3 -t upload`.

Arduino CLI:

```sh
arduino-cli core update-index --additional-urls https://espressif.github.io/arduino-esp32/package_esp32_index.json
arduino-cli core install esp32:esp32 --additional-urls https://espressif.github.io/arduino-esp32/package_esp32_index.json
arduino-cli compile --fqbn esp32:esp32:XIAO_ESP32C3 firmware/rfs-df-sector
arduino-cli upload  --fqbn esp32:esp32:XIAO_ESP32C3 -p /dev/ttyACM0 firmware/rfs-df-sector
# XIAO ESP32-S3 instead: --fqbn esp32:esp32:XIAO_ESP32S3:USBMode=hwcdc   (never CDCOnBoot=cdc: that disables it)
```

Likely snags:

- **BLE library API.** The sketch uses Bluedroid's `BLEScan::start(0, nullptr, false)`,
  `setAdvertisedDeviceCallbacks(cb, true)`, `onResult(BLEAdvertisedDevice)` by value,
  `getAddress().toString().c_str()`, `getPayload()/getPayloadLength()`. If the installed core's BLE library
  switched backend or signatures (3.3+ NimBLE option), adapt. Keep scanning **passive**, with duplicates on.
  Don't block in the callback.
- **ESP32-C3 memory**: Bluedroid + WiFi on 400 KB SRAM. If `BLEDevice::init` or WiFi start fails, shrink
  `QUEUE_LEN`/`TABLE_SIZE`, or move to NimBLE.
- `Serial.setTxTimeoutMs(0)` exists for HWCDC/USBCDC. It's guarded by `ARDUINO_USB_CDC_ON_BOOT`.
- **Pass:** a serial terminal shows `#RFSDF v=1 id=… chip=ESP32-C3 …` every second and `D,` lines. Typing
  `TARGET *` gives `P,` lines, and `MODE ble`, `CH 6` and `BLINK` are acknowledged with `OK …`. The `id` should
  equal the USB serial number without colons (`lsusb -v` / `udevadm info`). If it doesn't, nothing breaks, but
  note it. Check `drop=` stays near 0 on a busy street with `TARGET *`: the C3 is single-core. `D,` lines come
  four times a second (fw 0.2); if a busy street makes a board drop or its USB stall, raise `FLUSH_MS` to 500.

### 2. Boards on the phone

- Eight boards → **powered** USB hub (10 ports) → OTG → phone. Android asks USB permission once per board
  (tick "always"). Start the scan.
- **Pass:** Settings → Locate direction → Antenna array → *Antenna array setup* lists eight "ESP32 board …"
  rows, each "strongest −xx dBm · N readings a second". Holding a phone with WiFi on against one antenna marks
  that row LOUDEST. The scan notification shows "Antenna array board … live".
- Check `EspBoards` handles eight `CdcAcmPort`s at once (it keeps a map per `deviceName`), and that hub
  re-enumeration after a power blip reconnects every board.

### 3. Positions and calibration

- Set positions (Front, Front-right … every 45°) and the antenna type (Small PCB Yagi). Calibrate somewhere busy
  (a street or car park): start, turn the array once slowly over about 60 s, Finish.
- **Pass:** offsets within ±4 dB and no ⚠ warning. A second calibration repeats within about 1.5 dB. If it says
  "too little heard", calibration needs ≥ 4 devices each heard ≥ 3 times by every antenna (`ArrayDf.MIN_CAL_*`).
- Deliberately swap one SMA-J pigtail for an RP-SMA one: the warning should name that antenna (~20 dB less).
- Known weakness: the method assumes each antenna sweeps past each device once. Check it on the bench by
  swapping two boards' antennas and recalibrating: the offsets should swap.

### 4. Bench accuracy (the main proof)

- Array on a stool outside, phone fixed flat on it (front = top edge, **ArrayFront.PHONE**). Target: a phone
  running a BLE beacon app (and, separately, a WiFi hotspot on channel 1/6/11) 10-30 m away. Measure the true
  bearing with the phone's compass app or a map.
- Locate the target from the device screen; the guide shows the array step.
- **Pass:** at 8 bearings (every 45°), shown direction within ±20° in at least 6 of 8, and none worse than 45°
  with confidence ≥ 60%. Record dBm per antenna. Add a `HwLogs` line in `ArrayLocate.tick` if you need traces:
  levels, bearing, spread, window span.
- Then turn the array slowly through 90-180° while it listens: the arrow should hold on the target (compass-
  compensated) and the spread shrink.
- Tune if needed, in `ArrayDf` companion: `SIGMA_FADE_DB`, `SIGMA_STATIC_DB`, `CONTRAST_PRIOR` and the
  pattern's `frontBackDb/beamDeg` (`Sweep.Pattern.PCB_YAGI`). Measure the real Yagis' front-to-back with the
  setup screen: the target in front, then behind one antenna.
- **Slow tag**: an AirTag/Tile/SmartTag away from its owner (advertises about every 2 s). **Pass:** a bearing
  within ±25° inside 10 s of standing still. Moving more than 20 m resets the long window.
- BLE caveat: each board may hear a different advertising channel (37/38/39) of the same event, so frequency-
  selective fading differs a little more than for WiFi.

### 5. USB WiFi adapter chains (optional path, WiFi only)

- **AWUS1900 (RTL8814AU, 4 chains).** Verify paths C/D. The Antenna check screen (main screen's tools menu)
  shows chain 0 vs 1, but C/D aren't on that screen. Temporarily log `pc/pd` in
  `Rtl8814auMonitor.rxLoop`, or extend `AntennaCheck.Sample`. Cover each antenna with your hand or a metal can
  and watch which path drops. **Pass:** each of A-D reacts to its own connector, and C/D sit in the −30…−95 range
  on OFDM frames. If C/D are always null, check `drv` (DRVINFO_SZ) in the RX descriptor: the driver may request a
  shorter PHY status. If C/D look wrong, dump PHY status bytes (`stats.sample`) and compare with phydm
  `phy_status_rpt_8812` (`gain_trsw_cd` at bytes 23-24).
- Also check that the 8814AU's RF paths C/D are actually enabled for RX (BB reg 0x808 RX path bits).
- Realtek gives per-chain power on **OFDM** frames only. 2.4 GHz beacons and probe requests at 1 Mbps (CCK)
  carry none. MT76 gives chain RSSI on all frames.

### 6. In the car (v2.1 build)

**Where: outside, on the roof, at its front edge.** Not inside:
- Same phone, same commute, five runs each: about 2,456 WiFi networks from a dash/vent mount vs. 4,971 from
  the roof (thebaldgeek's reference drives, k6thebaldgeek.blogspot.com, "wardriving"). Twice the networks is
  about 4-8 dB.
- Measured vehicle penetration loss, 0.6-6 GHz, a hatchback: 3 dB average with clean glass, 6.6 dB with
  window film, 20.7 dB with metal foil (Virk et al., Aalto, EuCAP 2014). 3GPP models 9 dB (σ 5), 20 dB for
  metallized windshields. Heat-blocking tint and IR-coated windshields can make the inside unusable.
- Direction finding through glass and pillars picks up the cabin's reflections; DF practice is to get the
  antennas outside.
- At the roof's front edge, ahead is clear. The rear antennas look back across the roof and lose a few dB, the
  same every time, so calibration takes it out.

**Layout: keep eight every 45°**, Front at 0°. A front-weighted ring (0, ±30, ±60, ±120, 180) was simulated
(300 trials per case, ±2 dB ripple, 2.5 dB static error, `scratch/arraysim8.py`): no sharper ahead (median 12.4°
vs 12.1°, p90 32° vs 33° strong; 16.0° vs 15.0° weak) and a little worse behind (weak BLE p90 50° vs 43°). Its
smaller dip between beams in front (1.0 vs 1.6 dB) is worth about 5 % of range. Not worth it. For more reach
straight ahead, see *Ideas* (a ninth board, forward, detection only).

**Where else it could go** (modelled against the roof pod; street = losses only, open road adds height, since
reach goes about with √height beyond ~50 m; `scratch/range5.py`, bearings `scratch/arraysim9-11.py`):

| Spot | Reach ahead / side / behind (street; open road) | Bearings | Verdict |
|---|---|---|---|
| Roof pod, front edge | 1 / 1 / 1 | median 12°, p90 31-36° | Best |
| Lower roof pod, under 3 in | same (behind 0.96) | same | **Preferred look** |
| Inside: behind the mirror + rear window + 2 side windows | 0.88 / 0.65 / 1.04 (0.82 / 0.61 / 0.97) through clean glass; film ×0.74, metallized ×0.22 | cabin reflections: median ~20-25°, p90 53-78° | Invisible fallback |
| Passenger dash or behind the mirror only | 0.84-0.88 ahead (0.71-0.82), sides ~0.5, nothing behind | front-only cluster is worse even ahead: median 16-21°, p90 55-81° (best case, search limited to the front); devices behind get placed ahead | No |
| Grille / behind the front bumper | 0.96 (0.61) ahead, nothing behind | front-only | No: 0.6 m high, the car in front blocks it, spray/salt/radiator heat |
| Trunk lid (sedan) | 0.28 (0.23) ahead | | No: the cabin blocks straight ahead |
| Slim roof disc, 4.3 cm (task 6b) | 0.96 ahead, 0.91 between beams (NEC, against this table's model of the pod) | median 6-9°, p90 18-25° (NEC patterns) | **Slimmest roof** |
| Dash puck (task 6b) | 0.82 ahead (0.70), right 0.72, left 0.40, behind 0.47 | median 15-20°, p90 40-55°; weak ones at the sides/behind sometimes get no fix | Dash-only option |

Evidence: plastic bumpers pass microwaves (an RDForum owner measured no loss for a radar antenna behind a
painted Jeep bumper), but grille metal does (another moved his sensor from behind a BMW grille into an open
intake and more than doubled his range). Hams agree a trunk-lid antenna loses forward. Radar-detector owners
mount above the mirror ("from outside the car it's hard to even tell"); toll agencies send tags to the black
frit area by the mirror on metal-coated windshields. Parked in sun, dashboards averaged 69 °C after an hour
(ASU/UCSD, Tempe) and one test read 89 °C: past the 85 °C the LNAs are rated for. California (CVC 26708) bans objects on the
windshield outside small corner squares, and anything that reduces the driver's view through it.

**Lower pod (under 3 in).** One layer instead of two: each Yagi → SMA male-male adapter → LNA → pigtail → XIAO in a
line pointing inward, eight of them round two daisy-chained 7-port USB 2.0 hub boards (AliExpress, $4.68-7.56
each) and a 12 V → 5 V 3 A buck module in the middle. About 40-45 cm round, 6.5 cm tall. Shell: 3D-printed (best),
or an inverted 18 in polypropylene plant saucer (at least 2.5 in deep inside, UV-rated) sealed to an HDPE base
with butyl tape. Electronics sit behind each Yagi's reflector, where its back lobe is 12 dB down; calibrate after
building.

**Box (quickest build).** QILIPSU 380 × 280 × 130 mm ABS, IP67 (or any ABS/PC/PP box at least 26 cm inside both ways and 11 cm
deep: no metal walls, no carbon-filled plastic). Long side front to back. Two levels:
- Top: the eight Yagis standing up (elements vertical; vertical polarization is the one a metal roof doesn't
  null at the horizon), backs about 3 cm from the centre, tips about 13 cm out, on a plastic plate (an HDPE
  cutting board) on 30 mm nylon standoffs. Leave out the box's mounting plate if it's metal.
- Floor: the hub in the middle, the eight XIAOs and eight LNAs around it, inside the ring's footprint, at least
  3 cm below the Yagis.
- Each Yagi → 10 cm SMA male-male jumper → LNA IN; LNA OUT → the existing IPX-to-SMA-J pigtail → XIAO. LNA
  VCC → the XIAO's 5V pin, GND → GND (about 90 mA each). Snug every SMA by hand plus a quarter turn; a loose
  one costs tens of dB, and calibration will flag it.
- The firmware never transmits (passive BLE scan, promiscuous WiFi), so receive-only amps in line are safe.
  Don't flash firmware that transmits with them in.

**Mounting.** Four rubber-coated magnets (110 lb rated, M6 stud) bolted through the floor with neoprene
washers and a dab of silicone; kitchen-drawer non-slip liner under the box. Owner reports: a 3D-printed roof
fin on four 150 lb magnets over drawer liner held at 87 mph with zero movement; rubber magnet mounts carry
Starlink Minis for thousands of highway miles (95 mph reported). Wipe grit off the magnets each time; slide,
don't pull, to remove. Aluminium, fibreglass or glass roofs: stick-on steel plates (VHB) or a crossbar clamp.
At 80 mph this box sees about 7 lbf of drag and roughly 5-15 lbf of lift; four such magnets on thin roof steel
still hold well over 100 lb.

**Weather and heat.** One IP68 cable gland (PG11) and one membrane breather vent (M12) on the rear face; drip
loop on the cable. Light-coloured box: on a roof in sun it's the box's colour, not the 8 W inside, that heats it.
Take it off when parked in hot sun and for car washes.

**Power and data.** The hub stays in the box. Into the car: the hub's 12 V lead (car-plug cable, check the barrel)
and a USB 2.0 extension (A male to A female, 3 m) to the OTG adapter. Run both across the rubber of a rear
door's top weatherstrip, never pinched against bare metal (owners report cords killed by doors). Budget 1.5 A
at 5 V (eight XIAOs + eight LNAs), about 0.7 A at 12 V; the hub's adapter is 2 A.

**App.** Array setup → Amplifier → *One LNA per antenna*; Antenna type → *Small PCB Yagi*; Front → *On a car*.
Calibrate in a busy car park: one slow circle, about 60 s.

**Checks.**
- **Desense:** with the array listening, make a call or run a hotspot speed test on the phone in the car (5G n41
  / LTE B41 uplink at 2.5-2.7 GHz). Pass: no board's readings/s collapses. If one does: a 2.4 GHz SAW filter after
  each LNA (one owner measured 2.39-2.51 GHz; costs about 0.9 dB). Same if readings/s sag near cell towers.
- **LNA A/B:** an experienced wardriver warns LNAs often lower counts (mounted wrong, no gain control). Before
  trusting them, drive the same route 3-5 times with one antenna's LNA in and 3-5 times with it bypassed; compare
  that antenna's devices heard.
- **Pass (as before):** once driving ≥ 15 km/h the compass bearing appears (HeadingFusion's GPS correction).
  Radar lines from along the road cross near the target, and the map/radar places it within about 30-50 m by
  the time you've passed it. Going round a corner shouldn't throw the arrow (turn compensation).

### 6b. Two compact versions for a C7 Audi S6 (v2.2 designs)

The S6 (C7, 2013-2018) has a steel roof (aluminium hood, doors, front wings and trunk lid: magnets hold only on
the roof), a tilt/slide glass sunroof at the front of the roof, the shark fin at the back, and a passenger airbag
that deploys from the top of the dash. Both designs keep eight directions (sector 0 forward) and the v2.1
electronics (8 × XIAO ESP32-C3, 8 × SPF5189Z, two 7-port hub boards, 12 V → 5 V buck); only the antennas and
the housing change.

Where the numbers come from: NEC2 (PyNEC 2.4.1, 2.44 GHz) models in `nec/`, every pattern being the *embedded*
one (all eight antennas present, the others terminated in 50 Ω); bearings from the DF simulator with NEC's
patterns as the truth and the app's patterns as the model (`nec/df_designs.py`); reach from task 7's link budget
(`nec/designs_range.py`). CAD in `cad/` (Python, trimesh + manifold3d): `python3 export_stl.py` writes the STLs,
`python3 scenes.py A_ext|A_cut|B_ext|B_cut` the renders (Embree ray tracer, `pip install embreex`).

**A. Slim roof disc: 40 cm round, 4.3 cm (1.7 in) tall.**
- Why it can be this low: on a ground plane an antenna only needs to be a quarter-wave (30 mm) tall. Each
  direction is a 4-element monopole Yagi, brass rods standing on a copper disc: the top half of a dipole Yagi,
  the copper (coupled to the roof) supplying the bottom half. Still vertical polarization.
- Layout, from the centre, sector k at 45k°: reflector 86.0 mm, driven 110.6 mm, directors 135.2 and 159.7 mm
  (0.2 λ apart); rod heights above the copper 30.4 / 28.8 / 27.0 / 26.7 mm, 1/16 in (1.6 mm) brass rod. Copper
  ground disc 350 mm across (0.3 mm copper sheet, or overlapping 50 mm copper foil tape with conductive adhesive)
  on the printed 388 mm tray `slim-tray.stl`, whose holes are the drilling jig.
- Feed: the driven rod stands in a 4 mm clearance hole in the copper; an RG316 SMA-male pigtail's braid is
  soldered to the copper at the hole, its centre to the rod, and the coax lies on the copper running inward to the
  LNA. Reflector and directors are soldered to the copper. NEC feed 26 + j0 Ω: 0.45 dB of mismatch, no matching
  network.
- Electronics inside the reflector ring (r < 80 mm): LNAs radial, XIAOs between them, hubs and buck stacked in the
  middle, under 25 mm tall.
- Shell `slim-shell.stl`: ASA, 2.5 mm wall, about 400 g, 3 mm over the tallest rod tip (a printer smaller than
  400 mm: the four `-quarter-` files are 200 × 200 mm, joined inside with the splice strips). Light colour or body
  colour; no metallic or chrome finish, no carbon-filled filament. The plastic may pull the rods 1-2 % low in
  frequency: harmless.
- Mounting: eight rubber-coated 43 mm magnets (M5) in the tray's pockets at r = 125 mm, between sectors (under
  the copper, so the antennas don't see them); drawer liner under the rest; butyl tape between shell and tray;
  cable out through the notch at the back. At 80 mph: about 1 lbf of drag and up to ~9 lbf of lift; eight such
  magnets keep well over 50 lb on thin roof steel through rubber.
- On the S6: centred on the roof behind the sunroof glass, ahead of the shark fin. It needs about 50 cm of steel
  between the glass's rear edge and the fin: measure first, keep 5 cm or more from the glass, and try the sunroof
  tilt with it in place. Short of room: a 2-element ring (reflector at 61 mm, driven at 86 mm) makes a 24 cm disc,
  2.3 dB weaker ahead in NEC.
- Performance (NEC, 0.6 m ground plate, 3° above the horizon): 6.5 dBi ahead, 4.3 dBi between beams, beam 54°
  wide, back 19-28 dB down. In task 7's budget, a BLE tag at about 220 m ahead and 182 m in the worst direction,
  against 230 / 200 m for the pod as task 7 models it (7 dBi, an estimate for the 416s, no roof effect), and about
  7.8× the phone in the car. The same Yagis full height (dipoles, a ~6.5 cm pod) model 3-4 dB stronger: that is
  the price of the low profile against a well-built tall one.
- Bearings (NEC pattern as the truth, roof-like errors: ±2 dB ripple, 2.5 dB static, 3 dB fade): median 6-9°,
  p90 18-25°, ahead, sideways and behind alike. App: Antenna type → *Panel (about 65°)* (*Small PCB Yagi* gives the
  same numbers).

**B. Dash puck: 18.6 cm round, 6.3 cm (2.5 in) tall.**
- Why it's built differently: the dash has no big ground plane, so each direction is a full half-wave dipole
  (54 mm) standing 18 mm off one face of an octagonal copper can, 120 mm across the flats and 55 mm tall. The can
  is the reflector for all eight and the shielded box the electronics live in. NEC (free space): 8.1 dBi, beam 70°
  wide, back 14-17 dB down, feed 40 + j3 Ω. Don't shrink the can: at 85 mm across the back is only 4-6 dB down,
  too little contrast for bearings, so about 19 cm is the floor for the puck.
- Dipoles: two 26 mm arms of 1/16 in brass rod, 2 mm feed gap, centred on the can's mid-height, 78 mm from the
  centre. Each is fed by RG316 running straight into the can at mid-height: braid to the lower arm and soldered to
  the can at the entry hole, centre to the upper arm. NEC: no balun needed, 0.35 dB against an ideal balanced feed.
- Can: `puck-can-frame.stl` + `puck-can-lid.stl` covered in copper foil tape (overlapping seams, soldered at the
  coax entries), or any metal tin 120-130 mm across and about 55 mm tall. Electronics inside on two levels.
- Radome `puck-radome.stl`: ASA (PLA softens on a hot dash), matte dark grey (a light colour reflects in the
  windshield), vent holes in a top ring and round the low sides; `puck-base.stl` locates the dipole feet.
- Where: the passenger airbag deploys from the top of the dash, and Audi's A6 manual (2020 edition) says not to
  secure or carry objects in the airbag deployment zone, "especially on the steering wheel, on the instrument
  panel". Keep the puck off the airbag door, out of the space between the door and the windshield and out of the
  space between the door and the passenger: in practice the outboard corner, about 5 cm in from the A-pillar trim.
  It needs about 21 cm of clear dash outboard of the door's outline: find the outline (the seam often shows at a
  low angle with a torch) and measure before printing. Its front edge goes where the glass is at least 7 cm above
  the dash (about 14 cm back from the glass's base). Fix it with 3M Dual Lock (a 5 × 5 cm patch); a non-slip mat
  won't hold 0.6 kg in a crash.
- Sightline: from a typical driver's eye its top is about 4.5° down at the passenger corner; at ~50° right it hides
  a strip of road surface roughly 9-15 m out, nothing at head height. CVC 26708(a)(2) still applies.
- Windshield: a metal-coated (IR, Siglasol-type) windshield blinds it ahead (15-20 dB). Test before building:
  the phone's WiFi scan count on the dash with the doors shut vs. outside, or look for a dotted toll window by the
  mirror.
- Heat: dash tops reach 69-89 °C parked in sun; the XIAOs and LNAs are rated to 85 °C, and about 8 W is inside.
  Unplug it and take it in (or use a sunshade) when parked in sun.
- Performance (NEC gain less 1.5 dB for grazing over the hood and cowl and 2 dB for clean glass ahead; 5 dB to the
  right, 12 dB left through the driver, 10 dB behind): a BLE tag at about 188 m ahead on a beam, 162 m between
  beams (0.82× the roof pod in town, a further ×0.85 on open roads for the lower height), 165 m right, about 90 m
  left and 100 m behind; about 6.7× the phone in the car, ahead. Bearings (cabin errors: ±4 dB ripple, 4 dB static,
  4 dB fade): median 15-20°, p90 40-55°, and some weak devices at the sides and behind get no fix. App: Antenna
  type → *Patch or wide panel (about 90°)*.
- Verdict: it works, mostly ahead. The roof disc beats it in every direction and has no airbag, heat or windshield
  caveats.

**Parts on top of the v2.1 electronics** (prices seen 27 Nov 2026, Black Friday; Amazon unless noted):

| Part | Disc | Puck | Where, price | Notes |
|---|---|---|---|---|
| Rubber-coated neodymium magnets, 43 mm (1.69 in), 30 lb, M5 | 8 | – | 4-pack $9.99 (4.5★, 535), so $19.98 | Six neodymium discs inside each. AliExpress U-POLEMAG "STC43" 4-pack $3.10 (deal; $9.60 after) doesn't say what magnet is inside; one similar listing turned out to be ferrite, too weak for a roof |
| Brass rod 1/16 in (1.5 mm) × 12 in | 4 | 2 | Sutemribor 30-pack $9.99 (4.7★, 1.1K) | One pack does both, with spares |
| SMA male-male RG316, 30 cm, cut in half | 5 | 5 | AliExpress 5-pack (4.9★, 3,000+ sold): $0.99 one-time deal, $6.98 after | Each cable makes two 15 cm pigtails. Replaces the v2.1 10 cm jumpers |
| Copper foil tape 2 in × 33 ft, conductive adhesive | ~2.5 m | ~0.7 m | Kirecoo $7.99 (4.8★, 1.6K) | Owners say it solders easily. Overlap the strips 1 cm |
| ASA filament | ~0.9 kg | ~0.35 kg | Polymaker 2 kg black + white bundle $29.99; single 1 kg black: Overture or Elegoo $16.99 | White for the disc (or paint it body colour), black for the puck |
| Butyl seal tape 3/4 in × 30 ft | 1 | – | Dicor BT-1834-1 $8.29 (4.7★, 13.1K) | Shell to tray. Plus a rubber grommet or silicone for the cable |
| 3M Dual Lock SJ3550, 1 × 2 in, 8 pieces | – | 1 | $9.99 (4.5★, 95); the 1 in × 4 ft roll is $16.99 (918) | Two pairs side by side under the puck |

Totals: disc about $71-77, puck about $46-52, both about $94-100. Building either one, you can skip these v2.1 parts:
the 416 PCB Yagis, the IP67 box, the 110 lb magnets, the breather vent and the 10 cm jumpers.

### 6c. Rectangular roof pod with two thermal cameras (v2.3)

The slim disc of 6b reshaped into a rounded rectangle, **52 × 38 cm and 4.8 cm (1.9 in) tall**, long side along the
car, with a thermal camera looking ahead and one looking behind. The antennas, LNAs, boards and hubs are exactly
6b's; nothing changes in the app or firmware. CAD: `cad/geom_rect.py` (`Rect`), `cad/export_rect.py` (STLs into
`stl-rect/`: whole parts plus six 175 × 190 mm tiles each for a 220 mm bed), renders `python3 scenes.py
C_ext|C_rear|C_cut`.

**Layout** (x forward, from the centre): the 8 × 4-element monopole Yagis of 6b (reflector 86 mm, then 110.6,
135.2, 159.7 mm; rods 30.4 / 28.8 / 27.0 / 26.7 mm), electronics inside the reflector ring, copper ground about
480 × 336 mm on the printed tray `rect-tray.stl` (drill jig holes, 12 magnet pockets: eight at 125 mm between
sectors, four near the ends). Shell `rect-shell.stl`: superellipse plan (exponent 10), flat top falling off at the
edges, 2.5 mm ASA.

**Cameras.** Each TC001 (71 × 42 × 14 mm) lies flat, lens up, long side along the car, with a 22 × 18 mm
front-surface mirror at 45° over the lens; it looks out through a 25 mm infrared window seated in the shell
(glass, acrylic, polycarbonate and ASA all block thermal infrared; germanium, zinc sulphide, zinc selenide and thin
polyethylene pass it). Front camera: centred, its inner end 12 mm past the front Yagi's tip, window at x = 248 mm,
28 mm above the roof. Rear camera: same at the back but 130 mm right of centre, so the shark fin stays out of its
view; aim it about 5° outward. Mount the mirrors on plastic, not touching anything metal.

Why flat, with a mirror: NEC (`nec/nec_camera.py`, `nec_camera2.py`; the 6b ring on a 0.6 m plate, camera
bonded to the ground) shows what a camera in front of the front Yagi does to its gain straight ahead, 3° up
(6.9 dBi without one):

| Camera in front of the front Yagi | Gain change ahead | Back-to-front |
|---|---|---|
| TC001 standing up (71 × 42 mm face forward), 12-37 mm past the tip | −9 to −11 dB | 5-7 dB (19 without) |
| Same, 123 mm past the tip | −6.7 dB | 6 dB |
| 26 mm cube (typical drone/FPV thermal module), 37 mm / 123 mm past | −3.3 dB / −0.7 dB | 6 / 13 dB |
| 25 × 19 mm on its side (P2 Pro size), 37 mm past | −1.3 dB | 12 dB |
| **TC001 flat + loose mirror**, 37 mm / 12 mm past | +0.5 dB / no net change (gain +0.7, match −0.75) | 20 dB |

A camera's height above the copper is what matters: ~15 mm is harmless, 20-40 mm acts like an extra antenna
element. Keep anything taller out from in front of the Yagis.

**What the cameras see.** TC001: 256 × 192 at 25 Hz, 56.0° × 42.2°, 3.2 mm lens, 40 mK, 0.35 W, UVC (it shows up as
a 256 × 384 YUYV camera: top half picture, bottom half 16-bit temperatures; Les Wright's PyThermalCamera reads it
on Linux). About 0.22° per pixel: a person is ~2.6 pixels wide at 50 m. Ahead, the camera sits about 70 cm behind
the top of the windshield, so the roof hides the road nearer than about 10 m in front of the bumper; behind, the
road shows from about 3 m behind the bumper. Rain drops and grime on the windows block thermal infrared: wipe them.

**Heat.** The TC001 is rated −10 to +50 °C. Parked in sun the pod gets hotter than that (the cameras are off then);
on hot days it can while driving too. Light colour, and the M12 breather vent from the v2.1 list.

**Viewing.** TOPDON's TC View app shows one TC001 at a time. Showing both at once needs a two-camera view (an RF
Sentinel screen reading both UVC streams, e.g. with the AndroidUSBCamera library); generic "USB Dual Camera" apps
want MJPEG or H.264 for two streams. USB load: two TC001s at 25 frames/s are about 4.9 MB/s each, about 80 Mbit/s
with the boards: fine on USB 2.0.

**Wiring into the car (array and cameras together).** One USB cable (data) and one 12 V pair leave the pod's
right side, both flat so the door seal closes around them. Nothing goes through the shark fin: its base fills its
roof hole (one Torx bolt from inside, the antenna leads plugged in from below), its gasket is the C7's known leak
point, and it carries the nav GPS.
1. Across the roof, about 40 cm, to the right edge just behind the B-pillar. First lay a strip of clear
   paint-protection film along the path, under the cables, not over them (film can't stick right beside a cable,
   and air works under it at speed). Cable-tie the cables to the tray at the pod's exit so a tug never reaches the
   plugs, pull them taut (over the crowned roof a taut cable lies down by itself) and hold them with three
   rubber-coated 43 mm magnets carrying small printed clips, about 12 cm apart, the last just before the roof
   curves down. Tip the magnets off to remove them; don't drag them.
2. Over the edge and under the rubber seal at the top of the rear door opening, about 10 cm behind the B-pillar,
   where the seal is straight and the door barely moves (and it's opened less than the front door): ease the seal
   off its flange, lay the flat cables over the flange, press it back. Close the door slowly: normal latching
   force, nothing pinched against bare metal.
3. Inside: forward under the headliner edge, then down the A-pillar inside the rubber door seal, not across the
   face of the curtain airbag that runs along the roof rail. Tie to the car's own wiring every 15-20 cm.
4. 12 V: an add-a-fuse on an ignition-switched fuse in the panel behind the right end cover of the dash (the C7 has
   panels at both dash ends and on the right side of the trunk; confirm with a test light that it's switched), a
   3 A fuse in the tap's second slot, ground to a body bolt. About 10 W in all (0.8 A at 12 V).
5. USB under the dash to the phone through a USB-C hub that passes charging (PD), so the phone charges while it
   hosts the pod. About 3 m of USB (USB 2.0 allows 5 m) and 3 m of 18 AWG pair. (To show the cameras in AR
   glasses, see 6e: either this hub needs a video port, or the cameras get their own cable and host.)
6. Test: hose the top of the door (no drips inside), then a highway drive (no flapping or whistle, both cameras
   still streaming). Look at the clips and the seal again after a week.

A no-cable-outside alternative is a 25 mm hole of its own under the pod's back end, just ahead of the fin, with
a Scanstrut DS-HD6 double cable seal ($31.26, two 5-6 mm cables, 22 mm tall). It's reached by lowering the rear
of the headliner (rear grab handles, rear lights, C-pillar trims, clips at the back), must miss the sunroof
cassette (the glass slides back into it under the roof), the roof bows and the curtain airbags, and is permanent.

**Fit on the S6.** It needs about 60 cm of clear roof between the sunroof glass's rear edge and the shark fin
(52 cm plus gaps). Measure first.

**Better cameras.** 640 × 512 at 50 Hz with UVC: AliExpress about $470-575 each after store coupons (4 mm lens, about 88° wide);
384 × 288 at 50 Hz: $417-535 each; 256 × 192 at 50 Hz with a 4 mm lens (about 42° wide): $187-206. Alibaba
(WINBIG) lists "640 × 512, 50 Hz" modules at $178-258, which needs an inquiry to confirm what that buys. All of
these are 26-35 mm cubes: too tall for the antenna pod (table above), so they'd need their own housings (front
strip of the roof, trunk lid) and cable runs. Listings selling "512 × 384", "384 × 384" or "640 × 480" are
usually upscaled (TOPDON's TC001 Mini is 96 × 96).

**Parts on top of the 6b disc list** (prices seen 27 Nov 2026, Black Friday):

| Part | Qty | Where, price | Notes |
|---|---|---|---|
| TOPDON TC001 (Android/PC), 256 × 192, 25 Hz | 2 | Amazon $159.99 each (was $249.99; 4.6★, 1,172) | TOPDON's own site: $260 |
| Infrared window, 8-14 µm, ≥ 20 mm | 2 | eBay surplus germanium about $40 + $5.50 each; AliExpress zinc sulphide 20 × 2 mm $69 | Or 0.1-0.2 mm polyethylene film: free, loses 20-30 %, scratches |
| Front-surface mirror, 5.5 × 8 in | 1 | Amazon $12.98 (4.2★, 53) | Cut two 22 × 18 mm pieces |
| USB-C (female) to USB-A (male) adapter, data | 2 | any | Cameras into the hub |
| Rubber-coated 43 mm magnets, 4-pack | 4 (not 2) | Amazon $9.99 each | 12 magnets for the bigger pod, 3 for the cable clips |
| ASA filament | ~1.2 kg | Polymaker 2 kg black + white $29.99 | Instead of 6b's amount |
| Add-a-fuse kit (standard, mini, micro2, low-profile) | 1 | Amazon TMH $9.99 (4.8★, 26) | |
| Flat USB-A to USB-C cable, 10 ft, data | 1 | Amazon ANLINK 2-pack $11.99 (4.6★, 355) | Listed for charging and data; many flat USB extensions are power-only (Itramax's say so). Adapter to the hub's input at the pod; check both cameras stream at 25 Hz before fitting it |
| Flat 18 AWG two-wire, 30 ft; ring terminal | 1 | Amazon $11.39 (4.8★, 101) | Copper, not copper-clad aluminium |
| Clear paint-protection film, 6 × 60 in | 1 | Amazon XPEL $13.69 (4.4★, 1,281) | A strip under the cable path |
| USB-C hub with PD pass-through | 1 | any | Phone charges while hosting |

Cameras, windows and mirror come to about $425; with the pod and wiring extras, about $560 on top of the 6b disc
parts.

### 6d. Cell signal booster (v2.4)

A vehicle booster's outside antenna transmits whenever a phone in the car does, up to about half a watt, and the
array's SPF5189Z LNAs are wideband (50 MHz-4 GHz): they amplify the booster's 700 MHz-1.9 GHz uplink as readily as
2.4 GHz. So the question is distance and filtering.

**What NEC says** (`nec/nec_cell.py` → `nec_cell.json`). The 6b ring on an ideal flat metal roof (perfect ground:
a worst case; the real roof's curve, the sunroof opening and the roof's rear edge all reduce coupling), the kit's
4 in whip as a 102 mm wire transmitting, each driven element into 50 Ω (its LNA). Full uplink is the Drive Reach
manual's maximum per band, conducted (25.4-26.9 dBm), cable loss ignored.

| Booster antenna | From the pod's centre | Worst coupling, 1.7-1.9 GHz | Worst LNA input, full uplink | 2.44 GHz gain change |
|---|---|---|---|---|
| In the pod (a corner) | 0.27 m | −23.8 dB | +3.0 dBm | up to −0.7 dB |
| On the roof, 0.5 m away | 0.5 m | −29.0 dB | −2.1 dBm | within 0.15 dB |
| Roof's front corner | 0.92 m | −34.2 dB | −7.3 dBm | within 0.15 dB |
| Trunk lid (modelled level with the roof) | 1.5 m | −35.9 dB | −9.0 dBm | within 0.2 dB |

At 700-850 MHz the coupling is 13-18 dB lower everywhere.

What that does: the SPF5189Z compresses at 22.7 dBm out with about 19 dB of gain, so at about +3.7 dBm in. In the
pod the booster would push the nearest LNAs to that point, which skews the sector-to-sector RSSI comparison the
bearings come from. Wherever the antenna goes, each LNA hands its board the uplink 19 dB stronger (up to about
+10 dBm even from the trunk lid), and Espressif rates Bluetooth out-of-band blocking (30 MHz-2 GHz) at −9 dBm for
the ESP32-S3, the C3's sibling. Hence a 2.4 GHz band-pass filter after every LNA: at 30 dB or more of rejection
at 1.7-1.9 GHz the boards see −20 dBm or less from the trunk lid. In the pod it would also take a filter in front
of every LNA (about 2.5 dB of loss: about 19 % less reach in every direction), the 4 in whip would stand 2.5 in
out of the shell (the FCC's consumer-booster rules allow only the maker's specified antennas, so no swapping in a
flatter one), and the cameras and USB would sit in 25-45 V/m of 1.9 GHz field (consumer electronics are typically
tested at 3-10 V/m; about 5 V/m from the trunk lid).

**The build.**
1. Booster: weBoost Drive Reach (470154). 50 dB gain; bands 12/17 and 13 (700 MHz), 5 (850), 4 (1700/2100),
   2/25 (1900). That covers most of AT&T's and Verizon's 4G/5G bands and part of T-Mobile's (not its 600 MHz or
   2.5 GHz), and nobody's C-band. It needs some signal to work with.
2. Outside antenna (the kit's 4 in magnet whip) on the trunk lid, centred, about 10 cm in from the back edge: at
   least 12 in from the rear window, as the manual asks for windows, sunroofs and other antennas, and below the
   roof line, so the roof's rear edge stands between it and the array (and hides it from the rear camera). The lid
   is aluminium: use the kit's adhesive steel disk. Cable into the trunk under the lid's seal near a hinge, with
   slack for opening. Trade-off: the cabin shadows towers straight ahead at low angles; sides and behind are
   clear. Take the whip off for car washes (manual).
3. Booster in the trunk (its bracket) or under the passenger seat. Inside antenna on the side of the passenger
   seat or on the dash, 18-36 in from where phones are used, never where an airbag deploys. Power from the kit's
   own 12 V adapter (the manual says to use only it); if that socket stays live with the car off, switch the
   booster off for long parking.
4. Array: a 2.4 GHz SAW band-pass filter between each LNA's output and its XIAO. After the LNA it costs about
   0.2 dB of noise figure (about 2 % of reach); in front of it, about 2.5 dB. Stack each filter over its LNA (a
   second layer, still under 25 mm) and join them with a 10 cm SMA male-male jumper. The filters also keep phones
   transmitting inside the car out of the boards.
5. Register the booster with your carrier (FCC rule; each carrier has an online form).
6. Test: park about 10 m from a fixed beacon in a weak-signal spot and watch its per-sector RSSI in the app while a
   phone calls or uploads, booster on and off. More than about 1 dB of change: check the filters, or move the
   antenna further back.

Fallback if the booster struggles with towers ahead: the roof's front corner, over the windshield and off to one
side. The filtered array copes (−7.3 dBm at the LNA, worst case) and the forward camera can't see it (39° off its
axis; it sees ±28°), but it's within 12 in of the windshield and sunroof, so the booster may turn itself down to
avoid feedback. The pod itself doesn't change.

**Parts** (prices seen 27 Nov 2026, Black Friday):

| Part | Qty | Where, price | Notes |
|---|---|---|---|
| weBoost Drive Reach (470154) | 1 | Amazon $424.99 (−15%, list $499.99; 3.8★, 1,463) | Owners: easy to install; results vary, some see only 1-2 more bars, and some units fail within a year. HiBoost's car kit is $403.74 (4.4★, 177), but its listing gives no power or band figures |
| 2.4 GHz SAW band-pass filter, SMA | 8 | AliExpress (Kindhearted Store, 4.8★, 102 reviews, 1,000+ sold): $1.59 for the first, $8.26 after | One review lists a 2.39-2.51 GHz passband; with a NanoVNA, check for 30 dB or more down at 1.7-1.9 GHz |
| SMA male-male RG316 jumper, 10 cm, 5-pack | 2 | AliExpress (4.9★, 3,000+ sold): $0.99 one-time deal, about $5.50-7 after | LNA → filter |

About $490 in all.

### 6e. Recommended setup (v2.5; v3's 5 GHz part is in 6g)

| Job | Antenna | Where | Status |
|---|---|---|---|
| 2.4 GHz WiFi and Bluetooth, with bearings | 8 × 4-element monopole Yagis on copper; per sector an SPF5189Z LNA, a 2.4 GHz SAW filter and a XIAO ESP32-C3 | Roof pod (6c, 6d) | Build |
| 5 and 6 GHz WiFi, detection only | ALFA AWUS036AXML (MT7921AU) with its two antennas | Inside the sunroof glass | Build |
| Bluetooth long range (LE Coded) | The same adapter's Bluetooth | Same | Comes with it |
| Thermal, ahead and behind | 2 × TOPDON TC001 behind periscope mirrors | Roof pod (6c) | Build |
| Cell, 700 MHz-1.9 GHz | weBoost Drive Reach whip | Trunk lid (6d) | Optional |
| 5 GHz with bearings | 8 × 2-element Yagis outside the 2.4 GHz ring | Roof pod | Deferred (below); in v2.6 (6f); replaced in v3 by two long Yagis ahead and behind (6g) |

**The adapter.** MT7921AU is the only adapter chip RF Sentinel's testers have confirmed (WiFi and Bluetooth).
The app drives it receive-only on 2.4, 5 and 6 GHz and uses its Bluetooth as a second LE scanner, with LE Coded
long range. Its driver and USB ID (`0e8d:7961`) are in the public releases too (2.45.0, marked Latest, and the
2.46-2.50 prereleases), so it works before this branch is built. The AXML has a USB-C port and comes with a
USB-C / USB-A cable, a suction-cup mount and a screen clip.
1. Test on the phone first: plug it straight into the S23 while scanning and allow USB access on the prompt.
   Settings → External hardware → *USB WiFi bands*: *All bands* (the default) for the count; *5 and 6 GHz only*
   gives those channels more listening time (the app's own note: police in-car networks are usually on 5 GHz).
   Ten minutes in a busy spot with it, ten without. Its card there counts the access points and devices it hears
   (the count matches the device list since 2.43.0), and what it adds carries the purple USB WIFI or the USB BT
   badge.
2. In the car: on its suction cup inside the sunroof glass with the shade open, antennas standing, its cable
   along the headliner and down the A-pillar with the pod's cables to the cabin hub, through a USB 2.0 port or
   extension (monitor mode needs little bandwidth, and a USB 3 link radiates noise across 2.4 GHz right at the
   adapter). If it hears fewer devices there than on the windshield behind the mirror, use the windshield (some
   glass is metal-coated).
3. Not in the pod: with its antennas standing it's far taller than the pod's 4.8 cm, and anything 20-40 mm tall
   in front of a Yagi acts as an extra element (the camera table in 6c).

It never transmits (README, *Receive-only*), so it can't desense the boards. Modelled reach, task 7's link budget
(n 2.7, 3 dB for polarization; the adapter about 3 dBi, −95 dBm at 1 Mbps and −91 dBm at 6 Mbps; the car body
costing 6 dB at 2.4 GHz and 8 dB at 5 GHz from the cabin, the sunroof glass about 2 dB):

| Target | Adapter in the cabin | On the sunroof glass | 5 GHz ring, if built | 2.4 GHz ring |
|---|---|---|---|---|
| 5 GHz network, +20 dBm | 116 m | 194 m | 268-332 m | — |
| 5 GHz device, +10 dBm | 49 m | 83 m | 114-141 m | — |
| 2.4 GHz network, +20 dBm | 353 m | 497 m | — | 984-1,187 m |
| 2.4 GHz device (probes), +10 dBm | 151 m | 212 m | — | 420-506 m |

The rings are given between beams and straight ahead (NEC plate gains, filter included); task 7's table used a
flat 7 dBi Yagi.

**Why not the 5 GHz ring yet.** `nec/nec_dual.py` → `nec_dual.json` (perfect ground, 3° up; each driven element
not being measured is a 50 Ω receiver). The geometry: 8 × 2-element monopole Yagis between the 2.4 GHz beams
(22.5° + 45° steps), reflector at r = 165 mm, driven element 10.9 mm further out, 13.3 and 12.3 mm tall, on the
same copper. A straight copy of the 2.4 GHz element ratios is badly tuned across 5.15-5.85 GHz (front-to-back
4.6 dB at 5.5 GHz, below 0 at 5.82); these two elements came out best over the band in a sweep of 2- and
3-element versions.

| Ring measured | Band | Ahead, change with the other ring | Between beams | Front-to-back with the other ring |
|---|---|---|---|---|
| 2.4 GHz | 2,412-2,472 MHz | +0.10 to +0.12 dB | +0.05 to +0.07 dB | 19.7 dB at 2,440 (18.9 without) |
| 5 GHz | 5,180-5,820 MHz | −0.6 to +0.4 dB | −0.2 dB | 9.5-11.6 dB |

Neither ring hurts the other; the 5 GHz beams are broad (front-to-back about 10 dB against 19), so its
bearings would be rougher. The costs are elsewhere: 8 × XIAO ESP32-C5 ($11.04 each), eight 5 GHz LNAs and
filters, a third hub and a 5 A buck, about $150-200; about 6-8 W more in the pod (about 17 W in all, with the
TC001s rated to 50 °C), the 3 A buck past its limit, about 21 USB devices, a crowded centre; and firmware (a 5 GHz
channel plan in `rfs-df-sector`, which hops 1-13 today) plus app work (positions at 22.5° + 45° steps are off
the setup screen's 15° grid, and `ArrayLocate` would need a second ring) before it gives a bearing. What it buys:
Axon Fleet patrol cars run a dedicated 5 GHz in-car network (Axon's Fleet network guide requires 5 GHz), and RF
Sentinel already names those networks ("Axon12-5g"); most other flagged gear is on 2.4 GHz or Bluetooth. Build
it if the adapter keeps finding 5 GHz-only patrol networks on your routes. (It did: 6f.)

**Long-range Bluetooth.** Through the adapter, not the sector firmware: scanning LE Coded on the C3s would split
each board's Bluetooth time between the two PHYs, about halving how often it hears ordinary (1M) adverts, and
few devices advertise on Coded.

**Thermal cameras on their own host, and AR glasses (optional).** The TC001 needs a host running TOPDON's app
(Android, or TopView on Windows; on Linux it's a plain UVC camera). To keep the S23 free for RF Sentinel and its
one USB-C port free of video:
1. Host: an XREAL Beam Pro (Android with Google Play; two USB-C ports, one driving glasses over DisplayPort, the
   other for charging, which also takes USB devices: an owner runs a USB camera and glasses on it at once with a
   generic camera app). TC View on it isn't confirmed: try it inside the return window.
2. The cameras leave the pod on their own flat USB cable (the ANLINK pack has two) from a small USB 2.0 hub in
   the pod, instead of the boards' hubs; at the cabin end into the Beam Pro's second port through a small PD hub,
   so it charges. One more flat cable under the door seal.
3. TC View shows one camera at a time, as on the phone.
4. Glasses: any DisplayPort Alt Mode display glasses, wired, in plain mirror mode (anchoring, 2D-to-3D and
   upscaling modes add processing; wireless casting adds far more). 60 Hz from the host is plenty for a 25 Hz
   camera.
5. To keep the S23 as the host instead, swap step 5's hub in 6c for one with a USB-C DisplayPort port as well as
   USB-A and PD in (StarTech HB31C3A1CDPPD3), and bench-test phone, glasses, pod and charger together first:
   owners report hubs where glasses didn't light up or the phone barely charged.

Not for the driver: Illinois banned AI smart glasses for drivers outright (Public Act 104-0682, 31 Jul 2026), and
many states bar video screens the driver can see. For the driver, a dash screen.

**Parts** (prices seen 27 Nov 2026, Black Friday):

| Part | Qty | Where, price | Notes |
|---|---|---|---|
| ALFA AWUS036AXML (MT7921AU), WiFi 6E + Bluetooth 5.2 | 1 | Amazon $69.85 (4.3★, 466) | USB-C port; USB-C / USB-A cable, suction cup and clip included. Same chip for less: ALFA AWUS036AXM $41.83 (USB-A plug, needs an OTG adapter) |
| USB 2.0 extension, A male → A female, 2 m | 1 | any | Adapter → cabin hub |
| Optional: XREAL Beam Pro, 6 + 128 GB | 1 | Amazon $149 (was $199; 4.0★, 156) | Camera host for glasses |
| Optional: 4-port USB 2.0 hub, bus-powered; USB-C hub with PD pass-through | 1 each | any | Cameras in the pod; Beam Pro end |
| Optional: StarTech HB31C3A1CDPPD3 | 1 | Amazon $94.67 (4.0★, 126) | Only if the S23 drives the glasses |
| Optional: display glasses | 1 | Amazon: VITURE Luma Pro $339 (was $629), XREAL One Pro $499 | Wired, mirror mode |

About $75 for the adapter; the camera host adds about $175 before glasses.

### 6f. What the first drives showed, and police radio (SDR) (v2.6)

**The drives.** A TP-Link Archer T3U Plus (RTL8812BU / 8822BU) on the dash by the left A-pillar, four drives
29 Nov - 2 Dec 2026, about 7 hours: the match log (513 rows), the hardware log and the full export (72,808
devices). Three passes had a Waze-confirmed patrol car.

- **Police gear is on 5 GHz.** Of 49 police-type devices in the match log (routers just as common in other
  fleets left out), 26 were heard only on 5 GHz: all 10 Sierra Wireless AirLink in-car routers with a hidden
  network (WPA2/WPA3, WiFi 6), 15 of the 16 Axon / WatchGuard WiFi units and one vehicle-numbered "5G" network.
  24 of the 25 AirLink and Axon units sat on channels 149-165 (the 25th, an Axon client, on 44). The phone's own
  WiFi heard none of the AirLinks and one of the Axon units: a hidden network doesn't answer its quick active
  scans; the adapter waits on the channel for the beacon.
- **Reach.** Past one confirmed car the AirLink was first heard 0.4-0.5 mi before it at −86 dBm, peaked at
  −72 dBm beside it and was heard for 38 s in all (hardware log). Another only showed beside the car, at −82 to
  −86 dBm. Nine of the ten AirLinks were first heard at −84 to −86 dBm, the adapter's floor at 5 GHz (−86 dBm
  for the weakest tenth of all 5 GHz access points): range here is signal-limited, every dB counts.
- **The adapter.** App 2.51.0's fast-scan patch: 110 ms per channel, all 24 channels in about 3 s; USB 2; its
  antenna on path A. In half of its 3-second status readings (2,237) false alarms had raised its gain floor
  (4 steps of about 1 dB or more in a fifth of them). 2.4 GHz was worst: a median of 894 false alarms per
  reading against 30 on 5 GHz. Channels 149-165 were the quietest (raised in 28 % of readings): noise in the
  cabin, another reason to get receivers out of it. One bring-up logged "LC calibration timed out": watch for it.
- On the same flagged 2.4 GHz access points within 90 s the adapter read a median 6 dB stronger than the phone
  (15 pairs; the chips calibrate differently, so roughly).

**So the 5 GHz ring is in.** 6e deferred it until the adapter "keeps finding 5 GHz-only patrol networks": it
did. Build 6e's 5 GHz ring (8 × XIAO ESP32-C5), with a hop plan that gives channels 149-165 most of the time
(each at least once a second). Final reach numbers wait for the position logs (*Log every sighting in traces*).
(Superseded by v3, 6g: two long Yagis ahead and behind instead of the ring, twice its reach for a third of the
cost.)

**Dec 6 drive, the first position logs** (77 min, 98 km; out and back on a divided highway, same adapter setup):
- A stopped AirLink on the shoulder of the outbound side (heard at the same spot on both passes 13 min apart,
  beacon up 3 h; a second AirLink and an Axon unit nearby, so probably a traffic stop) was first heard **0.43 mi
  ahead** going past on its side (peak -55 dBm) and **0.44 mi** coming back across the median (41 m, peak
  -77 dBm), and last heard **0.22 and 0.28 mi behind**. That matches the Dec 4 calibration (0.45 / 0.23 mi), so
  the calibration point stands (6i revisits how it scales to miles).
- Past about 0.2 mi the adapter only reported -84 to -87 dBm: its floor, the same on both drives (5th percentile
  of first-heard signal on 149-165: -87 dBm on Dec 4 and Dec 6). Out there it hears a unit only on beacons that
  fade up, which is where the C5 chain's gain and listening time count.
- Two other AirLinks moved between the passes (12 km and 2 km apart), so their distances need their direction of
  travel. One was first heard only 0.06 mi before its strongest reading: possibly oncoming, the case still unmeasured.
- "LC calibration timed out" came up on every bring-up of both drives (6 of 6) with an unchanged floor: harmless.
- Beacon uptime separates vehicles from fixed sites: AirLinks 0-11 h and Axon units 5-9 h, against 108-184 h for
  a fixed router the app flagged as a possible police-car network ("vehicle number + -5g"), and days to over a year
  for most Peplinks and some Inseegos and Cradlepoints. For the matching work: a vehicle-type match up for more
  than about 2 days is probably fixed.

**Dec 7 drive** (44 min, 51 km; the T3U a little forward of its Dec 6 spot, still by the left
A-pillar, USB 2; the driver picked antenna path B, "39 frames stronger on B, 2 on A"):
- No AirLink or Axon unit passed, so no new reach number. A few vehicle-type networks (beacon up 0-6 h: a
  Cradlepoint on 161, an Inseego on 157, Compex and Peplink units) were heard only briefly.
- Same floor as before (5th percentile of first-heard signal on 149-165: -87 dBm).
- The same access points at the same places, approached the same way while moving (35, within about 1 km where the
  drives overlap): first-heard-to-peak distance 0.86× Dec 6's (95 % interval 0.67-1.17), peak signal -1 dB (-2 to
  +1): the same result from nearly the same spot, so the setup repeats to about a decibel. The higher, central
  spot (top of the windshield by the mirror, on a USB 2.0 extension) is still untested; a parked A/B test (a few
  minutes per spot near one fixed 5 GHz access point) would settle it.

**Why real patrol cars still showed as weak matches.** Each device is scored alone (AirLink 40 %, Cradlepoint
35 %, Axon WiFi 75 %). The co-location check (`PatrolCluster`) needs 8 shared seconds of once-a-second readings,
or two parked devices arriving within 30 s; at highway speed with a hopping adapter that never happens (the
AirLinks were heard for 2-38 s in all, their channel visited for 0.1 s every 3 s), and a lone router can't make
a group. The logs held what would have made them certain:
- Hidden network + vehicle-router maker (Sierra Wireless, Cradlepoint, Peplink, Inseego, Axon) + a beacon
  clock under 16 h ("up N h": vehicle routers start with the ignition): 7 sightings in the hardware log, all
  patrol-car gear: 3 police-type AirLinks (one the Waze-marked car on video) and an Axon access point with a
  Cradlepoint, twice. The other 24 fleet-router access points it heard had a network name or a clock running
  for days to months (fuel sites, chargers, buses).
- Same ignition: that Axon access point and Cradlepoint were both "up 10 h", heard a second apart; 39 minutes
  later both "up 11 h", with Axon Bluetooth and an Axon client on channel 44 within 15 s, and a Zebra ZQ5-series
  ticket printer 2½ minutes later.
- An Axon body camera ("BWCDEVICE" in its Bluetooth advert) beside an in-car printer (Brother PJ-883), and Axon
  WiFi beside Axon Bluetooth, four times.

Proposed rules (not written yet): (1) hidden network + vehicle-router maker + clock under 16 h: 70 %,
"public-safety vehicle network (police, fire or EMS)", alerts; (2) two such devices whose clocks started within
10 minutes, heard within 60 s of each other: one vehicle, 85 %; (3) with police-only gear (Axon, WatchGuard, an
in-car printer, a Motorola radio's WiFi) within 60 s: 90-95 %, "police vehicle"; (4) `PatrolCluster`: too short
to correlate, but arrived and left within 20 s of each other, one role police-only: together. And the "Police
network name" rule: "PD" inside a random string matched (Verizon_JGD9PD, Verizon_RG77PD-IoT, SM-G935PD29): 4 of
the 5 networks it flagged were false (the fifth, "PD-BYOD", fits a police building). Count PD only at the start
of a name or as its own word.

**Police radio (SDR): what the app already does** (an RTL-SDR or HackRF on USB, Settings → RTL-SDR radio):
- *Radio sweep*: energy per 12.5 kHz channel on the 700 MHz (799-805) and 800 MHz (806-813.9) bands, where
  radios transmit and towers don't. It learns always-busy channels and reports "Two-way radio transmitting
  nearby" with closer / farther. VHF / UHF count as weak signs (shared with businesses).
- *P25 control channel*: found by sweeping, no list needed. Every call's talkgroup, radio ID and emergency /
  encrypted flags; a granted radio's input checked for strength (one check per 5 s at most, ~0.2 s each); the
  control channel's own input for 1.5 s every 20 s (radios checking in nearby); radios heard near you linked to
  the WiFi / Bluetooth devices around them each time (`P25Link`); LRRP GPS positions when sent in the clear.
- *Cellular transmitters* (off by default): uplink energy, Band 14 included; a weak sign only, since AT&T
  carries ordinary traffic on Band 14 (FirstNet users get priority, not exclusivity).
- With one dongle the scans take turns (turn length in Settings). A second dongle plays P25 voice calls (with
  *Listen to P25 voice* on) so the first stays on the control channel.
- No direction yet: stronger / weaker only.

| Method | Hears | Reach | List needed? | Encryption |
|---|---|---|---|---|
| 700 / 800 MHz input sweep | Any public-safety radio keying up, trunked or not | Modelled (two-ray, 1.5 m antennas, 12.5 kHz, 10 dB over the noise; open road down to 30 dB of clutter): a 45 W car radio 4-20 km, a 3 W handheld 1-5 km | No: the FCC band plan | No effect |
| P25 control channel | Every call on the system, talkgroup and radio ID | The whole system: activity, not proximity | No to find it; names need RadioReference | Metadata stays readable; a grant carries one "encrypted" bit |
| P25 inputs | That a granted radio is near you | As the sweep | No | No effect |
| Close Call style (all bands) | Strong signals anywhere | Owners: feet for a handheld, a couple of blocks with a roof antenna | No | — |
| VHF / UHF, DMR, NXDN | Conventional channels | Varies | Yes, to tell police from businesses | Voice only |

What owners report: Close Call (Uniden) catches handhelds only very close ("five feet"), an older scanner across
the street, "a couple of blocks" with a roof antenna; one rural owner hears a VHF P25 site 8 miles off (a
tower, not a car); and Close Call reportedly misses P25 Phase 2 (TDMA) radios, which are on the air only half
the time while talking. The app's sweep averages energy on 700 / 800 MHz, so a Phase 2 radio should still show,
about 3 dB weaker (untested; burst levels are used only on TETRA and DMR bands today). It is narrower than Close
Call and learns the busy channels, so it should do better, but the hard part is near versus far: a 45 W car
radio 2 miles off and a handheld down the block can read the same. That is what direction finding fixes. And
radios are heard only while someone talks; a parked unit can be silent for many minutes, while its WiFi and
Bluetooth never stop. The two complement each other.

**Lists.** Not needed to detect; needed to name what's heard (police against fire or public works) and for
VHF / UHF.
- RadioReference Premium ($15 for 180 days, $30 for 360): CSV downloads, which *Frequency names* imports
  today. The API is free for approved developers, but every user signs in with their own Premium account, keys
  are now reviewed one by one (RR declines apps that mirror its site or look machine-written) and "alerting
  services" are a paid commercial licence. The app's live lookups need such a key; for one car, the CSV is the
  sure path.
- FCC ULS, free: the weekly *Land Mobile - Private* licences file (407 MB zipped, 29 Nov 2026). Public-safety
  radio services PW, YW, QM, SG, SY, GE, GF, GP, YE, YF and YP; filtered to your counties it gives frequency,
  licensee and site for a CSV to import. A converter script is a small job.
- The system itself: the control channel announces its ID, sites, channel tables and neighbour sites; the app
  uses them already.

**Hardware, in two stages.**

*Stage 1, detect (works with the app as it is):* one RTL-SDR on the cabin hub (USB 2) and a magnet-mount
scanner antenna on the steel roof behind the pod, its coax in with the pod's cables. Settings → RTL-SDR radio:
the radio sweep with the 700 / 800 MHz built-in bands on, and *P25 control channel* on (with one dongle they
take turns). A second dongle plays calls today; with the app change below it would check every grant's input
instead of one per 5 s, and keep the sweep running while the first stays on the control channel.

*Stage 2, direction:* a KrakenSDR (five phase-coherent RTL-SDR channels, 24-1766 MHz, 2.56 MHz wide) and a
Raspberry Pi 4 / 5 in the cabin or trunk, five quarter-wave whips (9.3 cm) on the roof. Notes:
- Array: 0.5 λ between neighbours at 800 MHz is a 31-32 cm circle (16 cm radius); a 22 cm circle at 0.35 λ if
  space is short. Behind the pod, clear of it: the whips are twice the pod's height, so NEC-check the spacing
  against the Yagi rings before placing them. VHF (155 MHz) would need a 1.2-1.6 m circle, too big for this
  roof; UHF (460 MHz) 39-55 cm.
- Power and heat: 5 V at 2.4 A or more for the Kraken (an owner measured 3 A and up), plus the Pi: not in the
  sealed pod.
- Link: the Pi joins the phone's hotspot (KrakenSDR's Pi image joins a hotspot on its own; its quick-start
  gives the network name and password to set on the phone). RF Sentinel reads bearings
  (`http://<pi>:8081/DOA_value.html`, or the V2 suite's API) and sets the frequency (`GET` / `POST
  http://<pi>:8042/settings`), then turns each bearing by the phone's heading into an arrow for the radio the
  control channel just granted (talkgroup, radio ID).
- Retuning takes 2-3 s (it recalibrates on every centre frequency), so short trunked calls are missed. Park it
  on the 2.56 MHz slice of the input band your system uses most and give each voice channel a VFO; calls
  outside the slice get no bearing.
- Owners: fixed transmitters (a DMR user, a P25 site) located within minutes of driving; but arrays that must
  change with frequency, a VHF array too wide for a car roof, bearings that shift with frequency and distance,
  inconsistent runs. Short trunked calls: "hard but not impossible". Expect a rough direction per transmission,
  sharpening as calls repeat; not a pinpoint.
- To watch: the Dragon Labs CR-8 (crowdfunding, $650): eight coherent channels, 8 MHz each, 25-1750 MHz. 8 MHz
  covers the whole 700 MHz input block (799-805) without retuning. Unproven.

**App work (not written yet):** the four scoring rules and the PD fix above; a second dongle as a dedicated P25
input and sweep receiver; burst levels on the 700 / 800 MHz bands too (`RadioWatch.Config.slotted`), for Phase 2
radios; a KrakenSDR link (bearings onto the radar and Locate); an FCC ULS → CSV converter.

**Legal.** Receiving is generally legal under federal law (cellular excepted); decrypting is not, and the app
never decrypts. Indiana, Florida, Kentucky, Minnesota and New York bar mobile scanners in vehicles without an FCC
(ham) licence or police permission, with exceptions; others outlaw using one while committing a crime (FindLaw,
2019: check current law).

**Parts** (prices seen 5 Dec 2026):

| Part | Qty | Where, price | Notes |
|---|---|---|---|
| RTL-SDR: RTL-SDR Blog V4L kit, or NooElec NESDR Smart v5 | 1-2 | Amazon $47.95; $49.95 (4.5★, 2,906) | Stage 1 |
| Magnet-mount scanner antenna, 20-1300 MHz (Bingfu, BNC) + BNC → SMA | 1 | Amazon $15.99 (4.2★, 1,202) | Stage 1 |
| KrakenSDR, aluminium case, Android app included | 1 | Crowd Supply $799, in stock | Stage 2 |
| Five magnet whips, 100 MHz-1 GHz, matched 3 m coax | 1 set | Crowd Supply $259 | Or five 9.3 cm whips with matched coax |
| Raspberry Pi 5 8 GB / Pi 4 2 GB; 27 W USB-C supply | 1 | Crowd Supply $199 / $73 (ships Mar 2027); $14 | Stage 2 |

Stage 1 about $70 with the adapter; stage 2 about $1,150-1,270 at those prices (Pi 4 or Pi 5), under $1,000
with home-made whips.

### 6g. Range first: two long 5 GHz Yagis, ahead and behind (v3)

**Why.** The drives (6f): the police in-car routers sat on channels 149-165 and were first heard at the T3U's
floor, so 5 GHz reach is signal-limited; and on a road the patrol car is almost always ahead or behind. v2.6's
ring spreads 5 GHz gain evenly (8 × 2-element Yagis, about 8 dBi on perfect ground in every direction); v3 puts
it along the road.

**What changes.** The 8-sector 5 GHz ring of 6e / 6f is dropped. Instead:
- Two 8-element monopole Yagis for 5,745-5,825 MHz, one looking ahead and one behind, 75 mm left of the centre
  line: the front camera sits on the centre line and the rear one 130 mm right, and on the left the rear Yagi
  looks past the shark fin.
- Each driven rod → 15 cm of RG316 → a 5.8 GHz LNA with a built-in filter (5.6-6.0 GHz, 28 dB, NF 2.4 dB, 5 V
  over USB-C) → 10 dB attenuator → U.FL pigtail → a XIAO ESP32-C5 listening only to channels 149, 153, 157, 161
  and 165, 110 ms each (all five every 0.55 s).
- Unchanged: the 2.4 GHz ring with its LNAs and filters, the C3s, the cameras. The T3U stays in the cabin,
  sweeping all 24 channels for everything else (other 5 GHz channels, the sides).

**The Yagi** (`nec/nec_yagi5_opt.py`). 1/16 in brass rods soldered to the copper like the 2.4 GHz ones; distance
from the pod centre along the car (the rear Yagi is the mirror image, at −x), height above the copper, mm:

| | Reflector | Driven | D1 | D2 | D3 | D4 | D5 | D6 |
|---|---|---|---|---|---|---|---|---|
| x | 125.0 | 136.4 | 141.7 | 154.2 | 173.7 | 193.3 | 213.1 | 229.1 |
| Height | 12.23 | 13.26 | 10.42 | 10.06 | 9.61 | 9.51 | 9.46 | 9.64 |

y = +75 mm (left) for both. Feed as in 6b: the driven rod in a 4 mm clearance hole, the coax braid soldered to the
copper, its centre to the rod. NEC about 45 + j10 Ω: no matching network.

Precision matters at 5.8 GHz (`nec/nec_yagi5_tol.py`). Rods all 2 % too tall cost 2.5 dB; 2 % too short, 0.3 dB.
So the heights above are already 1 % under the optimum. Random errors of ±0.15 mm in height and ±0.3 mm in
spacing (standard deviation): median −0.3 dB, 1 in 10 worse than −0.6 dB; at ±0.2 / ±0.5 mm, 1 in 10 worse than
−1.2 dB. Solder the rods long, trim them, measure each from the copper with the calipers' depth rod, and when in
doubt go shorter.

**NEC** (`nec/nec_foreaft.py 8` → `nec_foreaft_8.json`: perfect ground, 3° up, the whole pod present, i.e. the
2.4 GHz ring, both cameras with their mirrors and the other Yagi, every other driven element a 50 Ω receiver):

| 5,745-5,825 MHz | Ahead | Behind |
|---|---|---|
| Gain straight along the road | 16.3-16.5 dBi | 16.4-16.8 dBi |
| At ±15° / ±30° | 14.1-14.5 / 8.4-8.9 dBi | 14.8-14.9 / 7.0-8.1 dBi |
| Front-to-back | 16.2-17.7 dB | 18.8-19.4 dB |
| −3 dB width | 38-39° | 38-42° |
| v2.6's ring in the same direction | about 8.1 dBi | about 8.1 dBi |

So 8.3 dB more than the ring along the road, 3 dB more at ±25° (11.3-11.9 dBi), about the same at ±30°, and less
beyond: 0.9-2.8 dBi at ±35°, 13-16 dB under the ring to the sides. (Perfect ground reads about 6 dB high at the
horizon on a real roof, for both.) The 2.4 GHz sectors change by +0.03 to +0.22 dB with the Yagis in place. If
the front of the pod is crowded, a 7-element version 80 mm long (reflector at x = 150 mm) gives 0.6 dB less with
a slightly wider beam (40-47°).

**Listening time** (`nec/dwell_sim.py`: a beacon every 102.4 ms, Rician fading, the signal rising 0.25-1 dB a
second as you close in). Listening only to 149-165 needs 1.4-3.4 dB less signal than the T3U's 24-channel sweep
for the same first detection. A second C5 per direction adds 0.3-0.7 dB; one per channel (five per direction),
1-2 dB over one. One per direction is the value pick.

**Reach, calibrated on the drives** (`nec/range_v3.py`). The T3U ahead taken as −1.5 dBi (a ~4 dBi antenna less
~5.5 dB of windshield and hood); perfect-ground gains less 6 dB for the roof, 0.3 dB of radome and the build
loss; the LNA +2.0 dB (NF 2.4 dB ahead of the C5's own ~4.5 dB, from its −94 dBm at 6 Mbps); +0.8 dB for the
T3U's raised gain floor on 149-165; listening +2.2 dB. Distance goes as 10^(dB / 10n), n from 2 (open road)
to 3 (traffic, terrain):

| 5 GHz police router (AirLink class) | Ahead | Behind | Sides |
|---|---|---|---|
| T3U on the dash (the drives) | 0.45 mi (one pass, Waze distance); 0.43-0.44 mi (Dec 6, GPS, a stopped unit, two passes) | 0.23 mi (same pass, from the timing); 0.22-0.28 mi (Dec 6) | not measured |
| v2.6, 5 GHz ring (+8 dB) | 0.85-1.15 mi | the same | the same |
| **v3, two long Yagis (+16 dB)** | **1.6-2.9 mi, about 2** | **the same** | the T3U's |

Straight, open road only: hills, curves and trucks end most sightings sooner. 2.4 GHz (Cradlepoints on channel 1,
printers) and Bluetooth (body cameras, TASERs) are the ring's, as in v2.6: an estimated 3× the T3U at 2.4 GHz
(2.7-4.5×, about +13 dB: a 6.5 dBi Yagi and LNA on the roof, a cleaner gain floor, 13 channels instead of 24)
and 5-8× the phone for Bluetooth (6b). The position logs will replace these estimates with measurements.

**Parts** (prices seen 5 Dec 2026):

| Part | Qty | Where, price | Notes |
|---|---|---|---|
| Seeed XIAO ESP32-C5 | 2 | Seeed $6.90 (10+: $6.50), shipping extra | U.FL antenna jack; its FPC antenna is for the bench test |
| 5.8 GHz LNA with built-in filter: 5.8 GHz ±200 MHz, 28 dB, NF 2.4 dB, P1dB +10 dBm, 5 V USB-C | 2 | AliExpress $10.21-11.03 (sold for drone video links) | Listing specs, unverified: check the gain (below). For +1.2 dB: a 4.8-6.0 GHz LNA with NF 1.1 dB, eBay $28.50, plus a filter |
| SMA attenuator 10 dB, male-female, DC-6 GHz, 2 W | 2 | Metabee $7.99 | Keeps strong nearby networks from overloading the C5, for about 0.1 dB |
| U.FL → SMA male pigtail; RG316 SMA male-male 30 cm (cut in half) | 2; 1 | as 6b | |
| 1/16 in brass rod | 16 pieces | 6b's 30-pack | |

About $55 plus shipping, against $150-200 for v2.6's ring; about 1.5 W more (two C5s, two LNAs) against 6-8 W;
two more USB devices, 12 in all, so the two 7-port hubs and the 3 A buck stay.

**Fitting.** LNAs flat on plastic inside the electronics zone (r < 80 mm), fed 5 V from the buck by short USB-C
power leads; the C5s into the hubs like the C3s. Keep anything taller than about 6 mm out from in front of the
5 GHz Yagis (their rods are only 9.5-13 mm tall; 6c's 15 mm rule scaled to 5.8 GHz).

**Firmware and app (not written yet).**
- Sector firmware: an ESP32-C5 build (Arduino core 3.3 or later), WiFi only, the band mode set to 5 GHz
  (`esp_wifi_set_band_mode`), hopping 149 / 153 / 157 / 161 / 165 (it hops 1-13 today: `tune(channel % 13 + 1)`).
- App: the two C5s marked *Not used* in the array (they still scan, as under *Ideas*); a per-board gain
  (+18 dB here: 28 less the 10 dB pad, where `ArrayAmp` is one value for every board) taken off before distance
  is judged; "ahead" / "behind" from which C5 heard a device.

**Checks.**
1. Bench: read a steady network through the whole chain, then with an SMA female-female barrel in place of the
   LNA: it should drop about 28 dB (±3). Much less: a dud LNA.
2. Car: drive past a fixed network on channel 149-165 (a store, a hotel) both ways with the pod and the T3U
   logging, positions on, and compare where each first and last heard it: expect about 4× the T3U's distance
   ahead and 8× behind.

**What v3 gives up.** 5 GHz bearings, and range to the sides (the sides keep the T3U's reach). The side sectors of
6e's ring (67.5°, 112.5°, 247.5°, 292.5°) can go back in later; the 22.5° and 157.5° ones would sit on the Yagis.
NEC-check before adding them. (v3.1, 6h, moves the 5 GHz Yagis out of the pod onto it.)

### 6h. Twice v3's reach: 5 GHz rails on top of the pod (v3.1)

**What holds v3 back.**
- A low antenna loses the horizon. A Yagi built as monopoles on the copper is the top half of a dipole Yagi: on
  an infinite ground it gains 3 dB over the dipole Yagi in free space, but on a finite plate (the pod, the roof)
  the ground's mirror image is missing toward the horizon. NEC puts v3's Yagi 6.8 dB under its infinite-ground
  figure there, 3.7 dB under the same Yagi built as dipoles in free space (`nec/nec_lift.py`, a 6-wavelength
  plate). Built as dipoles with their feet clear of the copper it gets that back: for a 12-element Yagi, feet
  0.17 / 0.3 / 0.5 / 1 wavelength up (9 / 16 / 26 / 52 mm at 5.8 GHz) give 1.7 / 1.3 / 0.7 / 0 dB under free
  space. Owners say it their own way: in a ham group's thread on in-car against roof antennas the answers run
  "huge difference, get the antenna outside", one recalling a double-digit dB loss Motorola budgets for in-car;
  on RadioReference, patrol cars' low "pucks" are explained by less damage, vandalism and wind, not reach.
- Boom length: about 2-2.5 dB more per doubling (in NEC, 13.8 / 15.6 / 18.4 / 21.1 dBi in free space for 104 /
  187 / 467 / 926 mm). v3's 104 mm is 2 wavelengths.
- Listening: one C5 hopping five channels hears a beacon every 0.55 s at best. Three boards parked on 149, 157
  and 165 (19 of the drives' 25 police units) and a fourth alternating 153 / 161 hear almost every beacon:
  +0.9-2.0 dB over one (`nec/dwell_sim.py` schedules, weighted by channel).

**The options** (`nec/range_v31.py`, calibrated on the drives like 6g: the T3U heard an AirLink 0.45 mi ahead;
distance goes as 10^(dB / 10n), n 2.5 in the middle of 2 (open road) and 3 (traffic, terrain)):

| Build (5 GHz part) | Gain toward the horizon on the roof | Over v3 | Reach, n 2.5 (n 3 - n 2) | × v3 |
|---|---|---|---|---|
| v3: 8-element monopole Yagis in the pod, 1 C5 each | 9.7 dBi | — | 2.0 mi (1.6-2.9) | 1 |
| 12-element dipole Yagis in today's 4.8 cm shell, feet 9 mm up, 4 C5s each | 13.2 dBi | +4.8 dB | 3.1 mi (2.3-5.0) | 1.6 |
| The same in a 6.5 cm pod, feet 26 mm up | 14.2 dBi | +5.8 dB | 3.4 mi (2.4-5.7) | 1.7 |
| **Rails: 24-element Yagis in fins on top of the pod, 4 C5s each** | **16.7 dBi** | **+8.3 dB** | **4.3 mi (3.0-7.6)** | **2.15** |
| Rails with a 1.1 dB noise-figure LNA instead of 2.4 | 16.7 dBi | +9.6 dB | 4.8 mi (3.3-8.8) | 2.4 |
| 0.93 m Yagis along the roof's side edges, 4 C5s each | 20.1 dBi | +11.7 dB | 5.9 mi (3.8-11.2) | 2.9 |

Straight, open road only. Between two car roofs the radio horizon is about 6.4 mi (antennas 1.5 and 1.6 m up),
so the n 2 figures past that won't happen, and hills, curves and trucks end most sightings sooner.

**The pick: rails.**
- Two 24-element 5.8 GHz dipole Yagis with 467 mm booms, each in a slim fin on the shell's top, 200 mm apart: the
  one looking ahead 100 mm left of the centre line, the one looking behind its mirror image 100 mm right. Feet
  45 mm above the copper (0.9 wavelength; 52 mm above the roof); the fins add about 3.4 cm, so the pod is about
  8.2 cm tall at the fins. With the feet at 30 mm instead, 1.5 cm lower and about 0.5 dB weaker.
- NEC (`nec/nec_rails.py` → `nec_rails.json`): 18.2-18.6 dBi in free space over 5,745-5,825 MHz; the pod below
  (ring, cameras and mirrors) costs 0.7-1.1 dB; the beam is 20° wide (−2.5 dB at ±10°, −7 to −8 dB at ±15°,
  −18 dB or less at ±30°), front-to-back 13.5-15.8 dB. Built for the long straight sightings: something well off
  the road's line is the T3U's. The 2.4 GHz sectors change by −0.14 to +0.04 dB.
- Build errors (`nec/nec_rails_tol.py`, free space): lengths ±0.3 mm and spacing ±0.3 mm (standard deviation):
  median −0.3 dB, 1 in 10 worse than −0.9 dB; ±0.2 mm on lengths: −0.15 / −0.5 dB. All 2 % long −0.5 dB,
  all 2 % short −0.8 dB: cut to the table.

Elements (1/16 in brass rod, every one centred 58.3 mm above the copper; distance from the reflector, mm; the
forward rail's reflector at x = −233.6 mm, so its last director is at +233.6; the rear rail mirrored):

| # | Position | Length | # | Position | Length | # | Position | Length |
|---|---|---|---|---|---|---|---|---|
| 1 (refl.) | 0.0 | 25.70 | 9 | 131.4 | 18.41 | 17 | 303.7 | 16.99 |
| 2 (driven) | 11.8 | 26.57 | 10 | 151.9 | 18.47 | 18 | 327.0 | 16.98 |
| 3 | 17.0 | 20.99 | 11 | 173.3 | 19.07 | 19 | 350.4 | 16.96 |
| 4 | 30.0 | 19.84 | 12 | 186.9 | 17.76 | 20 | 373.7 | 16.94 |
| 5 | 48.0 | 19.64 | 13 | 210.2 | 17.06 | 21 | 397.1 | 16.92 |
| 6 | 69.6 | 18.75 | 14 | 233.6 | 17.04 | 22 | 420.4 | 16.91 |
| 7 | 88.0 | 18.79 | 15 | 256.9 | 17.03 | 23 | 443.8 | 16.89 |
| 8 | 109.8 | 18.04 | 16 | 280.3 | 17.01 | 24 | 467.1 | 16.87 |

- Driven element: two arms with a 1.5-2 mm gap at the centre; RG316's centre to the upper arm, braid to the lower,
  the coax running back along the spine (square to the elements) past the reflector, then down through a grommet
  into the pod to the LNA. NEC about 62-68 + j0-18 Ω: no matching. The coax isn't in the model; a quarter-wave
  sleeve balun (13 mm) is optional.
- Fins: printed ASA, 1.5-2 mm walls, light colour, a central spine with a slot holding each rod at its middle;
  sealed to the shell with butyl. A wet radome costs real dB at 5.8 GHz (weather-radar studies blame the water
  film), so give the fins a hydrophobic coating and keep them clean.
- Receivers, per rail: LNA (as 6g, filtered, 28 dB) → 2-way splitter → two 2-way splitters → four XIAO C5s:
  three parked on 149, 157 and 165, one alternating 153 / 161. The splitters lose about 7 dB, so 6g's 10 dB pad
  goes. One antenna per direction, shared: in the wardriving scene's C5 "cluster" builds (6-17 boards) one owner
  found 6 boards a huge gain in captures and guesses returns fade past about 12, while a commenter warned that
  packing many antennas close together desenses them; one antenna through splitters avoids that.
- v3's in-pod 5 GHz Yagis come out (the rails replace them; NEC-check before keeping both). The T3U stays in the
  cabin for every other channel and direction.
- Power and USB: eight C5s and two LNAs, about 4.3 W (v3: 1.5 W); 18 USB devices with the C3s and cameras, so a
  third 7-port hub, and a 5 A buck in place of the 3 A one.

**Firmware and app (not written yet).** 6g's C5 build; the parked boards use the existing `CH n`, the fourth
needs a hop list (`HOP 153,161`). App: the rails' boards *Not used* in the array, a per-board gain (+21 dB:
28 less the splitters) taken off before distance is judged, and "ahead" / "behind" from which rail heard it.

**Checks.** 6g's bench test per chain (a barrel in place of the LNA: about 28 dB less). In the car, with positions
on, drive past a fixed network on 149-165 both ways and compare each rail's first and last hearing with the T3U's.

**Parts on top of v3 (6g)** (prices seen 5 Dec 2026):

| Part | Qty | Where, price | Notes |
|---|---|---|---|
| Seeed XIAO ESP32-C5 | 6 (8 in all) | Seeed $6.90 (10+: $6.50) | |
| 2-way Wilkinson divider, 0.5-6 GHz, SMA | 6 | AliExpress $4.38-8.27 (4.7-5.0★, 185-292 sold) | |
| SMA male-male jumpers, 10 cm; U.FL → SMA male pigtails | 6; 6 | any | |
| 7-port USB 2.0 hub board; 12 V → 5 V buck, 5 A | 1; 1 | as v2.1 | |
| 1/16 in brass rod; ASA | 48 pieces; ~100 g | 6b's packs | |

About $85-120 more than v3, $140-175 for the whole 5 GHz part (6g's two pads not needed).

**What the market has (research, 5 Dec 2026).** Nothing off the shelf beats a home-made long Yagi here:
- Cheap "12 dBi dual-band 2.4 / 5.8 GHz" PCB Yagis ($15-22 on eBay and Amazon) are really 2.4 GHz designs: one
  roundup lists such an antenna at 12 dBi at 2.4 GHz and 4 dBi at 5.8; an FPV builder's look at a small dual-band
  Yagi, 6-7 dBi. Drone "Yagi range extenders" ($10-25) are small clip-ons. A builder who makes 5.8 GHz Yagis calls retail ones scarce and expensive, and moved his
  elements to PCB for accuracy.
- Real 5.8 GHz Yagis: a new-old-stock 14.5 dBi on eBay at $110, a dual-polarity 17 dBi at $510. High gain at
  5.8 GHz is sold as panels: L-com's HG5819P, 19 dBi, is about 19 cm square ($58-137 new, $90 on eBay) and would
  have to stand on the roof facing each way. Alibaba lists 20 dBi panels and grid dishes; its site wanted a
  slider CAPTCHA, so no prices from there.
- LNAs: the filtered FPV one (NF 2.4 dB, $11-14) is the value pick; a 0.5-6 GHz lab LNA with 1.6 dB is $157 on
  eBay; the HMC717 chip (1.1 dB, 4.8-6 GHz) is $8.39 at DigiKey, but no ready-made board turned up on eBay or
  AliExpress, so 1.1 dB means making one.
- ESP32-C5 boards are what 5 GHz wardrivers use now (single, quad and 6-17-board builds).

**Even further: Yagis along the roof's side edges.** Two 0.93 m, 44-element Yagis (21.1 dBi in free space) in
slim tubes on feet 5 cm above the steel along the left and right roof edges, one each way: about 2.9× v3, but
44 rods to cut per tube, a 14° wide beam and very visible. Not modelled on the car beyond the free-space gain.

**2.4 GHz and Bluetooth.** The ring loses the horizon the same way (6b: full-height dipoles model 3-4 dB stronger),
but at 2.4 GHz that needs a 10-13 cm pod. Not in v3.1.

### 6i. The road's reflection, and what a roof rack adds (v4 concept)

**A correction to 6g and 6h.** Both turned dB into distance with one path-loss exponent (n 2-3) from the 0.45 mi
calibration point. At car heights that's optimistic past about half a mile: the wave reflected off the road
arrives nearly out of phase with the direct one, so beyond about 4·h1·h2/λ (140-200 m here) received power falls
as (h1·h2)²/d⁴, 12 dB per doubling of distance, and antenna height counts (d grows as √h). The calibration point
already sits in that regime (two-ray -109.3 dB at 0.45 mi against -104.9 dB in free space). `nec/range_v4.py`
redoes the reach with a two-ray model over a flat road, and over a 4/3 earth as the low bound:

| Design | dB over the T3U | Two-ray (curved-flat) | n 3 | n 2.5 (6g/6h) |
|---|---|---|---|---|
| v3, 8-element Yagis in the pod | +16.2 | 1.3-1.4 mi | 1.6 | 2.0 |
| **v3.1 rails** | **+24.5** | **2.0-2.2 mi** | **3.0** | **4.3** |
| Rails + 1.1 dB NF LNA | +25.8 | 2.1-2.4 mi | 3.3 | 4.8 |
| Roof-edge 0.93 m Yagis | +27.9 | 2.4-2.7 mi | 3.8 | 5.9 |
| Rails + 1.1 dB NF LNA at the feed + a fifth C5 (on the pod, no rack) | +26.1 | 2.2-2.4 mi | 3.3 | 5.0 |
| Low rack: one 1.1 m Yagi each way in a 4 cm fin, LNA at the feed, five C5s (+ corner fins for curves) | +29.0 | 2.5-2.9 mi | 4.2 | 6.5 |
| Tall rack: two of them stacked 15 cm apart each way (the mock-up) | +31.3 | 2.9-3.5 mi | 5.0 | 8.0 |
| Tall rack + SDR beacon-train detection (about 6 dB below Wi-Fi decoding) | +37.3 | 3.6-5.0 mi | 7.9 | 14.0 |

Real roads land somewhere between two-ray and n 3 (traffic and roadside clutter scatter some power back in;
hills, curves and trucks end sightings sooner); the first drives with the rails will say where. The ranking of the
designs doesn't change, the distances shrink, and each further doubling costs about 12 dB.

**Beam width** (`nec/nec_longrail.py`, perfect ground, 3° up): the rails' director series extended to 51 elements
(1,098 mm) gains only 2.2 dB on axis over the 467 mm rails (25.4 against 23.2 dBi; the first draft of this table
extrapolated 3.4 dB from `nec_yagi5`'s optimised series), and its beam narrows to about 11°:

| Off axis | 5° | 7.5° | 10° | 12.5° | 15° | 20° |
|---|---|---|---|---|---|---|
| Rails, 467 mm | -0.7 | -1.5 | -2.9 | -4.9 | -8.4 | -33 (null) |
| 1.1 m, 51 elements | -2.2 | -5.5 | -13.0 | -17.1 | -9.6 | -18.8 |

So the long Yagis need the corner fins: without them a car on a gentle bend drops out (a car d ahead on a curve of
radius R sits about d/2R radians off axis). Without corner fins, the rails' length is the better choice; a single
1.1 m Yagi buys only about 13 % on straight roads. The stack is what makes the mock-up tall (25 cm fins); a single
Yagi fits a 4 cm fin. Lowest profile: the v3.1 rails on the pod (8.2 cm, no rack) with the better LNAs at the feeds
and a fifth C5 each, 2.2-2.4 mi.

**The rack options** (about 1.2 × 1.0 m; build -1.0 dB, not modelled on the car):
- A 1.1 m Yagi's beam is about 13° wide (the rails' 20°), so on bends it loses a unit sooner. A fan of three per
  direction (0° and ±12°, each with its own LNA and C5s) holds the gain across ±18°, for three times the receivers.
- Stacking only pays with real spacing: two 22 dBi Yagis need about 15-20 cm between them for 2-3 dB; closer, their
  apertures overlap.
- Side by side and combined into one beam, it backfires: four 1.1 m Yagis about 23 cm apart give about +5 dB
  (+33 % distance in the two-ray regime) but a 3-5° beam. A car a distance d ahead on a curve of radius R sits
  about d/2R radians off the axis (2 mi ahead on a 3-mile radius: about 19°), so beams that narrow lose cars on
  all but straight roads. Extra antennas pay off stacked (narrowing only up and down) or fanned, each with its
  own receivers.

**Mock-up on the S6's roof** (`cad/scenes_v4.py` → `renders/v4-rack-on-car.png`, `-closeup.png`, `-top.png`,
`-drawing.png`; a plain clay stand-in body whose roof line comes from a side photo scaled to the S6's 1,440 mm):
- Rack: Thule Evo Clamp feet + fit kit 145083 (A6 4-dr sedan 2011-18; clamps the door frames, the sedan has no
  roof points) + WingBar Evo 135 bars, about $600 complete. Kit sheet: front bar 270 mm behind the windshield top,
  720 mm spread, feet 1,056 / 1,041 mm apart, 60 kg including the 7 kg rack; it also shows a wind warning with
  80 km/h (50 mph) for big loads, to read before highway use.
- The roof rises about 4.5 cm from the windshield to a high point 58 cm back, then falls 7 cm to the rear window,
  with about 4.8 cm of crown across. The bars land either side of the high point, 9 mm apart in height: a 9 mm
  shim at the rear bar puts everything on one level line 35 mm above the front bar.
- On that line: the stacked fins (1.15 m × 25 cm × 18 mm, booms 15 cm apart, LNAs at the feeds) 46 cm apart, the
  forward pair on the left; the pod on two rails between them; four rails-type corner fins (486 mm, so the front
  and rear ones don't cross) on outer rails 80 cm apart, aimed 15° out. Receivers: five C5s per stacked pair,
  three per corner (149/157/165), 22 in all. About 10 kg on a 53 kg allowance.
- Fin tops 33 cm above the roof's high point: the car stands about 1.77 m.
- Roof metal: steel. Audi's A6 (C7) press kit lists aluminium for the front fenders, hood, trunk lid and doors
  (plus the bulkhead and luggage-compartment crossmember); owners and Audi's A7 materials chart put the roof,
  pillars and rear quarters in steel. Magnets hold on the painted roof but not on the sunroof glass, doors or front
  fenders; the rack needs none.
- Height: in this regime d grows as √h; the rack's 12 cm adds about 0.7 dB. A mast only works parked.
- Farther still needs a stronger signal: police radios transmit 25-30 dB above the routers' Wi-Fi (the SDR stages
  in 6f), but only when keyed.

### 6j. What others use for long-range Wi-Fi detection, and getting past 5× the dash adapter

A Chrome pass (Dec 7) over the radar-detector forum (RDForum), Reddit archives, GitHub detector projects, public
Facebook groups and V2V propagation papers. What people actually run:
- Phone apps (S0phia, WATCH_DOG, Wavelens): a few hundred feet, 500+ ft for in-car router beacons with a clear
  view; S0phia's own 1.9 km open-highway catch is doubted on the forum (only in wide-open flat country).
- Hobby detectors: an ESP32-C5 with a 10 dBi Alfa APA-M25 panel in the car hears Axon access points "well over
  half a mile" (the developer of an open-source C5 detector); others run 14 dBi patches inside the car. That is the
  T3U-to-v3 class. Flock-camera detectors list 50-300 ft.
- Wardrivers: several radios each parked on a channel (for example two at 5 GHz, four at 2.4 GHz), aimed at
  catching everything rather than reach: the same idea as the C5s here.
- Advice that recurs: put the LNA at the antenna, not after the cable; no LNA lifts a signal that is already below
  the noise floor; height beats gain.
- Measured car-to-car 5.9 GHz propagation follows the two-ray model (Sommer & Dressler 2011, roof antennas,
  ~1 km), which backs the 6i correction. At junctions without line of sight, 90 % delivery ends at 45-70 m
  (Clayton et al. 2019).
- Nobody in these communities detects below Wi-Fi decoding (SDR preamble and beacon-train detection): untried, so
  both the opening and the risk.

Getting past 5× (`nec/range_v4.py`; two-ray, curved-flat):

| Setup | On the roof | Reach | × T3U |
|---|---|---|---|
| Rails on the pod, LNA at the feed, five C5s | 8 cm | 2.2-2.4 mi | 4.9-5.3 |
| Same + SDR beacon-train detection (+6 dB, estimate) | 8 cm, SDR inside | 2.8-3.5 mi | 6.2-7.8 |
| Low rack: 1.1 m Yagis + corner fins | about 10 cm | 2.5-2.9 mi | 5.6-6.4 |
| Low rack + SDR | about 10 cm | 3.2-4.1 mi | 7.1-9.1 |
| Rails pod on a 0.5 m mast (parked only) | — | 2.5-2.8 mi | 5.6-6.2 |

The antenna side is close to done for a low car; the receiver is the stealthy lever left. The +6 dB is an estimate
that needs a prototype (preamble detection and L-SIG combining across a beacon train on 149-165).

### 6k. Dec 13 drives, the fast-scan + range build, and the lock-on build

Two traces on Dec 13 (~290 km, mostly highway), with `RFSentinel-v2.51.0-fastscan-range.apk` (made in a separate session; its source isn't in this repo)
(bring-up line: "fast-scan + range patch: 110 ms dwell, 0.5 s reports, weighted hops, gain reset per band"). What it does
was measured from the logs: the 3-second RX lines say which channel the
adapter was on, independent of the hops, so their counts are each channel's share of the time.

| Share of time | Even fast-scan (Dec 6) | Range patch (Dec 13) | Lock-on build (plan) |
|---|---|---|---|
| 2.4 GHz | 50 % (each ch ~3.8 %) | 49 % (1/6/11 ~11 % each) | 19 % (1/6/11 every ~2.4 s) |
| UNII-1 (36-48) | 14 % | 18 % (44: 7 %) | 10 % |
| UNII-3 (149-165) | 24 % (each ~4.8 %) | 25 % (149/157 8 %, 153 4 %, 161 3-5 %, 165 2 %) | 62 % (149 4×, 157 3×, 153/161/165 2× a cycle) |
| DFS | 11 % | 7.5 % | 5 % |

- The range patch weighted the busiest channels (where most ordinary WiFi is), not where police gear sits: UNII-3 barely
  moved and 165 got less. In the first-detection simulation (`docs/lockon/hop_sim.py` on the `field/lockon` branch, two-ray, Rayleigh fading, the
  T3U's floor calibrated to 0.45 mi) it is worth about +0.7 dB over the even sweep; the police-first plan about +2.5 dB
  (median first-heard ~0.52-0.57 mi instead of ~0.45-0.49 mi; worst 10 % of passes +20 %). Simulated, to be checked on the road.
- Its gain reset per band helped UNII-1 (first-heard p5 -86/-87 → -88/-89 dBm; Dec 7 had UNII-1's gain floor at
  IGI 0x22 half the time) but not UNII-3, already at full gain: floor -87 dBm on every drive (hardware limit of the
  T3U on the dash).
- Police-type vehicle units (uptime ≤ 48 h), all drives: 30 of 32 AirLink / Axon on UNII-3 (149: 11, 157: 7, 153: 6,
  161: 4, 165: 2), one AirLink on 40 (Dec 13), one on 6 (Dec 6). Police Cradlepoints sit mostly on 2.4 GHz 1/11/6
  and also beacon on 149-161.
- Dec 13 passes: first heard at -78 to -86 dBm, most in range 3-22 s; best: an AirLink first heard ~490 m before its peak.
- The adapter dropped off USB about 50 minutes into the first trace ("Android reports the adapter unplugged") and stayed
  off until the second trace started: cable, hub or its power.
- Something in the car runs a WiFi Direct group (address prefix 50:6f:9a) on channel 149, -18 dBm median peak (also
  on 2.4 GHz ch 6): wireless Android Auto, mirroring or a hotspot. Worth moving off 149-165 if it can be.

Lock-on build (`RFSentinel-v2.51.0-lockon.apk`, `com.rfsentinel.app.lockon`, own signing key; source: the `field/lockon`
branch, upstream v2.51.0 + one commit):
- `usb/HopPlan.kt`: police-first plan (Settings › USB WiFi bands › Police channels first, the default): a 20-slot
  cycle (~2.4 s) of UNII-3 block, 2.4 GHz block (1, 6, 11 + one other in turn), UNII-3 block, UNII-1 pair + one radar
  channel; 2 band changes a cycle. 149 at most ~0.9 s apart, 153-165 ~1.3 s. A police hit makes its channel "hot":
  one more visit a cycle for 20 min. Devices stay live 1.8 × their channel's longest gap (2.5-20 s).
- `Rtl8822buMonitor`: 110 ms dwell, 0.5 s reports, gain kept per group (2.4 / UNII-1-2 / UNII-2e / UNII-3) with the
  false-alarm counters reset on a group change; UNII-3's gain floor never rises more than 6 steps (IGI ≤ 0x22).
- `usb/LockOn.kt`: a police-type access point (Axon, AirLink, possible police vehicle; Cradlepoint / Inseego /
  Peplink only when up < 24 h) heard by the adapter → the driver holds its channel (1.2 s holds, two other channels
  between), ~8-9 readings a second. Slope by least squares over 5 s of 0.5 s power-mean bins: closer ≥ +0.7 dB/s,
  farther ≤ -0.7 (hysteresis 0.3), "past it" 6 dB under the peak. Ends after 8 s unheard, 3 min (then 1 min rest) or
  the card's ✕ (5 min). Live card: LOCKED ON · ch · readings/s · dB/s, 4 updates a second; rising / falling chirps
  (and "Closer" / "Farther" / "Passing" with voice alerts on). A log line a second while locked
  ("lock-on ch 157: 8.6/s, -72 dBm, +1.6 dB/s, closer") lands in the SDR/USB trace with GPS, for tuning.

### 7. Range

- Same target, walk or drive away until the arrow is gone. Compare with the phone alone. Link budget, street
  level (n 2.7 from 1 m), both radios −97 dBm, 3 dB for polarization, the array's worst direction (Yagi 7 dBi
  less 1.6 dB between beams), the S23 Ultra's own antennas from Samsung's FCC report (BT −8.7 dBi, WiFi −7.7 dBi):

| Target | S23 Ultra | Array | Array + LNA |
|---|---|---|---|
| BLE tag or phone, 0 dBm | 47 m | 143 m | 200 m (4.3×) |
| WiFi phone (probes), +10 dBm | 119 m | 336 m | 469 m (3.9×) |
| WiFi hotspot or camera, +20 dBm | 280 m | 790 m | 1,100 m (3.9×) |

- Against the phone as used inside the car, multiply by what the car costs it: about 5.5× (3 dB, clean glass)
  to 9× (9 dB); about 7× from the roof-vs-dash drives. Wardrivers find Samsung phones out-hear ESP32s; each 2 dB
  the S23 is better takes about 16 % off every figure. Clutter moves all of these by up to 2× either way.
- SPF5189Z vs PGA-103: between Mini-Circuits' 2 and 3 GHz figures the PGA-103+ has about 9.8 dB and NF 1.0 dB
  at 2.4 GHz, about 0.5 dB better than the SPF5189Z module (gain under 10 dB, NF 1-2 dB, DD1US). Not worth six
  times the price or more.
- The car multipliers are Bluetooth's; WiFi's are about 8 % lower (the phone has two WiFi antennas).

## Ideas, not done

- Per-antenna patterns, for mixed arrays (a long Yagi forward among PCB Yagis). Today one pattern fits all, so a
  ninth board on a big Yagi should stay "Not used" in the array: it still scans, extending detection forward.
  Sizes that make sense ahead: an FPV flat panel sold as "12.5 dBi" is 16 × 12 cm, which caps it near 12 dBi
  (likely 9-10.5): +2-3.5 dB over a PCB Yagi, 20-35 % more reach. A real 13 dBi Yagi (35-40 cm) gives about
  +6 dB, 1.65×. Detection only: the ring still gives the bearing once the device is within its range.
- A 5 GHz ring for bearings (XIAO ESP32-C5s on 2-element Yagis): modelled in 6e (`nec_dual.py`: no conflict with
  the 2.4 GHz ring), built in v2.6 (6f), replaced in v3 by the two long Yagis (6g). Its side sectors could return
  for side bearings: the sector firmware would need a 5 GHz hop plan (it hops 1-13), the positions fall off the
  15° grid, and the app would need a second ring.
- Synchronized channel hopping across boards for WiFi targets whose channel isn't known.
- A `led=` field in the hello line, to hide Blink on boards without an LED.
- Phase-coherent array (ESPARGOS) for few-degree accuracy: a different project.
- Beacon-train detection below WiFi's decode threshold, with an SDR: a police router's beacons repeat every
  102.4 ms with the same unscrambled length field (L-SIG), so soft-combining ten beacons is about +10 dB toward
  spotting "a router with this beacon length on 149" from farther than any WiFi chip can decode it, then naming
  it once it's in WiFi range. A real signal-processing project (20 MHz SDR, phone-side DSP).

## Parts (v2, prices seen 25 Nov 2026)

| Part | Qty | Where, price | Notes |
|---|---|---|---|
| 2.4 GHz PCB Yagi "416", SMA socket | 10-pack (8 + 2 spare) | AliExpress, Liludin Electronics Store: $19.16 (Black Friday, to 3 Dec; $29 after), shipping $5.22 | 4.9★ / 68 reviews, owners measured SWR 1.12 at 2.4 GHz. "10 dB" claimed; expect 6-8 dBi. Mount standing up |
| Seeed XIAO ESP32-C3 | 8 (+2 spare) | AliExpress, Seeedstudio AI Hardware Store (official): 5-pack $21.75, single $4.36 (max 3 at that price); shipping $6.57 | Includes an FPC antenna (unused here). No LED |
| U.FL (IPEX-1) → SMA **male** pigtail, 10 cm, "IPX to SMA-J" | 2 × 5-pack | AliExpress, HAODS Official Store: $3.79 per 5 | Pick the **SMA-J** variant, not SMA-KY or RPSMA |
| 10-port powered USB hub | 1 | Amazon, ONFINIO: $15.29 | 12 V/2 A adapter; in a car, a 12 V plug cable (check the barrel size) |
| Short USB-A → USB-C cables (data) | 10-pack | Amazon, SMAYS 1 ft: $11.99 | |
| USB-C OTG adapter | 1 | Amazon (3-pack $3.99) | hub → phone |
| Mount: PVC pipe or a plastic tub, zip ties | 1 | hardware store | antennas face out 45° apart, same height, connector ends inward |

Kit B (WiFi only, no firmware, existing drivers): ALFA AWUS1900 (RTL8814AU, 4 × RP-SMA; about $65, chipset
end-of-life per Rokland) + 4 directional antennas + 4 extension cables + a powered hub (USB 3, the adapter
draws a lot).

## Parts (car build, v2.1, prices seen 26 Nov 2026)

On top of the v2 parts (the PVC/tub mount isn't needed):

| Part | Qty | Where, price | Notes |
|---|---|---|---|
| SPF5189Z LNA with shielding shell, 34 × 25 mm, SMA female in/out, 5 V ~90 mA | 8 (+2 spare) | AliExpress, TZT 123 Official Store: 5-pack $8.41, single $1.98 (4.9★, 11 reviews); that store showed $9.78 shipping | Owner reviews: low noise but modest gain; in heavy interference it raises everything alike, and one recommends a band-pass ahead of it |
| SMA male-male RG316 jumper, 10 cm | 8 (+2) | AliExpress: 5-packs about $1.10 each (4.9★, 3,000+ sold) | Yagi → LNA |
| IP67 ABS box 380 × 280 × 130 mm | 1 | Amazon, QILIPSU (B07FFMW98K): $44.99 (4.7★, 386) | Grey; paint or wrap only in a light colour |
| Rubber-coated magnets, 110 lb, M6 stud | 4-pack | Amazon: $23.40 (4.8★) | Bolt through the floor, neoprene washer + silicone |
| M12 IP68 breather vent | 1 (2-pack) | Amazon: $5.88-9.95 | Stops condensation |
| PG11 IP68 cable gland, non-slip drawer liner, HDPE cutting board, 30 mm nylon standoffs | 1 each | hardware store | |
| USB 2.0 extension A male → A female, 3 m; car-plug cable for the hub's 12 V barrel | 1 each | any | Check the barrel size on the hub's adapter |
| Optional: 2.4 GHz SAW band-pass, SMA | 8 | AliExpress (1,000+ sold): $1.67 on sale to 3 Dec, $8.34 after | Only if the desense check fails; goes after the LNA |

Skipped: PGA-103 modules ($10.79 on sale, $20.75 after; about 0.5 dB better at 2.4 GHz, need checking for
supply voltage). Starlink Mini magnetic enclosures (41 mm tall, aluminium sides: blind sideways). Roof cargo boxes
($175+) work if you already have one: put the box inside it at the front.
