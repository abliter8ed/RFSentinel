package com.rfsentinel.app.service

import com.rfsentinel.app.ui.ArrayDf
import com.rfsentinel.app.ui.ArrayPackets
import java.util.concurrent.ConcurrentHashMap

/**
 * The antenna array's readings, for direction finding without turning ([ArrayDf]): which antennas are reporting,
 * and the located device's packets as each antenna heard them. An antenna is either an ESP32 board on its own
 * directional antenna ("esp:<board id>": the RFS-DF sector firmware reports every packet; other ESP32 firmware
 * works roughly, by its per-device reports) or one antenna (chain) of the USB WiFi adapter ("chain:A".."chain:D").
 * Calibration (one slow turn of the array) is collected here too. Any thread.
 */
object ArrayReadings {

    /** The array as set up: its antennas in order, where each points (degrees from its front) and the dB added to each. */
    class Layout(val keys: List<String>, val azimuths: FloatArray, val offsets: FloatArray) {
        val size get() = keys.size
    }

    /** An antenna heard from lately, for the setup screen: its strongest reading of anything in the last few seconds. */
    class Live(val key: String, val lastHeard: Long, val strongest: Int?, val perSecond: Int)

    /**
     * What the ESP32 sector boards should listen for: the located device's addresses ([all]: every device, while
     * calibrating), Bluetooth or WiFi (null: both), and the WiFi channel to stay on (0: hop). [version] changes with it.
     */
    data class Target(val macs: List<String>, val ble: Boolean?, val channel: Int, val all: Boolean, val version: Int)

    @Volatile var target = Target(emptyList(), null, 0, false, 0)
        private set

    /**
     * The amplifier (LNA) gain in front of every antenna's board, dB ([com.rfsentinel.app.util.Prefs.ArrayAmp]):
     * readings arrive this much stronger. Taken back off wherever a level stands for distance (the device list, the
     * radar); the direction finder keeps the raw levels and moves its floor instead ([ArrayDf.floorWithAmp]).
     */
    @Volatile var ampDb = 0f

    /** A board's reading as it would be without the amplifier: what distances go by. */
    fun withoutAmp(rssi: Int): Int = if (ampDb > 0f) rssi - Math.round(ampDb) else rssi

    private class Stats { @Volatile var last = 0L; @Volatile var strongest = -127; @Volatile var strongestAt = 0L
        @Volatile var count = 0; @Volatile var countFrom = 0L; @Volatile var rate = 0 }
    private val stats = ConcurrentHashMap<String, Stats>()

    private val lock = Any()
    @Volatile private var layout: Layout? = null
    @Volatile private var watched: Set<String> = emptySet()
    @Volatile private var watchedBytes: Array<ByteArray> = emptyArray()
    private var grouper: ArrayPackets? = null
    private val packets = ArrayDeque<ArrayDf.Packet>()
    /** Each ESP32 board's clock against the phone's (smallest delay seen), for matching adverts by time. */
    private val boardClock = HashMap<String, Long>()
    private val boardClockAt = HashMap<String, Long>()

    @Volatile var calibrating = false
        private set
    /** While calibrating: per device, per antenna key, the strongest level and how often it was heard. */
    private val cal = HashMap<String, HashMap<String, IntArray>>()

    /** Strongest aggregate per device lately, across the sector boards (so the device list isn't jumpy). */
    private val merged = ConcurrentHashMap<String, LongArray>()

    // ---- set up by Locate ----

    /**
     * Locate follows [macs] with [l] (null: no array): its packets are gathered from now on. [ble]: a Bluetooth
     * device (false WiFi, null unknown); [channel]: its WiFi channel (0 unknown), so the boards and the USB WiFi
     * adapter's chains can stay on it.
     */
    fun locate(l: Layout?, macs: Collection<String>, ble: Boolean?, channel: Int) {
        val w = if (l == null) emptySet() else macs.map { it.uppercase() }.toSet()
        synchronized(lock) {
            val same = w == watched && l === layout
            layout = l
            watched = w
            watchedBytes = w.mapNotNull { macBytes(it) }.toTypedArray()
            if (!same) { grouper = l?.let { ArrayPackets(it.size) }; packets.clear() }
            retarget(ble, if (l == null) 0 else channel)
        }
        com.rfsentinel.app.usb.AntennaCheck.locateChannel = if (l != null && l.keys.any { it.startsWith(CHAIN) } && ble != true) channel else 0
    }

    fun stop() = locate(null, emptyList(), null, 0)

    private fun retarget(ble: Boolean?, channel: Int) {
        val t = target
        val macs = watched.toList().sorted()
        if (t.macs != macs || t.ble != ble || t.channel != channel || t.all != calibrating)
            target = Target(macs, ble, channel, calibrating, t.version + 1)
    }

