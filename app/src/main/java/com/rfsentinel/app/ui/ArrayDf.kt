package com.rfsentinel.app.ui

import kotlin.math.cos
import kotlin.math.exp
import kotlin.math.hypot
import kotlin.math.ln
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin
import kotlin.math.sqrt

/**
 * Direction finding without turning: directional antennas fixed pointing different ways (an antenna array; how far
 * apart they sit doesn't matter, only where each points). Each packet of the device is heard by several antennas at
 * once, and how much stronger one hears it than another says where it is, from a single packet, with no sweep.
 *
 * For each bearing (degrees clockwise from the array's front) the antennas' beams ([Sweep.Pattern]) predict how the
 * levels should differ; the bearing whose prediction matches best wins. Each packet's own level is left free, so the
 * device's power, its distance and fading common to every antenna cancel out. The beam's contrast is fitted too,
 * held near the pattern's usual one (reflections fill a beam's back in). Antennas that heard none of the device's
 * packets while others did count against bearings that would point them at it. How sure: the spread of the fit
 * over all bearings, with per-packet fading that averages out and errors that don't (each antenna's reflections,
 * its calibration). An array that turns while it listens (carried, or on a car going round a corner) loses nothing:
 * each packet says how far it had turned, and a turn only puts other antennas, with other reflections, on the
 * device. Pure (unit-tested).
 */
class ArrayDf(azimuths: FloatArray, val pattern: Sweep.Pattern) {

    /** Where each antenna points, degrees clockwise from the array's front. */
    val azimuths: FloatArray = azimuths.copyOf()
    val size get() = azimuths.size

    /**
     * One packet of the device: the level each antenna heard it at (dBm, calibrated), null where one didn't.
     * [turn]: how far the array faced clockwise of the way it faces now when this was heard (degrees; 0 unknown).
     */
    class Packet(val time: Long, val levels: Array<Float?>, val turn: Float = 0f) {
        val heard: Int get() = levels.count { it != null }
        /** This packet, heard with the array facing [deg] clockwise of the way it faces now. */
        fun turned(deg: Float) = Packet(time, levels, deg)
    }

    data class Estimate(
        /** Degrees clockwise from the array's front. */
        val bearing: Float,
        /** About how far off it may be (degrees, one sigma). */
        val spreadDeg: Float,
        /** 0..1, from [spreadDeg]. */
        val confidence: Float,
        /** How much weaker an antenna facing away hears it than one facing it, as fitted (dB). */
        val contrastDb: Float,
        /** Packets that went into it. */
        val packets: Int,
        /** Antennas that heard it at least once. */
        val heardBy: Int,
        /** Each antenna's mean level over those packets (dBm, calibrated), null where it heard none. */
        val levels: List<Float?>,
    )

    private val steps = 360 / STEP_DEG
    /** The beam's shape (0 facing the device, 1 facing away) per candidate bearing and antenna. */
    private val shapes = Array(steps) { s ->
        DoubleArray(size) { i -> pattern.shape(cos(Math.toRadians((s * STEP_DEG - azimuths[i]).toDouble()))) }
    }

