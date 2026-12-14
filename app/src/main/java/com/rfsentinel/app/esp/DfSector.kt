package com.rfsentinel.app.esp

import com.rfsentinel.app.service.ArrayReadings

/**
 * The RFS-DF sector firmware (firmware/rfs-df-sector): an ESP32 board on one directional antenna of an antenna
 * array, for Locate's direction without turning. It says hello every second, reports every packet of the devices
 * it is told to follow (every device's while the array calibrates) and, four times a second (once in firmware 0.1),
 * every device it heard with its strongest signal, so the boards keep working as ordinary scanners too. Its lines:
 *
 *     #RFSDF v=1 id=<12 hex digits> chip=<model> fw=<version> mode=<scan|ble|wifi> ch=<channel, 0 hopping>
 *     P,<w|b>,<mac>,<rssi>,<seq>,<channel>,<board ms>      one packet: seq the 802.11 sequence number, -1 for Bluetooth
 *     D,w,<mac>,<rssi>,<channel>,<a|c|s>,<ssid>           a WiFi device since the last report: access point, client asking, other sender
 *     D,b,<mac>,<rssi>,<company id|->,<uuid16|->,<name>   a Bluetooth device since the last report (ids in hex)
 *
 * and what it is told, one command per line: `TARGET <mac>[,<mac>...]` (`*` every device, `-` none), `CH <n>`
 * (0: hop), `MODE scan|ble|wifi`, `BLINK` (its LED, to find which board is which). Pure (unit-tested).
 */
object DfSector {

    const val MAGIC = "#RFSDF"

    sealed interface Line
    data class Hello(val id: String, val chip: String, val fw: String, val mode: String, val channel: Int) : Line
    data class Packet(val ble: Boolean, val mac: String, val rssi: Int, val seq: Int, val channel: Int, val boardMs: Long) : Line
    data class Device(val sighting: EspSighting) : Line

    fun recognises(text: String) = MAGIC in text

    /** One line from the board, null when it isn't one of its lines (or is garbled). */
    fun parse(raw: String): Line? {
        val line = raw.trim()
        when {
            line.startsWith(MAGIC) -> {
                val kv = line.removePrefix(MAGIC).trim().split(' ').mapNotNull { f ->
                    f.indexOf('=').takeIf { it > 0 }?.let { f.substring(0, it) to f.substring(it + 1) }
                }.toMap()
                val id = kv["id"]?.uppercase()?.takeIf { ID.matches(it) } ?: return null
                return Hello(id, kv["chip"].orEmpty(), kv["fw"].orEmpty(), kv["mode"].orEmpty(), kv["ch"]?.toIntOrNull() ?: 0)
            }
            line.startsWith("P,") -> {
                val f = line.split(',')
                if (f.size != 7 || f[1] !in KINDS) return null
                val mac = mac(f[2]) ?: return null
                val rssi = f[3].toIntOrNull()?.takeIf { it in -120..0 } ?: return null
                return Packet(f[1] == "b", mac, rssi, f[4].toIntOrNull() ?: -1, f[5].toIntOrNull() ?: 0, f[6].toLongOrNull() ?: return null)
            }
            line.startsWith("D,") -> {
                val f = line.split(',', limit = 7)
                if (f.size != 7 || f[1] !in KINDS) return null
                val mac = mac(f[2]) ?: return null
                val rssi = f[3].toIntOrNull()?.takeIf { it in -120..0 } ?: return null
                val name = f[6].takeIf { it.isNotBlank() }
                return Device(if (f[1] == "w") {
                    val ch = f[4].toIntOrNull() ?: 0
                    val client = f[5] != "a"
                    EspSighting(mac, rssi, ble = false, name = name.takeIf { !client }, frequencyMhz = frequency(ch),
                        client = client, probedSsids = listOfNotNull(name.takeIf { f[5] == "c" }))
                } else {
                    EspSighting(mac, rssi, ble = true, name = name, companyId = f[4].toIntOrNull(16), serviceUuid16 = f[5].toIntOrNull(16))
                })
            }
        }
        return null
    }

    /** What to tell a board so it follows [t]. */
    fun commands(t: ArrayReadings.Target): List<String> {
        val follow = when {
            t.all -> "TARGET *"
            t.macs.isEmpty() -> "TARGET -"
            else -> "TARGET " + t.macs.joinToString(",")
        }
        val mode = when {
            t.all || t.macs.isEmpty() || t.ble == null -> "MODE scan"
            t.ble -> "MODE ble"
            else -> "MODE wifi"
        }
        val ch = if (!t.all && t.macs.isNotEmpty() && t.ble == false && t.channel in 1..177) t.channel else 0
        return listOf(follow, mode, "CH $ch")
    }

    fun frequency(channel: Int): Int = when (channel) {
        in 1..13 -> 2407 + 5 * channel
        14 -> 2484
        in 32..177 -> 5000 + 5 * channel
        else -> 0
    }

    fun channel(frequencyMhz: Int): Int = when (frequencyMhz) {
        2484 -> 14
        in 2412..2472 -> (frequencyMhz - 2407) / 5
        in 5160..5885 -> (frequencyMhz - 5000) / 5
        else -> 0
    }

    private fun mac(s: String): String? = s.uppercase().takeIf { MAC.matches(it) }

    private val KINDS = setOf("w", "b")
    private val ID = Regex("[0-9A-F]{12}")
    private val MAC = Regex("([0-9A-F]{2}:){5}[0-9A-F]{2}")
}
