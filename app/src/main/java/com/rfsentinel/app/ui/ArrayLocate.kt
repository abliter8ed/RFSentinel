package com.rfsentinel.app.ui

import android.content.Context
import com.rfsentinel.app.detect.Advert
import com.rfsentinel.app.detect.DeviceIntel
import com.rfsentinel.app.esp.DfSector
import com.rfsentinel.app.service.ArrayReadings
import com.rfsentinel.app.service.DeviceRegistry
import com.rfsentinel.app.service.ScanForegroundService
import com.rfsentinel.app.util.Prefs
import kotlin.math.abs
import kotlin.math.hypot
import kotlin.math.roundToInt

/**
 * Locate's direction from an antenna array (Settings > Alerts > Locate direction > Antenna array): directional
 * antennas fixed pointing different ways, so nothing turns. The packets two antennas or more heard give the
 * device's side at once ([ArrayDf]); with the way the array's front faces (the phone fixed to it, or the car's GPS
 * course) that is a compass bearing, and lines from along the way cross on the radar ([RadarTrack]), placing it.
 * A device that sends little (a Bluetooth tag, once every 2 s) is followed over a longer stretch, as long as the
 * array stays about where it was; the way it faced at each packet goes with it, so turning meanwhile costs nothing.
 * Main thread.
 */
internal class ArrayLocate(context: Context, private val mac: String) {

    /** The array as set up, null with fewer than two antennas placed. */
    val layout: ArrayReadings.Layout?
    val df: ArrayDf?
    val front: Prefs.ArrayFront = Prefs.arrayFront(context)
    /** Every placed antenna has a calibration. */
    val calibrated: Boolean
    private val fusion = HeadingFusion()
    private var fixAt = 0L
    private var at = 0L
    /** The newest estimate (relative to the array's front), when it came, and the bearing shown (smoothed a little). */
    var estimate: ArrayDf.Estimate? = null
        private set
    var estimatedAt = 0L
        private set
    var shown: Float? = null
        private set
    /** The way the array's front faces (compass degrees), null while that isn't known. */
    var facing: Float? = null
        private set
    private var lineAt = 0L
    private var linePos: Motion.Pos? = null
    private var buzzed = false
    /** The way the array faced and where it was, every tick of the last [LONG_WINDOW_MS] and a bit. */
    private class Moment(val time: Long, val facing: Float?, val pos: Motion.Pos?)
    private val moments = ArrayDeque<Moment>()
    /** The packets the newest estimate went by span this long (ms). */
    private var span = 0L
    /** The way the array faced at the newest estimate. */
    private var previousFacing: Float? = null

    init {
        val antennas = Prefs.arrayAntennas(context)
        val offsets = Prefs.arrayOffsets(context)
        layout = antennas.takeIf { it.size >= 2 }?.let { a ->
            ArrayReadings.Layout(a.map { it.first }, FloatArray(a.size) { a[it].second }, FloatArray(a.size) { offsets[a[it].first] ?: 0f })
        }
        calibrated = antennas.isNotEmpty() && antennas.all { offsets.containsKey(it.first) }
        ArrayReadings.ampDb = Prefs.arrayAmp(context).gainDb
        df = layout?.let { ArrayDf(it.azimuths, pattern(Prefs.arrayBeam(context))) }
        follow(listOf(mac))
    }

    /** Follows the device under [macs] (it changed its address): the boards and the adapter are told. */
    fun follow(macs: List<String>) {
        val a = macs.firstNotNullOfOrNull { DeviceRegistry.lastHeard(it)?.second }
        val ble = a?.let { it.source == Advert.Source.BLE }
        val freq = a?.wifi?.frequencyMhz ?: 0
        val ch = DfSector.channel(freq).takeIf { it > 0 } ?: (if (freq in 5925..7125) freq else 0)
        ArrayReadings.locate(layout, macs, ble, ch)
    }

    fun stop() = ArrayReadings.stop()

