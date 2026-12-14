package com.rfsentinel.app.ui

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.math.abs
import kotlin.math.cos
import kotlin.random.Random

class ArrayDfTest {

    private val four = floatArrayOf(0f, 90f, 180f, 270f)

    /** What each antenna of [az] hears from a device at [bearing] (degrees from the front), [level] dBm at best. */
    private fun levels(az: FloatArray, pattern: Sweep.Pattern, bearing: Float, level: Float,
                       noise: (Int) -> Float = { 0f }, floor: Float = ArrayDf.FLOOR_DBM): Array<Float?> =
        Array(az.size) { i ->
            val v = level - pattern.lossDb(cos(Math.toRadians((bearing - az[i]).toDouble()))).toFloat() + noise(i)
            if (v > floor) Math.round(v).toFloat() else null
        }

    private fun off(a: Float, b: Float) = abs(Sweep.turn(a, b))

    @Test
    fun cleanPacketsGiveTheBearingAllRound() {
        val df = ArrayDf(four, Sweep.Pattern.PANEL)
        for (b in 0 until 360 step 15) {
            val packets = List(4) { ArrayDf.Packet(it * 100L, levels(four, Sweep.Pattern.PANEL, b.toFloat(), -60f)) }
            val e = df.estimate(packets)!!
            assertTrue("at $b got ${e.bearing}", off(b.toFloat(), e.bearing) <= 4)
            assertTrue("at $b only ${e.confidence}", e.confidence > 0.6f)
            assertEquals(4, e.heardBy)
        }
    }

    @Test
    fun oneCleanPacketIsEnough() {
        val df = ArrayDf(four, Sweep.Pattern.PANEL)
        val e = df.estimate(listOf(ArrayDf.Packet(0L, levels(four, Sweep.Pattern.PANEL, 130f, -55f))))!!
        assertTrue("got ${e.bearing}", off(130f, e.bearing) <= 6)
        assertEquals(1, e.packets)
    }

    @Test
    fun fadingAndReflectionsKeepItWithinTensOfDegrees() {
        val rnd = Random(7)
        val df = ArrayDf(four, Sweep.Pattern.PANEL)
        val errors = ArrayList<Int>()
        repeat(200) {
            val b = rnd.nextFloat() * 360f
            // Each antenna's own reflections and calibration (stay put), and fading per packet.
            val fixed = FloatArray(4) { (rnd.nextFloat() - 0.5f) * 6f }
            val packets = List(8) { t -> ArrayDf.Packet(t * 100L, levels(four, Sweep.Pattern.PANEL, b, -70f, { i -> fixed[i] + gauss(rnd) * 3f })) }
            val e = df.estimate(packets)!!
            errors += off(b, e.bearing)
        }
        errors.sort()
        assertTrue("median ${errors[errors.size / 2]}", errors[errors.size / 2] <= 15)
        assertTrue("90th ${errors[errors.size * 9 / 10]}", errors[errors.size * 9 / 10] <= 40)
    }

    @Test
    fun onlyTheFrontAntennaHearingItStillPointsFront() {
        val df = ArrayDf(four, Sweep.Pattern.PANEL)
        // Far off: only the antenna facing it hears it, the others (reporting other devices) stay silent.
        val packets = List(5) { ArrayDf.Packet(it * 500L, arrayOf(-89f, null, null, null)) }
        val e = df.estimate(packets, booleanArrayOf(true, true, true, true))!!
        assertTrue("got ${e.bearing}", off(0f, e.bearing) <= 40)
        assertEquals(1, e.heardBy)
        // Without silence to go by, one antenna alone says nothing.
        assertNull(df.estimate(packets.take(2), booleanArrayOf(true, true, true, true)))
    }

    @Test
    fun anUnpluggedAntennaIsNotASilentOne() {
        val df = ArrayDf(four, Sweep.Pattern.PANEL)
        // Device to the right (90°): the right antenna hears it best, but that board is unplugged.
        val heard = levels(four, Sweep.Pattern.PANEL, 90f, -60f).also { it[1] = null }
        val packets = List(5) { ArrayDf.Packet(it * 100L, heard.copyOf()) }
        val dead = df.estimate(packets, booleanArrayOf(true, false, true, true))!!
        assertTrue("got ${dead.bearing}", off(90f, dead.bearing) <= 20)
    }

    @Test
    fun twoAntennasTellLeftFromRightButNotFrontFromBack() {
        val two = floatArrayOf(315f, 45f)
        val df = ArrayDf(two, Sweep.Pattern.PANEL)
        val e = df.estimate(List(5) { ArrayDf.Packet(it * 100L, levels(two, Sweep.Pattern.PANEL, 30f, -60f)) })!!
        assertTrue("got ${e.bearing}", Sweep.turn(0f, e.bearing) in 1..179)
        assertTrue("too sure: ${e.confidence}", e.confidence < 0.9f)
    }

