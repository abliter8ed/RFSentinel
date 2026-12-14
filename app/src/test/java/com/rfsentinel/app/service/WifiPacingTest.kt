package com.rfsentinel.app.service

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class WifiPacingTest {

    @Test
    fun zeroScansBackToBackOnlyWithThrottlingOff() {
        assertTrue(WifiPacing.backToBack(0L, throttled = false))
        assertFalse("Android would refuse most of them", WifiPacing.backToBack(0L, throttled = true))
        assertFalse(WifiPacing.backToBack(5_000L, throttled = false))
        // Throttled, 0 waits Android's 30 s; a set interval is kept as it is.
        assertEquals(30_000L, WifiPacing.waitMs(0L))
        assertEquals(5_000L, WifiPacing.waitMs(5_000L))
    }

    @Test
    fun underFiveSecondsTypedMeansBackToBack() {
        assertEquals(0L, WifiPacing.fromSeconds(0))
        assertEquals(0L, WifiPacing.fromSeconds(3))
        assertEquals(5_000L, WifiPacing.fromSeconds(5))
        assertEquals(30_000L, WifiPacing.fromSeconds(30))
    }

    @Test
    fun aRefusedScanIsRetriedSoonUnlessAndroidKeepsRefusing() {
        assertEquals(WifiPacing.RETRY_MS, WifiPacing.retryMs(0))
        assertEquals(WifiPacing.RETRY_MS, WifiPacing.retryMs(2))
        assertEquals(WifiPacing.THROTTLED_MS, WifiPacing.retryMs(3))
    }

    @Test
    fun theScanLengthSettlesOnWhatThePhoneTakes() {
        var sweep = WifiPacing.SWEEP_GUESS_MS
        repeat(20) { sweep = WifiPacing.sweep(sweep, 3_000L) }
        assertTrue("got $sweep", sweep in 2_990L..3_010L)
        // A lost scan's wait can't stretch it past the time-out, nor a instant one below a second.
        assertEquals(WifiPacing.SWEEP_TIMEOUT_MS, WifiPacing.sweep(WifiPacing.SWEEP_TIMEOUT_MS, 60_000L))
        assertEquals(1_000L, WifiPacing.sweep(1_000L, 0L))
    }
}