    /**
     * Twenty times a second ([compass]: the phone's compass degrees, null without one); a new estimate four times a
     * second. True when it has just become sure, for a buzz.
     */
    fun tick(now: Long, compass: Float?): Boolean {
        val f0 = facing(now, compass)
        facing = f0
        val here = Motion.position
        moments.addLast(Moment(now, f0, here))
        while (moments.isNotEmpty() && now - moments.first().time > LONG_WINDOW_MS + MOMENT_SLACK_MS) moments.removeFirst()
        val d = df ?: return false
        if (now - at < ESTIMATE_MS) return false
        at = now
        val used = window(now, here, f0)
        val e = d.estimate(used, ArrayReadings.alive(now), ArrayDf.floorWithAmp(ArrayReadings.ampDb))
        if (e == null) {
            if (now - estimatedAt > STALE_MS) { estimate = null; shown = null }
            return false
        }
        // The estimate is from the array's front as it faces now: a turn since the last one turns what's shown with it.
        val turnedSince = previousFacing?.let { p -> f0?.let { HeadingFusion.diff(it, p) } } ?: 0f
        previousFacing = f0
        estimate = e; estimatedAt = now
        span = used.firstOrNull()?.let { now - it.time } ?: 0L
        shown = shown?.let { HeadingFusion.norm(it - turnedSince) }
            ?.let { HeadingFusion.norm(it + SMOOTHING * HeadingFusion.diff(e.bearing, it)) } ?: e.bearing
        val f = facing
        if (f != null && e.confidence >= LINE_CONFIDENCE) {
            // A line now and then, and whenever you've moved on: lines from along the way cross where it is. Each
            // from packets the last one didn't have (a slow tag's estimate goes by several seconds of them).
            val pos = Motion.position
            val moved = pos != null && linePos.let { it == null || hypot(pos.x - it.x, pos.y - it.y) >= LINE_MOVE_M }
            if (moved || now - lineAt >= maxOf(LINE_MS, span)) {
                RadarTrack.line(mac, HeadingFusion.norm(f + e.bearing), e.confidence, now,
                    e.spreadDeg.toDouble().coerceIn(MIN_SIGMA_DEG, RadarTrack.SIGMA_DEG))
                lineAt = now; linePos = pos
            }
            // The antenna hearing it best, the way it points: the radar's signal model (how far) too.
            val best = e.levels.indices.filter { e.levels[it] != null }.maxByOrNull { e.levels[it]!! }
            val advert = DeviceRegistry.lastHeard(mac)?.second
            if (best != null && advert != null)
                RadarTrack.reading(mac, now, HeadingFusion.norm(f + d.azimuths[best]), advert,
                    ArrayReadings.withoutAmp(e.levels[best]!!.roundToInt()), d.pattern)
        }
        val sure = e.confidence >= SURE
        val buzz = sure && !buzzed
        if (sure) buzzed = true else if (e.confidence < SURE / 2) buzzed = false
        return buzz
    }

    /**
     * The packets to go by ([pick]), each with how far the array faced from the way it faces now ([facingNow]) when
     * it was heard, where that's known.
     */
    private fun window(now: Long, here: Motion.Pos?, facingNow: Float?): List<ArrayDf.Packet> {
        val all = ArrayReadings.recent(now, LONG_WINDOW_MS)
        if (all.isEmpty()) return all
        val list = moments.toList()
        var m = 0
        fun at(t: Long): Moment? {
            // Packets and moments both run oldest first (near enough): walk along.
            while (m > 0 && list[m].time > t) m--
            while (m + 1 < list.size && list[m + 1].time <= t) m++
            val a = list.getOrNull(m) ?: return null
            val b = list.getOrNull(m + 1)
            return if (b != null && b.time - t < t - a.time) b else a
        }
        var far: Long? = null
        val turned = all.map { p ->
            val then = at(p.time)
            val pos = then?.pos
            if (here != null && pos != null && hypot(here.x - pos.x, here.y - pos.y) > MAX_MOVE_M) far = maxOf(far ?: p.time, p.time)
            val f = then?.facing
            if (facingNow != null && f != null) p.turned(HeadingFusion.diff(f, facingNow)) else p
        }
        val cut = far
        return pick(turned, now) { t -> cut != null && t <= cut }
    }

    /** The newest estimate, if it isn't old. */
    fun current(now: Long): ArrayDf.Estimate? = estimate?.takeIf { now - estimatedAt <= STALE_MS }

    /** Compass degrees to the device for the radar: the array's, else where the radar placed it; null if neither. */
    fun bearing(now: Long): Float? {
        val e = current(now)?.takeIf { it.confidence >= RADAR_CONFIDENCE }
        val f = facing
        if (e != null && f != null) return HeadingFusion.norm(f + (shown ?: e.bearing))
        return RadarTrack.place(mac, now)?.bearing
    }