    /** The located device's packets of the last [windowMs], calibrated, in the layout's order, oldest first. */
    fun recent(now: Long, windowMs: Long): List<ArrayDf.Packet> {
        synchronized(lock) {
            val l = layout ?: return emptyList()
            grouper?.take(now, alive(now))?.forEach { p ->
                packets.addLast(ArrayDf.Packet(p.time, Array(l.size) { i -> p.levels.getOrNull(i)?.plus(l.offsets.getOrElse(i) { 0f }) }))
            }
            while (packets.isNotEmpty() && (now - packets.first().time > KEEP_MS || packets.size > MAX_PACKETS)) packets.removeFirst()
            return packets.filter { now - it.time <= windowMs }
        }
    }

    /** Which of the layout's antennas reported anything lately: one unplugged isn't a silent antenna. */
    fun alive(now: Long): BooleanArray {
        val l = layout ?: return BooleanArray(0)
        return BooleanArray(l.size) { i -> stats[l.keys[i]]?.let { now - it.last <= ALIVE_MS } == true }
    }

    // ---- from the radios ----

    /**
     * An ESP32 sector board ([board]: its id) heard [mac] at [rssi]: one packet ([kind] FRAME or ADVERT, [seq] the
     * WiFi frame's sequence number) or one of its per-device reports ([ArrayPackets.Kind.REPORT]). [boardMs]: the
     * board's own clock when it heard it (lines can reach the phone in bursts), null if it doesn't say.
     */
    fun board(board: String, mac: String, rssi: Int, kind: ArrayPackets.Kind, seq: Int, boardMs: Long?, now: Long) {
        val key = ESP + board
        heard(key, rssi, now)
        val m = mac.uppercase()
        if (calibrating) calibrate(m, key, rssi)
        if (m !in watched) return
        synchronized(lock) {
            val l = layout ?: return
            val i = l.keys.indexOf(key)
            if (i < 0) return
            grouper?.add(i, if (boardMs != null && kind != ArrayPackets.Kind.REPORT) aligned(board, boardMs, now) else now,
                rssi.toFloat(), kind, seq)
        }
    }

    /** Per-device reports from an ESP32 board running other firmware ([board]: its USB serial number): a rough antenna. */
    fun reports(board: String, sightings: List<com.rfsentinel.app.esp.EspSighting>, now: Long) {
        for (s in sightings) board(board, s.mac, s.rssi, ArrayPackets.Kind.REPORT, -1, null, now)
    }

    /** A board said it's there (its heartbeat, a line about anything). */
    fun boardAlive(board: String, now: Long, rssi: Int? = null) = heard(ESP + board, rssi, now)

    /**
     * The USB WiFi adapter heard a frame sent by the address at [ta] in [b], with each chain's power (dBm, null where
     * it gives none). RX thread: cheap unless the sender is the located device or the array is calibrating.
     */
    fun chains(b: ByteArray, ta: Int, now: Long, a: Int?, bb: Int?, c: Int?, d: Int?) {
        if (a == null && bb == null && c == null && d == null) return
        val levels = intArrayOf(a ?: NONE, bb ?: NONE, c ?: NONE, d ?: NONE)
        for (k in 0 until 4) if (levels[k] != NONE) heard(CHAIN_KEYS[k], levels[k], now)
        val watching = watchedBytes
        val mine = watching.any { w -> ta + 6 <= b.size && (0 until 6).all { b[ta + it] == w[it] } }
        if (calibrating) {
            val m = (0 until 6).joinToString(":") { "%02X".format(b[ta + it].toInt() and 0xff) }
            for (k in 0 until 4) if (levels[k] != NONE) calibrate(m, CHAIN_KEYS[k], levels[k])
        }
        if (!mine) return
        synchronized(lock) {
            val l = layout ?: return
            val row = Array(l.size) { i -> CHAIN_KEYS.indexOf(l.keys[i]).takeIf { it >= 0 }?.let { levels[it] }?.takeIf { it != NONE }?.toFloat() }
            grouper?.whole(now, row)
        }
    }

    /**
     * A per-device report from a sector board: true when it should go on to the device list, which takes the
     * strongest board's of each quarter second (boards report each device four times a second) rather than every
     * board's in turn.
     */
    fun mergeAggregate(mac: String, rssi: Int, now: Long): Boolean {
        if (merged.size > MAX_MERGED) merged.entries.removeAll { now - it.value[1] > MERGE_MS }
        val e = merged.getOrPut(mac) { longArrayOf(Long.MIN_VALUE, 0L) }
        synchronized(e) {
            if (now - e[1] > MERGE_MS || rssi >= e[0]) { e[0] = rssi.toLong(); e[1] = now; return true }
            return false
        }
    }

