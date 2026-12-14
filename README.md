# RF Sentinel field builds: APKs

Unofficial builds from this fork of [CIS-C0/RFSentinel](https://github.com/CIS-C0/RFSentinel). What each one changes
and why: `FIELD-CHANGELOG.md` on `main` or any `field/...` branch. Each APK was built from the source on its branch
(commit below); the branches sit on the exact upstream version each was made from. Checksums: `SHA256SUMS.txt`.

| APK | Built | Source (branch, commit) | Installs as |
|---|---|---|---|
| `RFSentinel-v2.51.0-lockon.apk` (30 MB) | 13 Dec 2026 | `field/lockon`, 471bd1d (2.51.0 + lock-on) | **RF Sentinel Lock-on**, `com.rfsentinel.app.lockon` |
| `RFSentinel-v2.48.1-antenna-array-v2.1-debug.apk` (54 MB) | 26 Nov 2026 | `field/antenna-array`, 9eb615d (2.48.1 + directional antenna + antenna array) | RF Sentinel (debug), `com.rfsentinel.app.debug` |
| `RFSentinel-v2.48.1-directional-antenna-debug.apk` (52 MB) | 23 Nov 2026 | `field/directional-antenna`, 6a84e07 (2.48.1 + directional antenna) | RF Sentinel (debug), `com.rfsentinel.app.debug` |

**Which to use:** the lock-on build, for a phone with a USB WiFi adapter (RTL8812BU / 8822BU, e.g. TP-Link Archer T3U
Plus). The two 2.48.1 builds are for the antenna-array work and older; they share one package, so installing one
replaces the other.

**Installing:** download the APK on the phone (open it here, then *Download raw file*), allow installs from that app
when Android asks, and install. These install next to the official app, which keeps its data. When the USB adapter
is plugged in, pick the app that should use it, and don't scan with two of them at once.

- Lock-on build: signed with this fork's own key, so later lock-on builds install over it. Open-source flavour
  (OpenFreeMap maps, no call transcripts). Fresh settings: for traces turn on *Log every sighting in traces*,
  *Record a trace whenever scanning starts*, *Save GPS position with matches* and *Log everything the USB WiFi adapter
  hears*; *USB WiFi bands* defaults to *Police channels first* and lock-on is on.
- 2.48.1 builds: debug builds (debug key), labelled RF Sentinel like the official app.

Not here: the fast-scan / fast-scan + range APKs (made in a separate session without their source; GPL-3.0 needs the
source with the binary), and earlier antenna-array APKs (v1, v2) whose exact source wasn't kept.

License: GPL-3.0, as upstream.