    /**
     * The bearing that best explains [packets] (the newest [MAX_PACKETS] count), or null without enough to go by:
     * no packet heard by two antennas, and no antenna that stayed silent through a few. [alive]: antennas
     * reporting at all (a board that's unplugged isn't a silent antenna); null for all. [floorDbm]: about the
     * weakest signal an antenna still hears.
     */
    fun estimate(packets: List<Packet>, alive: BooleanArray? = null, floorDbm: Float = FLOOR_DBM): Estimate? {
        val n = size
        if (n < 2) return null
        val use = packets.filter { it.levels.size == n && it.heard > 0 }.takeLast(MAX_PACKETS)
        if (use.isEmpty()) return null
        val count = IntArray(n)
        val sum = DoubleArray(n)
        for (p in use) for (i in 0 until n) p.levels[i]?.let { count[i]++; sum[i] += it }
        val multi = use.filter { it.heard >= 2 }
        val silent = (0 until n).filter { count[it] == 0 && (alive == null || alive.getOrElse(it) { true }) }.toIntArray()
        val silence = use.size >= MIN_SILENT_PACKETS && silent.isNotEmpty()
        if (multi.isEmpty() && !silence) return null

        // Each packet's heard antennas and its mean level: the part that cancels out.
        val heard = use.map { p -> (0 until n).filter { p.levels[it] != null }.toIntArray() }
        val multiIdx = use.indices.filter { use[it].heard >= 2 }
        val mean = DoubleArray(use.size) { k -> heard[k].sumOf { use[k].levels[it]!!.toDouble() } / heard[k].size }
        // A bearing from the array's front now is that less the turn from the array's front then.
        val shift = IntArray(use.size) { k -> Math.round(use[k].turn / STEP_DEG) }
        fun shapesAt(q: Int, s: Int) = shapes[Math.floorMod(s - shift[q], steps)]
        val mx = DoubleArray(use.size)
        var syy = 0.0
        for (k in multiIdx) for (i in heard[k]) { val y = use[k].levels[i]!! - mean[k]; syy += y * y }
        val dof = multiIdx.sumOf { heard[it].size - 1 } - 1
        // Fading averages out over packets, each antenna's own reflections and calibration don't.
        val k = SIGMA_FADE_DB * SIGMA_FADE_DB / (SIGMA_FADE_DB * SIGMA_FADE_DB + max(1, multiIdx.size) * SIGMA_STATIC_DB * SIGMA_STATIC_DB)
        val c0 = CONTRAST_PRIOR * pattern.frontBackDb
        val wPrior = 1.0 / (CONTRAST_SPREAD * pattern.frontBackDb).let { it * it }
        val cMax = CONTRAST_MAX * pattern.frontBackDb

        val logp = DoubleArray(steps)
        val contrast = DoubleArray(steps)
        val resid = DoubleArray(steps)
        fun run(sig2: Double) {
            for (s in 0 until steps) {
                // Each packet's mean beam shape over the antennas that heard it, from this bearing.
                for (q in use.indices) {
                    val x = shapesAt(q, s)
                    var m = 0.0
                    for (i in heard[q]) m += x[i]
                    mx[q] = m / heard[q].size
                }
                var syz = 0.0; var szz = 0.0
                for (q in multiIdx) {
                    val x = shapesAt(q, s)
                    for (i in heard[q]) { val z = x[i] - mx[q]; syz += (use[q].levels[i]!! - mean[q]) * z; szz += z * z }
                }
                val c = ((-k * syz / sig2 + c0 * wPrior) / (k * szz / sig2 + wPrior)).coerceIn(0.0, cMax)
                val r = max(0.0, syy + 2 * c * syz + c * c * szz)
                var lp = -k * r / (2 * sig2) - (c - c0) * (c - c0) * wPrior / 2
                if (silence) {
                    // Would a silent antenna have heard the strongest of the packets, from this bearing (each packet
                    // with the array the way it faced then)?
                    for (j in silent) {
                        var top = Double.NEGATIVE_INFINITY
                        for (q in use.indices) top = max(top, mean[q] + c * mx[q] - c * shapesAt(q, s)[j])
                        val over = top - (floorDbm + MISS_MARGIN_DB)
                        if (over > 0) { val o = min(over, MISS_CAP_DB); lp -= SILENT_WEIGHT * o * o / (2 * sig2) }
                    }
                }
                logp[s] = lp; contrast[s] = c; resid[s] = r
            }
        }
        var sig2 = SIGMA_FADE_DB * SIGMA_FADE_DB
        run(sig2)
        var best = logp.indices.maxBy { logp[it] }
        // Levels that fit worse than fading and reflections explain (a reflection stronger than the direct path,
        // an antenna knocked askew): widen the spread rather than claim a sharp bearing.
        val expect = SIGMA_FADE_DB * SIGMA_FADE_DB + SIGMA_STATIC_DB * SIGMA_STATIC_DB
        if (dof > 0 && resid[best] / dof > MISFIT * expect) {
            sig2 *= min(MAX_INFLATE, resid[best] / dof / expect)
            run(sig2)
            best = logp.indices.maxBy { logp[it] }
        }
        val m = logp[best]
        // A flat top (one antenna heard it, the rest silent: anywhere in its beam fits) gives its middle; a peak,
        // the top of a parabola through the best step and its neighbours.
        var lo = 0
        while (lo < steps / 2 && logp[(best - lo - 1 + steps) % steps] >= m - FLAT) lo++
        var hi = 0
        while (hi < steps / 2 && logp[(best + hi + 1) % steps] >= m - FLAT) hi++
        val off = if (lo + hi > 0) (hi - lo) / 2.0 else {
            val a = logp[(best - 1 + steps) % steps]; val b = logp[(best + 1) % steps]
            val den = a - 2 * m + b
            if (den < 0) (0.5 * (a - b) / den).coerceIn(-0.5, 0.5) else 0.0
        }
        val bearing = HeadingFusion.norm(((best + off) * STEP_DEG).toFloat())
        // How spread out the fit is over all bearings (a second likely bearing widens it).
        var sx = 0.0; var sy = 0.0; var w = 0.0
        for (s in 0 until steps) {
            val e = exp(logp[s] - m)
            val t = Math.toRadians((s * STEP_DEG).toDouble())
            sx += e * cos(t); sy += e * sin(t); w += e
        }
        val r = (hypot(sx, sy) / w).coerceIn(0.0, 1.0)
        val spread = if (r <= 1e-9) 180.0 else min(180.0, Math.toDegrees(sqrt(max(0.0, -2 * ln(r)))))
        val confidence = ((MAX_SPREAD_DEG - spread) / (MAX_SPREAD_DEG - MIN_SPREAD_DEG)).coerceIn(0.0, 1.0)
        return Estimate(bearing, spread.toFloat(), confidence.toFloat(), contrast[best].toFloat(), use.size,
            count.count { it > 0 }, (0 until n).map { i -> if (count[i] > 0) (sum[i] / count[i]).toFloat() else null })
    }