    /** The live read card's line. */
    fun text(now: Long): String {
        val l = layout ?: return "Antenna array not set up: Settings > Alerts > Locate direction"
        val alive = ArrayReadings.alive(now).count { it }
        if (alive == 0) return "Antenna array: no antenna reporting (boards plugged in? scan on?)"
        val e = current(now) ?: return "Antenna array: listening for it on two antennas ($alive of ${l.size} reporting)"
        val rel = shown ?: e.bearing
        val compass = facing?.let { " · " + Sweep.compassPoint(HeadingFusion.norm(it + rel)) }.orEmpty()
        val far = RadarTrack.place(mac, now)?.let { " · ~" + DeviceIntel.formatDistance(it.distanceM.toDouble()) }.orEmpty()
        return "${relative(rel)}$compass$far · ${(e.confidence * 100).toInt()}% sure"
    }

    private fun facing(now: Long, compass: Float?): Float? = when (front) {
        Prefs.ArrayFront.PHONE -> compass
        Prefs.ArrayFront.VEHICLE -> {
            fusion.compass(compass)
            ScanForegroundService.lastFix?.let { f ->
                if (f.time != fixAt) { fixAt = f.time; fusion.fix(now, f.bearing.takeIf { f.hasBearing() }, f.speed) }
            }
            // Without a compass the GPS course alone, while moving; with one, once the course has set it right.
            if (compass == null) fusion.heading(now) else fusion.heading(now).takeIf { fusion.gpsSet(now) }
        }
        Prefs.ArrayFront.NONE -> null
    }

    companion object {
        /** A fresh direction ten times a second (each packet is used the moment every antenna has reported it). */
        private const val ESTIMATE_MS = 100L
        /** Packets this recent go into an estimate. */
        const val WINDOW_MS = 3_000L
        /** ...or, with fewer than [ENOUGH_PACKETS] in that heard by two antennas (a tag sends one every 2 s), this recent. */
        const val LONG_WINDOW_MS = 10_000L
        const val ENOUGH_PACKETS = 6
        /** Packets from farther back than where you were this far away stay out (the device's direction has changed). */
        const val MAX_MOVE_M = 20.0
        private const val MOMENT_SLACK_MS = 1_000L

        /**
         * The packets an estimate goes by, from [all] (oldest first, the last [LONG_WINDOW_MS]): the last [WINDOW_MS]
         * if [ENOUGH_PACKETS] of those were heard by two antennas, else all of them not from before [movedSince].
         */
        fun pick(all: List<ArrayDf.Packet>, now: Long, movedSince: (Long) -> Boolean): List<ArrayDf.Packet> {
            val short = all.filter { now - it.time <= WINDOW_MS }
            if (short.count { it.heard >= 2 } >= ENOUGH_PACKETS) return short
            return all.filter { now - it.time <= LONG_WINDOW_MS && !movedSince(it.time) }
        }
        /** An estimate this old is gone (the device went quiet). */
        const val STALE_MS = 6_000L
        /** How far the shown direction moves toward each new estimate: settles a little faster than 0.5 four times a second did. */
        private const val SMOOTHING = 0.3f
        /** Sure enough to draw a radar line, to point the radar, and to buzz. */
        private const val LINE_CONFIDENCE = 0.5f
        private const val RADAR_CONFIDENCE = 0.3f
        private const val SURE = 0.6f
        private const val LINE_MS = 3_000L
        private const val LINE_MOVE_M = 10.0
        private const val MIN_SIGMA_DEG = 6.0

        fun pattern(beam: Prefs.ArrayBeam): Sweep.Pattern = when (beam) {
            Prefs.ArrayBeam.PCB_YAGI -> Sweep.Pattern.PCB_YAGI
            Prefs.ArrayBeam.WIDE -> Sweep.Pattern.WIDE
            Prefs.ArrayBeam.PANEL -> Sweep.Pattern.PANEL
            Prefs.ArrayBeam.YAGI -> Sweep.Pattern.YAGI
        }

        /** "Front-right, 40° right" for a bearing from the array's front. */
        fun relative(rel: Float): String {
            val t = Sweep.turn(0f, rel)
            val side = ArrayDf.side(rel).replaceFirstChar { it.uppercase() }
            return when {
                abs(t) <= 10 -> "Ahead of the array"
                abs(t) >= 170 -> "Behind the array"
                t > 0 -> "$side, $t° right"
                else -> "$side, ${-t}° left"
            }
        }

        /** Where an antenna points, in words: "Front", "Back-left", or between those "Front-right, 30°". */
        fun position(azimuth: Float): String {
            val a = HeadingFusion.norm(azimuth)
            val name = ArrayDf.side(a).replaceFirstChar { it.uppercase() }
            val deg = a.roundToInt() % 360
            return if (deg % 45 == 0) name else "$name, $deg°"
        }
    }
}
