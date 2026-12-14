# RFS-DF sector firmware

One ESP32 board per directional antenna of an RF Sentinel **antenna array** (Settings → Alerts → Locate
direction → Antenna array). Each board listens on its own antenna (WiFi promiscuous + passive Bluetooth LE
scan), and the app compares what the boards hear to show the located device's direction without turning.
They listen non-stop and send every packet of the device being located the moment they hear it (up to 250 a
second each). They also report every device they hear four times a second, so they keep working as ordinary
scanners.

Listen-only: it never transmits WiFi frames and scans Bluetooth passively.

## Hardware

- ESP32 boards with an external antenna jack. Budget pick: **Seeed XIAO ESP32-C3** (about $4.35 from Seeed's
  own AliExpress store; native USB, U.FL jack, no LED). **XIAO ESP32-S3** works the same and can blink its LED.
  Other ESP32-C3/C6/S3 and classic ESP32 boards work too; boards with a USB-UART chip (CP2102, CH340) are limited
  to 115200 baud, so they report fewer packets a second. Avoid the "ESP32-C3 SuperMini": its chip antenna is weak
  and using its antenna socket means moving a tiny resistor.
- One directional antenna per board, all the same model. Budget pick: the 2.4 GHz **PCB Yagi "416"** (about $2,
  sold as 10 dBi; PCB Yagis that size measure 6-8 dBi), standing up (elements vertical), about 75° wide.
- A **U.FL (IPEX-1) to SMA male** pigtail per board ("IPX to SMA-J", 10 cm). The PCB Yagi has an SMA *socket*
  (center hole), so the pigtail needs a center *pin*. An RP-SMA pigtail screws on but doesn't connect: that
  antenna then hears about 20 dB less (Antenna array setup flags it after calibration).
- A **powered** USB hub with an OTG adapter to the phone: eight XIAO ESP32-C3 boards draw about 0.7 A.
- Mount the antennas back-to-back around one post, at the same height, each board right behind its antenna
  (short pigtail; run USB, not coax, back to the hub). Eight pointing every 45° is about twice as accurate as
  four, and has no weak spots between beams. The method needs no spacing between antennas, and spreading them
  out only adds blocking, reflections and flex. Raise the cluster clear of a car roof or your body.

## Build and flash

PlatformIO: `pio run -d firmware/rfs-df-sector -e xiao_esp32c3 -t upload` (or `-e xiao_esp32s3`).

Arduino CLI (Arduino-ESP32 core 3.x):

```sh
arduino-cli core update-index --additional-urls https://espressif.github.io/arduino-esp32/package_esp32_index.json
arduino-cli core install esp32:esp32 --additional-urls https://espressif.github.io/arduino-esp32/package_esp32_index.json
# XIAO ESP32-C3: the board's defaults already put Serial on USB
arduino-cli compile --fqbn esp32:esp32:XIAO_ESP32C3 firmware/rfs-df-sector
arduino-cli upload  --fqbn esp32:esp32:XIAO_ESP32C3 -p /dev/ttyACM0 firmware/rfs-df-sector
# XIAO ESP32-S3: hardware CDC; keep CDCOnBoot at its default (the value "cdc" means Disabled)
arduino-cli compile --fqbn esp32:esp32:XIAO_ESP32S3:USBMode=hwcdc firmware/rfs-df-sector
arduino-cli upload  --fqbn esp32:esp32:XIAO_ESP32S3:USBMode=hwcdc -p /dev/ttyACM0 firmware/rfs-df-sector
```

Arduino IDE: board "XIAO_ESP32C3" (or "XIAO_ESP32S3" with *USB CDC On Boot: Enabled* and *USB Mode: Hardware
CDC and JTAG*).

Flash every board the same way. Then in RF Sentinel, start the scan with the boards plugged in and open
**Antenna array setup**. To tell the boards apart, hold a phone with WiFi on against one antenna: that board's
row says LOUDEST (or press **Blink** on a board with an LED). Set where each one points (every 15°), pick
the antenna type, and **Calibrate** (turn the array round once, slowly).

## Serial protocol

Lines out:

```
#RFSDF v=1 id=<12 hex digits> chip=<model> fw=<version> mode=<scan|ble|wifi> ch=<channel, 0 hopping> drop=<n>
P,<w|b>,<mac>,<rssi>,<seq>,<channel>,<millis>      one packet of a followed device (seq: 802.11 sequence number, -1 for BLE)
D,w,<mac>,<rssi>,<channel>,<a|c|s>,<ssid>          a WiFi device since the last report (every 250 ms): access point, client asking, other sender
D,b,<mac>,<rssi>,<company|->,<uuid16|->,<name>     a Bluetooth device since the last report (ids in hex)
OK <command>                                       a command's acknowledgement (ignored by the app)
```

Commands in (one per line): `TARGET <mac>[,<mac>...]` (up to 8), `TARGET *` (every device, at most every
200 ms each: calibration), `TARGET -`; `CH <n>` (0: hop channels 1-13, 110 ms each); `MODE scan|ble|wifi`;
`BLINK`.

Test by hand with any serial terminal: the hello line comes every second; type `TARGET *` and `P,` lines
follow.
