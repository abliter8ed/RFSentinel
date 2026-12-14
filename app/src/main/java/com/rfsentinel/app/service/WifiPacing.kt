package com.rfsentinel.app.service

/**
 * How often the phone's own WiFi scan is asked for (pure, unit-tested). Android only lets an app ask for whole scans
 * (a few seconds each, results handed over at the end), never listen, so the fastest is back to back: the next scan
 * as soon as the last one's results are in. That needs "Wi-Fi scan throttling" off in Developer options; with it on,
 * Android allows about one scan per 30 s.
 */
object WifiPacing {
    /** Throttled, Android allows 4 scans in 2 minutes. */
    const val THROTTLED_MS = 30_000L
    /** A scan's length before one's been timed (a few seconds on most phones). */
    const val SWEEP_GUESS_MS = 4_000L
    /** A scan whose results haven't come by now is taken as lost, and asked for again. */
    const val SWEEP_TIMEOUT_MS = 15_000L
    /** Between back-to-back scans: a moment for the phone's own WiFi connection. */
    const val GAP_MS = 250L
    /** After a scan Android refused or that failed. */
    const val RETRY_MS = 2_000L
    private const val MIN_SWEEP_MS = 1_000L

    /** Back to back: the interval set to 0 and Android not throttling. */
    fun backToBack(intervalMs: Long, throttled: Boolean) = intervalMs <= 0L && !throttled

    /** The wait between scan requests otherwise: the interval, or Android's 30 s when it's 0 but throttled. */
    fun waitMs(intervalMs: Long) = if (intervalMs > 0L) intervalMs else THROTTLED_MS

    /** The scan length, smoothed, after one that took [tookMs] (the radar line turns once per scan). */
    fun sweep(sweepMs: Long, tookMs: Long) = ((sweepMs * 3 + tookMs) / 4).coerceIn(MIN_SWEEP_MS, SWEEP_TIMEOUT_MS)

    /** The interval as typed, in seconds: under 5 is back to back (0). */
    fun fromSeconds(sec: Long) = if (sec < 5) 0L else sec * 1000L

    /** After a failed scan: soon, unless Android has refused [refused] requests in a row (WiFi scanning off). */
    fun retryMs(refused: Int) = if (refused >= 3) THROTTLED_MS else RETRY_MS
}
