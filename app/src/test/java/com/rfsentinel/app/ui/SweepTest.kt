package com.rfsentinel.app.ui

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.math.cos
import kotlin.math.roundToInt

class SweepTest {

    @Test
    fun antennaPatternsHaveTheirBeamAndBack() {
        val yagi = Sweep.Pattern.YAGI
        assertEquals(0.0, yagi.lossDb(1.0), 0.001)
        assertEquals(3.0, yagi.lossDb(cos(Math.toRadians(15.0))), 0.01) // half its 30° beam
        assertEquals(16.0, yagi.lossDb(-1.0), 0.001)
        assertEquals(3.0, Sweep.Pattern.PANEL.lossDb(cos(Math.toRadians(32.5))), 0.01)
        // The body keeps the plain rise and fall RadarTrack has always modelled: 8 dB behind, half of it sideways.
        assertEquals(4.0, Sweep.Pattern.BODY.lossDb(0.0), 0.001)
        assertTrue(Sweep.Pattern.BODY.isBody)
        assertFalse(yagi.isBody)
    }

    @Test
    fun yagiTurnFindsTheDeviceSharply() {
        val s = Sweep(Sweep.Pattern.YAGI)
        // A turn with the device at 250°, heard all the way round (close by), with ±2 dB of fading.
        for ((i, h) in (0 until 360 step 3).withIndex()) {
            val fade = i * 7 % 5 - 2
            s.add(1_000L + i * 100L, h.toFloat(), (-60 - Sweep.Pattern.YAGI.lossDb(cos(Math.toRadians(h - 250.0))) + fade).roundToInt())
        }
        val e = s.estimate(13_000L)!!
        assertEquals(250f, e.bearing, 8f)
        assertTrue(e.toString(), Sweep.locks(e))
        assertTrue(e.toString(), e.frontBackDb > 10f)
    }

    @Test
    fun yagiLocksEvenWhenOnlyItsFrontHearsTheDevice() {
        val s = Sweep(Sweep.Pattern.YAGI)
        // A slow turn (1° every 100 ms) on a device far off at 110°: only within about 70° of it is it heard at all.
        for (h in 0 until 360) {
            val t = 1_000L + h * 100L
            s.face(t, h.toFloat())
            val rssi = -80 - Sweep.Pattern.YAGI.lossDb(cos(Math.toRadians(h - 110.0)))
            if (rssi >= -90) s.add(t, h.toFloat(), rssi.roundToInt())
        }
        // The chest sweep would wait for 7 sectors heard; the beam needs only its front.
        assertTrue(s.sectors(37_000L).count { it != null } == Sweep.SECTORS)
        val e = s.estimate(37_000L)!!
        assertEquals(110f, e.bearing, 10f)
        assertTrue(e.toString(), Sweep.locks(e))
    }

    @Test
    fun slowTurnEitherWayGivesTheSameDirection() {
        // Each sector keeps only its newest readings, all at the end you turned to last: no pull either way.
        for (clockwise in listOf(true, false)) {
            val s = Sweep(Sweep.Pattern.YAGI)
            for (step in 0 until 360) {
                val h = if (clockwise) step else 359 - step
                val t = 1_000L + step * 100L
                s.face(t, h.toFloat())
                s.add(t, h.toFloat(), (-70 - Sweep.Pattern.YAGI.lossDb(cos(Math.toRadians(h - 200.0)))).roundToInt())
            }
            assertEquals("clockwise=$clockwise", 200f, s.estimate(37_000L)!!.bearing, 4f)
        }
    }

    @Test
    fun panelTurnWithFadingStillPointsTheRightWay() {
        val s = Sweep(Sweep.Pattern.PANEL)
        for ((i, h) in (0 until 360 step 5).withIndex()) {
            val fade = (i * 3 % 7) - 3
            s.add(1_000L + i * 150L, h.toFloat(), (-70 - Sweep.Pattern.PANEL.lossDb(cos(Math.toRadians(h - 20.0))) + fade).roundToInt())
        }
        val e = s.estimate(12_000L)!!
        assertTrue(e.toString(), kotlin.math.abs(Sweep.turn(20f, e.bearing)) <= 12) // across north
        assertTrue(e.toString(), Sweep.locks(e))
    }

    @Test
    fun fullTurnFindsTheStrongestSide() {
        val s = Sweep()
        // A slow turn: -80 dBm with your back to it, -66 facing east (about 90°).
        for (h in 0 until 360 step 10) s.add(1_000L + h * 10, h.toFloat(), if (h in 90..110) -66 else -80)
        assertEquals(105f, s.estimate(5_000L)!!.bearing, 0.1f)
        assertEquals("E", Sweep.compassPoint(105f))
    }

