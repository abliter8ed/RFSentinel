package com.rfsentinel.app.esp

import com.rfsentinel.app.service.ArrayReadings
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class DfSectorTest {

    @Test
    fun readsTheBoardsLines() {
        val hello = DfSector.parse("#RFSDF v=1 id=3485180a1b2c chip=ESP32-S3 fw=0.1 mode=scan ch=0\r") as DfSector.Hello
        assertEquals("3485180A1B2C", hello.id)
        assertEquals("ESP32-S3", hello.chip)
        assertEquals(0, hello.channel)
        assertTrue(DfSector.recognises("junk\n#RFSDF v=1 id=000000000001\n"))

        val p = DfSector.parse("P,w,aa:bb:cc:dd:ee:ff,-67,1234,6,987654") as DfSector.Packet
        assertEquals(DfSector.Packet(false, "AA:BB:CC:DD:EE:FF", -67, 1234, 6, 987654L), p)
        val b = DfSector.parse("P,b,11:22:33:44:55:66,-80,-1,0,5") as DfSector.Packet
        assertTrue(b.ble); assertEquals(-1, b.seq)

        val ap = (DfSector.parse("D,w,AA:BB:CC:DD:EE:01,-55,11,a,Cafe, upstairs") as DfSector.Device).sighting
        assertEquals("Cafe, upstairs", ap.name)
        assertEquals(2462, ap.frequencyMhz)
        assertTrue(!ap.client && !ap.ble)
        val probe = (DfSector.parse("D,w,AA:BB:CC:DD:EE:02,-75,1,c,HomeNet") as DfSector.Device).sighting
        assertTrue(probe.client); assertNull(probe.name); assertEquals(listOf("HomeNet"), probe.probedSsids)
        val tag = (DfSector.parse("D,b,AA:BB:CC:DD:EE:03,-81,004C,FD6F,") as DfSector.Device).sighting
        assertTrue(tag.ble); assertEquals(0x004C, tag.companyId); assertEquals(0xFD6F, tag.serviceUuid16); assertNull(tag.name)
        val bare = (DfSector.parse("D,b,AA:BB:CC:DD:EE:04,-90,-,-,Axon Body 4") as DfSector.Device).sighting
        assertNull(bare.companyId); assertEquals("Axon Body 4", bare.name)
    }

    @Test
    fun garbledLinesAreIgnored() {
        for (l in listOf("", "P,w,AA:BB,-60,1,6,1", "P,x,AA:BB:CC:DD:EE:FF,-60,1,6,1", "P,w,AA:BB:CC:DD:EE:FF,loud,1,6,1",
                "P,w,AA:BB:CC:DD:EE:FF,-60,1,6", "D,w,AA:BB:CC:DD:EE:FF,-60", "#RFSDF v=1", "#RFSDF id=xyz", "OK TARGET",
                "{\"event\":\"detection\"}")) assertNull(l, DfSector.parse(l))
    }

    @Test
    fun tellsTheBoardWhatToFollow() {
        fun t(macs: List<String>, ble: Boolean?, ch: Int, all: Boolean = false) = ArrayReadings.Target(macs, ble, ch, all, 1)
        assertEquals(listOf("TARGET -", "MODE scan", "CH 0"), DfSector.commands(t(emptyList(), null, 0)))
        assertEquals(listOf("TARGET *", "MODE scan", "CH 0"), DfSector.commands(t(listOf("AA:BB:CC:DD:EE:FF"), true, 0, all = true)))
        assertEquals(listOf("TARGET AA:BB:CC:DD:EE:FF,11:22:33:44:55:66", "MODE ble", "CH 0"),
            DfSector.commands(t(listOf("AA:BB:CC:DD:EE:FF", "11:22:33:44:55:66"), true, 0)))
        assertEquals(listOf("TARGET AA:BB:CC:DD:EE:FF", "MODE wifi", "CH 6"), DfSector.commands(t(listOf("AA:BB:CC:DD:EE:FF"), false, 6)))
        assertEquals("CH 0", DfSector.commands(t(listOf("AA:BB:CC:DD:EE:FF"), false, 5955))[2]) // 6 GHz: no board hears it
        assertEquals("MODE scan", DfSector.commands(t(listOf("AA:BB:CC:DD:EE:FF"), null, 0))[1])
    }

    @Test
    fun channelsAndFrequencies() {
        assertEquals(2412, DfSector.frequency(1)); assertEquals(2484, DfSector.frequency(14)); assertEquals(5180, DfSector.frequency(36))
        assertEquals(6, DfSector.channel(2437)); assertEquals(14, DfSector.channel(2484)); assertEquals(149, DfSector.channel(5745))
        assertEquals(0, DfSector.channel(0)); assertEquals(0, DfSector.channel(5955))
    }
}