    private fun heard(key: String, rssi: Int?, now: Long) {
        val s = stats.getOrPut(key) { Stats() }
        s.last = now
        if (rssi != null && (rssi >= s.strongest || now - s.strongestAt > STRONGEST_MS)) { s.strongest = rssi; s.strongestAt = now }
        if (now - s.countFrom >= 1_000L) { s.rate = if (now - s.countFrom < 2_000L) s.count else 0; s.count = 0; s.countFrom = now }
        s.count++
    }

    /** A board's clock moved to the phone's: the smallest delay seen, let slip a little so drift can't wedge it. */
    private fun aligned(board: String, boardMs: Long, now: Long): Long {
        val d = now - boardMs
        val was = boardClock[board]
        val at = boardClockAt[board] ?: now
        val relaxed = was?.plus((now - at) / CLOCK_RELAX_MS)
        val off = if (relaxed == null || d < relaxed) d else relaxed
        boardClock[board] = off; boardClockAt[board] = now
        return boardMs + off
    }

    // ---- the setup screen ----

    /** Every antenna heard from in the last minute, newest key order kept stable (ESP32 boards, then chains). */
    fun live(now: Long): List<Live> = stats.entries.filter { now - it.value.last <= LIVE_MS }
        .sortedWith(compareBy({ !it.key.startsWith(ESP) }, { it.key }))
        .map { (k, s) -> Live(k, s.last, s.strongest.takeIf { now - s.strongestAt <= STRONGEST_MS }, if (now - s.countFrom < 2_000L) s.rate else 0) }

    /** Starts collecting calibration: turn the array round once, slowly. ESP32 boards report every device meanwhile. */
    fun startCalibration() {
        synchronized(lock) { cal.clear(); calibrating = true; retarget(target.ble, target.channel) }
    }

    /** Devices heard so far, and how many every one of [keys] heard often enough to count. */
    fun calibrationProgress(keys: List<String>): Pair<Int, Int> {
        synchronized(lock) { return cal.size to cal.values.count { m -> keys.all { k -> (m[k]?.get(1) ?: 0) >= ArrayDf.MIN_CAL_HITS } } }
    }

    /** Ends the calibration: the dB to add per antenna in [keys]' order, or null if too little was heard. */
    fun finishCalibration(keys: List<String>): FloatArray? {
        synchronized(lock) {
            calibrating = false
            retarget(target.ble, target.channel)
            val maxima = cal.values.map { m -> Array(keys.size) { i -> m[keys[i]]?.let { it[0] to it[1] } } }
            cal.clear()
            return ArrayDf.calibrate(maxima, keys.size)
        }
    }

    fun cancelCalibration() { synchronized(lock) { calibrating = false; cal.clear(); retarget(target.ble, target.channel) } }

    private fun calibrate(mac: String, key: String, rssi: Int) {
        synchronized(lock) {
            if (!calibrating) return
            val m = cal[mac] ?: if (cal.size >= MAX_CAL_DEVICES) return else HashMap<String, IntArray>().also { cal[mac] = it }
            val v = m.getOrPut(key) { intArrayOf(rssi, 0) }
            if (rssi > v[0]) v[0] = rssi
            v[1]++
        }
    }

    private val blinks = ConcurrentHashMap.newKeySet<String>()

    /** Asks sector board [board] to blink its LED (the setup screen, to tell the boards apart). */
    fun blink(board: String) { blinks += board }

    /** For the board's reader: true once per [blink]. */
    fun takeBlink(board: String): Boolean = blinks.remove(board)

    /** Forgets everything (the scan stopped). */
    fun clear() {
        stop()
        synchronized(lock) { boardClock.clear(); boardClockAt.clear(); cal.clear(); calibrating = false }
        stats.clear(); merged.clear()
    }

    private fun macBytes(mac: String): ByteArray? = mac.split(':').takeIf { it.size == 6 }
        ?.map { it.toIntOrNull(16)?.toByte() ?: return null }?.toByteArray()

    const val ESP = "esp:"
    const val CHAIN = "chain:"
    val CHAIN_KEYS = listOf("chain:A", "chain:B", "chain:C", "chain:D")
    private const val NONE = Int.MIN_VALUE
    /** Without a word from an antenna this long, it's off (the sector firmware says hello every second). */
    const val ALIVE_MS = 4_000L
    private const val LIVE_MS = 60_000L
    private const val STRONGEST_MS = 3_000L
    private const val KEEP_MS = 30_000L
    private const val MAX_PACKETS = 400
    private const val MERGE_MS = 250L
    private const val MAX_MERGED = 5_000
    private const val MAX_CAL_DEVICES = 3_000
    /** A board's clock offset may grow by 1 ms per this (crystals drift; a lost low keeps it from sticking). */
    private const val CLOCK_RELAX_MS = 5_000L
}
