package com.rfsentinel.app.service

import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class RadioReadingsTest {

    @After
    fun tearDown() = RadioReadings.clear()

    @Test
    fun keepsEachRadiosNewestReadingOfTheWatchedDeviceOnly() {
        RadioReadings.watch(listOf("aa:bb:cc:dd:ee:ff"))
        RadioReadings.heard(RadioReadings.Radio.USB_WIFI, "AA:BB:CC:DD:EE:FF", -70, 1_000L)
        RadioReadings.heard(RadioReadings.Radio.PHONE, "AA:BB:CC:DD:EE:FF", -60, 1_100L)
        RadioReadings.heard(RadioReadings.Radio.USB_WIFI, "11:22:33:44:55:66", -50, 1_200L)
        assertEquals(-70, RadioReadings.last(RadioReadings.Radio.USB_WIFI, "aa:bb:cc:dd:ee:ff")!!.rssi)
        assertEquals(-60, RadioReadings.last(RadioReadings.Radio.PHONE, "AA:BB:CC:DD:EE:FF")!!.rssi)
        assertNull(RadioReadings.last(RadioReadings.Radio.USB_WIFI, "11:22:33:44:55:66")) // not watched
        assertNull(RadioReadings.last(RadioReadings.Radio.ESP32, "AA:BB:CC:DD:EE:FF")) // that radio didn't hear it
        // A report that arrives late doesn't replace a newer one.
        RadioReadings.heard(RadioReadings.Radio.USB_WIFI, "AA:BB:CC:DD:EE:FF", -90, 900L)
        assertEquals(1_000L, RadioReadings.last(RadioReadings.Radio.USB_WIFI, "AA:BB:CC:DD:EE:FF")!!.time)
    }

    @Test
    fun watchingAnotherDeviceDropsTheOldOnesReadings() {
        RadioReadings.watch(listOf("AA:BB:CC:DD:EE:FF"))
        RadioReadings.heard(RadioReadings.Radio.ESP32, "AA:BB:CC:DD:EE:FF", -75, 1_000L)
        // It rotated its address: both are watched, the old reading stays.
        RadioReadings.watch(listOf("AA:BB:CC:DD:EE:FF", "12:34:56:78:9A:BC"))
        assertEquals(-75, RadioReadings.last(RadioReadings.Radio.ESP32, "AA:BB:CC:DD:EE:FF")!!.rssi)
        RadioReadings.watch(listOf("12:34:56:78:9A:BC"))
        assertNull(RadioReadings.last(RadioReadings.Radio.ESP32, "AA:BB:CC:DD:EE:FF"))
        RadioReadings.watch(emptyList())
        RadioReadings.heard(RadioReadings.Radio.ESP32, "12:34:56:78:9A:BC", -70, 2_000L)
        assertNull(RadioReadings.last(RadioReadings.Radio.ESP32, "12:34:56:78:9A:BC"))
    }
}