    companion object {
        const val STEP_DEG = 2
        /** Weaker than this an antenna often misses a packet (dBm). */
        const val FLOOR_DBM = -94f

        /**
         * [FLOOR_DBM] with an amplifier of [gainDb] between every antenna and its board. Readings arrive [gainDb]
         * stronger, but the amplifier's own noise comes along, so the weakest packet a board still decodes is only
         * about 4 dB weaker at the antenna than before (Friis: the board's noise figure behind the 1 dB pigtail it
         * had, against an amplifier right at the antenna, 0.3 dB ahead of it and 0.7 dB behind). The floor, as the
         * board reports levels, rises by the gain less that.
         */
        fun floorWithAmp(gainDb: Float): Float {
            if (gainDb <= 0f) return FLOOR_DBM
            fun lin(db: Double) = Math.pow(10.0, db / 10)
            val f = lin(AMP_LOSS_IN_DB) * (lin(AMP_NF_DB) + (lin(AMP_LOSS_OUT_DB) * lin(BOARD_NF_DB) - 1) / lin(gainDb.toDouble()))
            val gained = PIGTAIL_DB + BOARD_NF_DB - 10 * Math.log10(f)
            return (FLOOR_DBM + gainDb - gained).toFloat()
        }
        private const val BOARD_NF_DB = 5.75
        private const val PIGTAIL_DB = 1.0
        private const val AMP_NF_DB = 1.5
        private const val AMP_LOSS_IN_DB = 0.3
        private const val AMP_LOSS_OUT_DB = 0.7
        const val MAX_PACKETS = 60
        /** Packet-to-packet fading at each antenna, and what stays put (its reflections, its calibration), dB. */
        const val SIGMA_FADE_DB = 3.0
        const val SIGMA_STATIC_DB = 2.7
        /** The contrast a beam usually keeps outside (reflections fill its back in), and how far it may stray, of its front-to-back. */
        private const val CONTRAST_PRIOR = 0.75
        private const val CONTRAST_SPREAD = 0.35
        private const val CONTRAST_MAX = 1.5
        /** A silent antenna counts against a bearing once it should have heard it this far above the floor, up to [MISS_CAP_DB]. */
        private const val MISS_MARGIN_DB = 3.0
        private const val MISS_CAP_DB = 12.0
        private const val SILENT_WEIGHT = 1.0
        /** Silence means something after this many of its packets. */
        const val MIN_SILENT_PACKETS = 3
        /** Bearings this close to the best (log-likelihood) count as one flat top. */
        private const val FLAT = 0.02
        private const val MISFIT = 1.5
        private const val MAX_INFLATE = 4.0
        /** Spread for full confidence, and for none. */
        const val MIN_SPREAD_DEG = 8.0
        const val MAX_SPREAD_DEG = 60.0

        /**
         * Calibration from one slow turn of the array: every antenna faced every nearby transmitter once, so each
         * should have heard each one equally strongly at best. [maxima]: per transmitter, each antenna's strongest
         * level and how many times it heard it. Per antenna the dB to add (they sum to zero), from the median over
         * transmitters every antenna heard [MIN_CAL_HITS] times; null with fewer than [MIN_CAL_SOURCES] of those.
         */
        fun calibrate(maxima: Collection<Array<Pair<Int, Int>?>>, antennas: Int): FloatArray? {
            val diffs = Array(antennas) { ArrayList<Double>() }
            var sources = 0
            for (m in maxima) {
                if (m.size != antennas || m.any { it == null || it.second < MIN_CAL_HITS }) continue
                val avg = m.sumOf { it!!.first.toDouble() } / antennas
                for (i in 0 until antennas) diffs[i] += m[i]!!.first - avg
                sources++
            }
            if (sources < MIN_CAL_SOURCES) return null
            val off = DoubleArray(antennas) { i -> -median(diffs[i]) }
            val centre = off.average()
            return FloatArray(antennas) { ((off[it] - centre) * 10).let { v -> kotlin.math.round(v) / 10 }.toFloat() }
        }
        const val MIN_CAL_HITS = 3
        const val MIN_CAL_SOURCES = 4

        private fun median(v: List<Double>): Double {
            val s = v.sorted()
            return if (s.size % 2 == 1) s[s.size / 2] else (s[s.size / 2 - 1] + s[s.size / 2]) / 2
        }

        /** "front", "front-right", "right"... for a bearing relative to the array's front. */
        fun side(bearing: Float): String = SIDES[((HeadingFusion.norm(bearing) + 22.5f) / 45f).toInt() % 8]
        private val SIDES = arrayOf("front", "front-right", "right", "back-right", "back", "back-left", "left", "front-left")
    }
}