    @Test
    fun equalLevelsEverywhereAreNotSure() {
        val df = ArrayDf(four, Sweep.Pattern.PANEL)
        val e = df.estimate(List(6) { ArrayDf.Packet(it * 100L, arrayOf(-70f, -70f, -70f, -70f)) })!!
        assertTrue("sure of ${e.bearing}: ${e.confidence}", e.confidence < 0.3f)
    }

    @Test
    fun nothingToGoByGivesNothing() {
        val df = ArrayDf(four, Sweep.Pattern.PANEL)
        assertNull(df.estimate(emptyList()))
        assertNull(df.estimate(listOf(ArrayDf.Packet(0L, arrayOf(null, null, null, null)))))
        assertNull(ArrayDf(floatArrayOf(0f), Sweep.Pattern.PANEL).estimate(listOf(ArrayDf.Packet(0L, arrayOf(-50f)))))
    }

    @Test
    fun calibrationFindsEachAntennasOffset() {
        val gain = floatArrayOf(2f, -1f, 0f, -1f)
        val rnd = Random(3)
        // One slow turn: every antenna faced each device once, so its best is the device's level plus its own gain.
        val maxima = List(12) {
            val level = -50 - rnd.nextInt(30)
            Array<Pair<Int, Int>?>(4) { i -> (level + gain[i].toInt() + rnd.nextInt(-1, 2)) to 10 }
        }
        val off = ArrayDf.calibrate(maxima, 4)!!
        for (i in 0 until 4) assertEquals("antenna $i", -(gain[i] - gain.average().toFloat()), off[i], 1.1f)
        assertEquals(0f, off.sum(), 0.2f)
        assertNull(ArrayDf.calibrate(maxima.take(3), 4))
        // A device one antenna barely heard doesn't count.
        assertNull(ArrayDf.calibrate(List(5) { arrayOf<Pair<Int, Int>?>(-60 to 10, -60 to 10, -60 to 1, -60 to 10) }, 4))
    }

    @Test
    fun eightCheapPcbYagisAreAccurate() {
        val eight = FloatArray(8) { it * 45f }
        val p = Sweep.Pattern.PCB_YAGI
        val df = ArrayDf(eight, p)
        val rnd = Random(11)
        val errors = ArrayList<Int>()
        repeat(150) {
            val b = rnd.nextFloat() * 360f
            val fixed = FloatArray(8) { gauss(rnd) * 2.5f }
            val packets = List(8) { t -> ArrayDf.Packet(t * 100L, levels(eight, p, b, -70f, { i -> fixed[i] + gauss(rnd) * 3f })) }
            errors += off(b, df.estimate(packets)!!.bearing)
        }
        errors.sort()
        assertTrue("median ${errors[errors.size / 2]}", errors[errors.size / 2] <= 14)
        assertTrue("90th ${errors[errors.size * 9 / 10]}", errors[errors.size * 9 / 10] <= 36)
    }

    @Test
    fun turningWhileItListensKeepsTheBearing() {
        val eight = FloatArray(8) { it * 45f }
        val p = Sweep.Pattern.PCB_YAGI
        val df = ArrayDf(eight, p)
        // The device stays at compass 100°; the array turns from facing 0° (north) to facing 90° meanwhile.
        val facingNow = 90f
        val packets = List(10) { t ->
            val facing = t * 10f
            ArrayDf.Packet(t * 300L, levels(eight, p, 100f - facing, -65f)).turned(HeadingFusion.diff(facing, facingNow))
        }
        val e = df.estimate(packets)!!
        // From the front now (facing 90°): 10° right.
        assertTrue("got ${e.bearing}", off(10f, e.bearing) <= 4)
        assertTrue("only ${e.confidence}", e.confidence > 0.6f)
        // Not knowing about the turn smears it: the same packets, each taken as heard facing as now, fit worse.
        val blind = df.estimate(packets.map { it.turned(0f) })!!
        assertTrue("blind ${blind.spreadDeg} vs ${e.spreadDeg}", blind.spreadDeg > e.spreadDeg)
    }

    @Test
    fun aSilentAntennaCountsAsItFacedThen() {
        val df = ArrayDf(four, Sweep.Pattern.PANEL)
        // Only antenna 0 hears it (far off), the rest stay silent; back then the array faced 90° clockwise of the
        // way it faces now. The device was ahead of antenna 0 then: now it's to the right.
        val packets = List(5) { ArrayDf.Packet(it * 500L, arrayOf(-89f, null, null, null), turn = 90f) }
        val e = df.estimate(packets, booleanArrayOf(true, true, true, true))!!
        assertTrue("got ${e.bearing}", off(90f, e.bearing) <= 40)
    }

