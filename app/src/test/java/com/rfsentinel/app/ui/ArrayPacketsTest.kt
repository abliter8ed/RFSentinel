package com.rfsentinel.app.ui

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ArrayPacketsTest {

    @Test
    fun wifiFramesMatchBySequenceNumberWhateverTheOrder() {
        val g = ArrayPackets(3)
        g.add(0, 1_000L, -60f, ArrayPackets.Kind.FRAME, seq = 17)
        g.add(1, 1_010L, -70f, ArrayPackets.Kind.FRAME, seq = 18)
        g.add(2, 1_040L, -75f, ArrayPackets.Kind.FRAME, seq = 17)
        g.add(1, 1_090L, -66f, ArrayPackets.Kind.FRAME, seq = 17) // the board was slower with this one
        g.add(0, 1_100L, -58f, ArrayPackets.Kind.FRAME, seq = 17) // a retry: the stronger counts
        assertTrue(g.take(1_200L).isEmpty()) // still open
        val out = g.take(1_000L + ArrayPackets.FRAME_MS + 5)
        assertEquals(1, out.size)
        assertArrayEquals(arrayOf<Float?>(-58f, -66f, -75f), out[0].levels)
        val later = g.take(1_010L + ArrayPackets.FRAME_MS + 5)
        assertArrayEquals(arrayOf<Float?>(null, -70f, null), later[0].levels)
        assertTrue(g.take(10_000L).isEmpty()) // each once
    }

    @Test
    fun advertsMatchByTimeAndTheSameAntennaAgainStartsTheNext() {
        val g = ArrayPackets(2)
        g.add(0, 0L, -60f, ArrayPackets.Kind.ADVERT)
        g.add(1, 4L, -64f, ArrayPackets.Kind.ADVERT)
        g.add(0, 20L, -61f, ArrayPackets.Kind.ADVERT) // the next advertising event (a fast advertiser)
        g.add(1, 300L, -80f, ArrayPackets.Kind.ADVERT) // much later: its own packet
        val out = g.take(1_000L)
        assertEquals(3, out.size)
        assertArrayEquals(arrayOf<Float?>(-60f, -64f), out[0].levels)
        assertArrayEquals(arrayOf<Float?>(-61f, null), out[1].levels)
        assertArrayEquals(arrayOf<Float?>(null, -80f), out[2].levels)
    }

    @Test
    fun aFrameWithoutSequenceNumberGoesByTime() {
        val g = ArrayPackets(2)
        g.add(0, 0L, -60f, ArrayPackets.Kind.FRAME, seq = -1)
        g.add(1, 10L, -62f, ArrayPackets.Kind.FRAME, seq = -1)
        assertArrayEquals(arrayOf<Float?>(-60f, -62f), g.take(500L).single().levels)
    }

    @Test
    fun reportsShareAWindowAndWholeFramesComeAtOnce() {
        val g = ArrayPackets(3)
        g.add(0, 0L, -70f, ArrayPackets.Kind.REPORT)
        g.add(2, 900L, -80f, ArrayPackets.Kind.REPORT)
        g.whole(950L, arrayOf(null, -65f, null))
        g.add(5, 960L, -1f, ArrayPackets.Kind.REPORT) // no such antenna
        val now = g.take(1_000L)
        assertEquals(1, now.size)
        assertArrayEquals(arrayOf<Float?>(null, -65f, null), now[0].levels)
        val out = g.take(2_000L)
        assertArrayEquals(arrayOf<Float?>(-70f, null, -80f), out.single().levels)
    }

    @Test
    fun aPacketEveryLiveAntennaHasReportedGoesOutAtOnce() {
        val g = ArrayPackets(3)
        val alive = booleanArrayOf(true, true, false) // the third board is unplugged
        g.add(0, 1_000L, -60f, ArrayPackets.Kind.FRAME, seq = 5)
        assertTrue(g.take(1_005L, alive).isEmpty()) // one of two live antennas so far
        g.add(1, 1_008L, -66f, ArrayPackets.Kind.FRAME, seq = 5)
        val out = g.take(1_010L, alive) // both live ones have it: no waiting out the window
        assertArrayEquals(arrayOf<Float?>(-60f, -66f, null), out.single().levels)
        // Without knowing who's alive it waits as before.
        val h = ArrayPackets(2)
        h.add(0, 0L, -60f, ArrayPackets.Kind.FRAME, seq = 9)
        h.add(1, 5L, -61f, ArrayPackets.Kind.FRAME, seq = 9)
        assertTrue(h.take(10L).isEmpty())
        assertEquals(1, h.take(ArrayPackets.FRAME_MS + 5).size)
    }
}