    @Test
    fun bodyShadowWithFadingLocksOnTheRightSide() {
        val s = Sweep()
        // Facing it (200°) 10 dB stronger than turned away, plus fading of up to ±3 dB.
        for (h in 0 until 360 step 5) {
            val fade = (h / 5 * 3 % 7) - 3
            s.add(1_000L + h * 50, h.toFloat(), (-75 + 5 * cos(Math.toRadians(h - 200.0)) + fade).toInt())
        }
        val e = s.estimate(20_000L)!!
        assertEquals(200f, e.bearing, 15f)
        assertTrue(e.toString(), Sweep.locks(e))
    }

    @Test
    fun noDirectionUntilTurnedOrWhenFlat() {
        val half = Sweep()
        for (h in 0 until 180 step 10) half.add(1_000L, h.toFloat(), if (h == 90) -60 else -80)
        assertNull(half.estimate(1_000L)) // only half a turn
        val flat = Sweep()
        for (h in 0 until 360 step 10) flat.add(1_000L, h.toFloat(), -70 - (h / 10) % 2)
        assertFalse(Sweep.locks(flat.estimate(1_000L)!!)) // no side stands out
        // Old readings drop out.
        assertEquals(0, flat.covered(1_000L + Sweep.WINDOW_MS + 1))
    }

    @Test
    fun quickTurnWithAPacketEvery40DegreesStillLocks() {
        val s = Sweep()
        // One turn in about 4 s: a packet only every 40°, so a few sectors are skipped.
        for (h in 0 until 360 step 40) s.add(1_000L + h * 10, h.toFloat(), (-75 + 5 * cos(Math.toRadians(h - 200.0))).toInt())
        assertEquals(12, s.covered(5_000L))
        val e = s.estimate(5_000L)!!
        assertEquals(200f, e.bearing, 15f)
        assertTrue(e.toString(), Sweep.locks(e))
    }

    @Test
    fun facingAwayWithNothingHeardCountsAsTheShadow() {
        val s = Sweep()
        // Heard every 200 ms facing 0..270°, nothing at all with your back to it (300..360°).
        for (h in 0 until 270 step 3) { s.add(1_000L + h * 20, h.toFloat(), (-70 + 6 * cos(Math.toRadians(h - 120.0))).toInt()) }
        assertNull(s.sectors(7_000L)[10])
        for (t in 0..40) s.face(7_000L + t * 50, 315f) // 2 s facing 315° with nothing heard
        val weak = s.sectors(9_000L)[10]!!
        assertTrue("$weak", weak <= s.sectors(9_000L).filterNotNull().min())
    }

    @Test
    fun standingStillKeepsTheOtherSides() {
        val s = Sweep()
        for (h in 0 until 360 step 10) s.add(1_000L + h * 10, h.toFloat(), -70)
        // A minute facing one way, heard all along: the rest of the turn stays.
        for (t in 0 until 300) s.add(5_000L + t * 200, 180f, -75)
        assertEquals(12, s.covered(65_000L))
    }

    @Test
    fun locksOnlyOnceItHolds() {
        val s = Sweep()
        for (h in 0 until 360 step 5) s.add(1_000L + h * 50, h.toFloat(), (-75 + 5 * cos(Math.toRadians(h - 120.0))).toInt())
        assertNull(s.settled(19_000L)) // just became clear
        s.add(19_500L, 120f, -70)
        assertNull(s.settled(19_500L))
        s.add(20_500L, 125f, -70)
        assertEquals(120f, s.settled(20_500L)!!.bearing, 15f)
    }

    @Test
    fun headingAtWhenHeardGoesTheShortWay() {
        assertEquals(360f, Sweep.headingAt(5L, 0L, 350f, 10L, 10f), 0.01f)
        assertEquals(15f, Sweep.headingAt(50L, 0L, 10f, 100L, 20f), 0.01f)
        assertEquals(20f, Sweep.headingAt(500L, 0L, 10f, 100L, 20f), 0.01f)
    }

    @Test
    fun turnIsShortestWay() {
        assertEquals(30, Sweep.turn(10f, 40f))
        assertEquals(-20, Sweep.turn(10f, 350f))
        assertEquals(180, Sweep.turn(0f, 180f).let { kotlin.math.abs(it) })
    }
}
