package com.rfsentinel.app.ui

/**
 * Puts the antenna array's reports of one device back together into packets ([ArrayDf.Packet]): one packet heard
 * by several antennas at once. The USB WiFi adapter hears a frame on all its antennas in one go ([whole]); ESP32
 * boards (one per antenna) each report it on their own, so a WiFi frame is matched by its sequence number
 * ([Kind.FRAME]), a Bluetooth advert by time (one advertising event goes out on three channels within a few
 * milliseconds, [Kind.ADVERT]), and a board that only reports a device every second or so by a window of
 * [REPORT_MS] ([Kind.REPORT]). A packet every live antenna has already reported goes out at once, without waiting
 * out its window. Times are the phone's clock. Not thread-safe. Pure (unit-tested).
 */
class ArrayPackets(private val size: Int) {

    enum class Kind { FRAME, ADVERT, REPORT }

    private class Open(val kind: Kind, val seq: Int, val start: Long, size: Int) {
        val levels = arrayOfNulls<Float>(size)
        var last = start
    }

    private val open = ArrayList<Open>()
    private val done = ArrayDeque<ArrayDf.Packet>()

    /** [antenna] heard the device at [rssi] at [time]; [seq]: the WiFi frame's sequence number, -1 if unknown. */
    fun add(antenna: Int, time: Long, rssi: Float, kind: Kind, seq: Int = -1) {
        if (antenna !in 0 until size) return
        close(time)
        val k = if (kind == Kind.FRAME && seq < 0) Kind.ADVERT else kind
        val g = when (k) {
            // A retry of the same frame lands in the same packet.
            Kind.FRAME -> open.firstOrNull { it.kind == Kind.FRAME && it.seq == seq }
            // The same antenna again: the device's next packet (a fast advertiser), not this one.
            else -> open.lastOrNull { it.kind == k && it.levels[antenna] == null && time - it.start <= window(k) }
        } ?: Open(k, seq, time, size).also { open += it }
        g.levels[antenna] = g.levels[antenna]?.let { maxOf(it, rssi) } ?: rssi
        g.last = maxOf(g.last, time)
    }

    /** A frame heard on every antenna at once (one adapter's chains), null where an antenna gave no reading. */
    fun whole(time: Long, levels: Array<Float?>) {
        if (levels.size == size && levels.any { it != null }) done.addLast(ArrayDf.Packet(time, levels.copyOf()))
    }

    /**
     * Packets whose window is over by [now], or that every antenna marked in [alive] has already reported, oldest
     * first; each comes out once.
     */
    fun take(now: Long, alive: BooleanArray? = null): List<ArrayDf.Packet> {
        close(now, alive)
        if (done.isEmpty()) return emptyList()
        return done.toList().sortedBy { it.time }.also { done.clear() }
    }

    fun clear() { open.clear(); done.clear() }

    private fun close(now: Long, alive: BooleanArray? = null) {
        val all = alive?.takeIf { a -> a.size == size && a.any { it } }
        val iter = open.iterator()
        while (iter.hasNext()) {
            val g = iter.next()
            val complete = all != null && (0 until size).all { !all[it] || g.levels[it] != null }
            if (complete || now - g.start > window(g.kind)) { done.addLast(ArrayDf.Packet(g.start, g.levels)); iter.remove() }
        }
        // A burst of frames that never closes (time standing still in a test): keep it bounded.
        while (open.size > MAX_OPEN) done.addLast(open.removeAt(0).let { g -> ArrayDf.Packet(g.start, g.levels) })
    }

    companion object {
        /** Boards hand a frame over within this of each other (USB serial, a busy board). */
        const val FRAME_MS = 250L
        const val ADVERT_MS = 30L
        const val REPORT_MS = 1_500L
        private const val MAX_OPEN = 64
        fun window(kind: Kind) = when (kind) { Kind.FRAME -> FRAME_MS; Kind.ADVERT -> ADVERT_MS; Kind.REPORT -> REPORT_MS }
    }
}