    @Test
    fun positionsEveryFifteenDegrees() {
        assertEquals("Front", ArrayLocate.position(0f))
        assertEquals("Front-right", ArrayLocate.position(45f))
        assertEquals("Front-right, 30°", ArrayLocate.position(30f))
        assertEquals("Right, 75°", ArrayLocate.position(75f))
        assertEquals("Front-left", ArrayLocate.position(-45f))
        assertEquals("Front, 345°", ArrayLocate.position(345f))
    }

    @Test
    fun aSlowTagGetsTheLongWindowAChattyDeviceTheShort() {
        val now = 20_000L
        fun pk(t: Long, heard: Int) = ArrayDf.Packet(t, Array(4) { i -> if (i < heard) -70f else null })
        // A phone: plenty in the last 3 s, so only those.
        val chatty = List(40) { pk(now - 9_750L + it * 250L, 3) }
        val a = ArrayLocate.pick(chatty, now) { false }
        assertTrue(a.isNotEmpty() && a.all { now - it.time <= ArrayLocate.WINDOW_MS })
        // A tag every 2 s: everything of the last 10 s.
        val tag = List(5) { pk(now - 9_000L + it * 2_000L, 3) }
        assertEquals(5, ArrayLocate.pick(tag, now) { false }.size)
        // ...but not from before you'd moved off.
        assertEquals(2, ArrayLocate.pick(tag, now) { t -> t <= now - 5_000L }.size)
    }

    @Test
    fun sidesInWords() {
        assertEquals("front", ArrayDf.side(0f))
        assertEquals("front", ArrayDf.side(350f))
        assertEquals("front-right", ArrayDf.side(44f))
        assertEquals("back", ArrayDf.side(185f))
        assertEquals("front-left", ArrayDf.side(300f))
        assertEquals("left", ArrayDf.side(-90f))
        assertNotNull(ArrayLocate.relative(40f))
        assertEquals("Front-right, 40° right", ArrayLocate.relative(40f))
        assertEquals("Behind the array", ArrayLocate.relative(178f))
        assertEquals("Left, 90° left", ArrayLocate.relative(270f))
    }

    @Test
    fun anAmplifierRaisesTheFloorByItsGainLessWhatItHearsBetter() {
        assertEquals(ArrayDf.FLOOR_DBM, ArrayDf.floorWithAmp(0f), 0f)
        assertEquals(ArrayDf.FLOOR_DBM, ArrayDf.floorWithAmp(-3f), 0f)
        val one = ArrayDf.floorWithAmp(10f)
        val two = ArrayDf.floorWithAmp(19f)
        assertEquals(-88.0f, one, 0.5f)
        assertEquals(-79.8f, two, 0.5f)
        // An LNA in front of the board buys about 4 dB at the antenna, a second one a little more: never the gain.
        for ((g, f) in listOf(10f to one, 19f to two)) {
            val gained = g - (f - ArrayDf.FLOOR_DBM)
            assertTrue("gained $gained dB with $g dB of gain", gained in 3f..6f)
        }
        assertTrue(two - one < 19f - 10f)
    }

    @Test
    fun withTheFloorMovedTheAmplifiedArrayAgreesWithThePlainOne() {
        // The same packets 10 dB stronger, with the floor moved for an amplifier, point the same way.
        val df = ArrayDf(floatArrayOf(0f, 45f, 90f, 135f, 180f, 225f, 270f, 315f), Sweep.Pattern.PCB_YAGI)
        val az = df.azimuths
        for (b in listOf(0f, 30f, 100f, 200f, 300f)) {
            val plain = List(6) { ArrayDf.Packet(it * 100L, levels(az, Sweep.Pattern.PCB_YAGI, b, -80f)) }
            val loud = List(6) { ArrayDf.Packet(it * 100L, levels(az, Sweep.Pattern.PCB_YAGI, b, -70f, floor = ArrayDf.floorWithAmp(10f))) }
            val e0 = df.estimate(plain)!!
            val e1 = df.estimate(loud, floorDbm = ArrayDf.floorWithAmp(10f))!!
            assertTrue("bearing $b: ${e0.bearing} vs ${e1.bearing}", off(e0.bearing, e1.bearing) <= 10f)
            assertTrue("bearing $b: ${e1.bearing}", off(e1.bearing, b) <= 15f)
        }
    }

    private fun gauss(r: Random): Float {
        var s = 0.0
        repeat(12) { s += r.nextDouble() }
        return (s - 6.0).toFloat()
    }
}
