package com.rfsentinel.app.service

import com.rfsentinel.app.ui.ArrayPackets
import com.rfsentinel.app.usb.AntennaCheck
import org.junit.After
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ArrayReadingsTest {

    private val dev = "AA:BB:CC:DD:EE:FF"
    private val layout = ArrayReadings.Layout(listOf("esp:000000000001", "esp:000000000002", "chain:A", "chain:B"),
        floatArrayOf(0f, 90f, 180f, 270f), floatArrayOf(1f, -1f, 0f, 0.5f))

    @After fun tearDown() { ArrayReadings.clear(); ArrayReadings.ampDb = 0f }

    @Test
    fun anAmplifiersGainComesOffWhatDistancesGoBy() {
        assertEquals(-60, ArrayReadings.withoutAmp(-60))
        ArrayReadings.ampDb = 10f
        assertEquals(-70, ArrayReadings.withoutAmp(-60))
        ArrayReadings.ampDb = 19f
        assertEquals(-79, ArrayReadings.withoutAmp(-60))
    }

    @Test
    fun boardsPacketsComeBackTogetherAndCalibrated() {
        ArrayReadings.locate(layout, listOf(dev.lowercase()), ble = true, channel = 0)
        val t0 = ArrayReadings.target
        assertEquals(listOf(dev), t0.macs)
        assertEquals(true, t0.ble)
        // Each board says when it heard it on its own clock: the adverts land together though the lines didn't.
        ArrayReadings.board("000000000001", dev, -60, ArrayPackets.Kind.ADVERT, -1, boardMs = 5_000L, now = 100_000L)
        ArrayReadings.board("000000000002", dev, -70, ArrayPackets.Kind.ADVERT, -1, boardMs = 9_000L, now = 100_003L)
        ArrayReadings.board("000000000001", "11:22:33:44:55:66", -40, ArrayPackets.Kind.ADVERT, -1, 5_001L, 100_004L) // not followed
        val got = ArrayReadings.recent(101_000L, 5_000L)
        assertEquals(1, got.size)
        assertArrayEquals(arrayOf<Float?>(-59f, -71f, null, null), got[0].levels)
        val alive = ArrayReadings.alive(101_000L)
        assertTrue(alive[0] && alive[1]); assertFalse(alive[2])
    }

    @Test
    fun theAdaptersChainsHearTheSameFrame() {
        ArrayReadings.locate(layout, listOf(dev), ble = false, channel = 36)
        assertEquals(36, AntennaCheck.locateChannel)
        val frame = ByteArray(30)
        val ta = 10
        dev.split(':').forEachIndexed { i, h -> frame[ta + i] = h.toInt(16).toByte() }
        ArrayReadings.chains(frame, ta, 50_000L, -62, -75, null, null)
        frame[ta] = 0x02 // someone else
        ArrayReadings.chains(frame, ta, 50_010L, -30, -30, null, null)
        val got = ArrayReadings.recent(50_100L, 5_000L)
        assertEquals(1, got.size)
        assertArrayEquals(arrayOf<Float?>(null, null, -62f, -74.5f), got[0].levels)
        ArrayReadings.stop()
        assertEquals(0, AntennaCheck.locateChannel)
        assertTrue(ArrayReadings.recent(50_200L, 5_000L).isEmpty())
    }

    @Test
    fun theStrongestBoardsReportGoesToTheDeviceList() {
        assertTrue(ArrayReadings.mergeAggregate(dev, -70, 0L))
        assertTrue(ArrayReadings.mergeAggregate(dev, -60, 100L))
        assertFalse(ArrayReadings.mergeAggregate(dev, -75, 200L))
        assertTrue(ArrayReadings.mergeAggregate(dev, -75, 1_200L)) // a second on: whatever comes
    }

    @Test
    fun calibrationFromOneTurn() {
        val keys = listOf("esp:000000000001", "esp:000000000002", "esp:000000000003")
        assertNull(ArrayReadings.finishCalibration(keys))
        ArrayReadings.startCalibration()
        assertTrue(ArrayReadings.target.all)
        val gain = intArrayOf(3, 0, -3)
        for (d in 0 until 6) for (b in 0 until 3) for (k in 0 until 4)
            ArrayReadings.board("00000000000${b + 1}", "02:00:00:00:00:0$d", -60 - d + gain[b] - k, ArrayPackets.Kind.ADVERT, -1, null, 1_000L + k)
        assertEquals(6 to 6, ArrayReadings.calibrationProgress(keys))
        val off = assertNotNull(ArrayReadings.finishCalibration(keys)).let { ArrayReadings.target to it }
        assertFalse(off.first.all)
        assertArrayEquals(floatArrayOf(-3f, 0f, 3f), off.second, 0.01f)
        assertFalse(ArrayReadings.calibrating)
    }

    private fun <T> assertNotNull(v: T?): T { org.junit.Assert.assertNotNull(v); return v!! }
}
