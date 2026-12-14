package com.rfsentinel.app.service

import java.util.concurrent.ConcurrentHashMap

/**
 * The newest signal reading of the device being located, from each of this phone's own radios separately, so
 * Locate's sweep can follow only the radio that wears a directional antenna (a Yagi on the USB WiFi adapter, say)
 * and not the phone's own chip hearing the same device from every side. Only [watch]ed addresses are kept: a
 * monitor-mode adapter hears thousands. Any thread. Pure (unit-tested).
 */
object RadioReadings {

    enum class Radio { PHONE, USB_WIFI, USB_BT, ESP32 }

    class Reading(val time: Long, val rssi: Int)

    @Volatile private var watched: Set<String> = emptySet()
    private val last = ConcurrentHashMap<String, Reading>()

    /** Keeps readings for these addresses only (the located device, and the address it rotated to); none to stop. */
    fun watch(macs: Collection<String>) {
        val w = macs.map { it.uppercase() }.toSet()
        if (w == watched) return
        watched = w
        last.keys.removeAll { key -> key.substringAfter('|') !in w }
    }

    /** [radio] heard [mac] at [rssi] dBm at [time]. */
    fun heard(radio: Radio, mac: String, rssi: Int, time: Long) {
        val m = mac.uppercase()
        if (m !in watched) return
        last.merge(key(radio, m), Reading(time, rssi)) { old, new -> if (new.time >= old.time) new else old }
    }

    /** The newest reading of [mac] from [radio], or null. */
    fun last(radio: Radio, mac: String): Reading? = last[key(radio, mac.uppercase())]

    fun clear() { watched = emptySet(); last.clear() }

    private fun key(radio: Radio, mac: String) = "${radio.name}|$mac"
}
