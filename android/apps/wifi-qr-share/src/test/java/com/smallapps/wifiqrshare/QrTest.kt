package com.smallapps.wifiqrshare

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class QrTest {
    @Test fun reedSolomonMatchesPublishedExamples() {
        // ISO/IEC 18004 annex example "01234567", version 1-M.
        val iso = intArrayOf(16, 32, 12, 86, 97, 128, 236, 17, 236, 17, 236, 17, 236, 17, 236, 17)
        assertArrayEquals(intArrayOf(165, 36, 212, 193, 237, 54, 199, 135, 44, 85), Qr.errorCorrection(iso, 10))
        // "HELLO WORLD", version 1-M, from the thonky.com QR tutorial.
        val hello = intArrayOf(32, 91, 11, 120, 209, 114, 220, 77, 67, 64, 236, 17, 236, 17, 236, 17)
        assertArrayEquals(intArrayOf(196, 35, 39, 119, 235, 215, 231, 226, 93, 23), Qr.errorCorrection(hello, 10))
    }

    @Test fun byteModeBitsByHand() {
        // "Hi": 0100 (byte mode) 00000010 (length 2) 01001000 ('H') 01101001 ('i') 0000 (end)
        // = 0x40 0x24 0x86 0x90, then the pad bytes 0xEC 0x11 ... up to 19 data codewords for 1-L.
        val d = Qr.dataBytes("Hi".toByteArray(), 1, Ecc.L)
        assertEquals(19, d.size)
        assertArrayEquals(intArrayOf(0x40, 0x24, 0x86, 0x90, 0xEC, 0x11, 0xEC), d.copyOfRange(0, 7))
        assertEquals(0xEC, d[18]) // 15 pad bytes, starting and ending with 0xEC
    }

    @Test fun formatAndVersionBitsFromTheStandardTables() {
        assertEquals(0b111011111000100, Qr.formatBits(Ecc.L, 0))
        assertEquals(0b101010000010010, Qr.formatBits(Ecc.M, 0))
        assertEquals(0b011010101011111, Qr.formatBits(Ecc.Q, 0))
        assertEquals(0b001011010001001, Qr.formatBits(Ecc.H, 0))
        assertEquals(0b110110001000001, Qr.formatBits(Ecc.L, 6))
        assertEquals(0b000111110010010100, Qr.versionBits(7))
        assertEquals(0b101000110001101001, Qr.versionBits(40))
    }

    @Test fun capacityMatchesTheStandardTable() {
        // Byte-mode capacities, ISO/IEC 18004 table 7.
        assertEquals(17, Qr.maxBytes(1, Ecc.L)); assertEquals(14, Qr.maxBytes(1, Ecc.M))
        assertEquals(11, Qr.maxBytes(1, Ecc.Q)); assertEquals(7, Qr.maxBytes(1, Ecc.H))
        assertEquals(32, Qr.maxBytes(2, Ecc.L)); assertEquals(213, Qr.maxBytes(10, Ecc.M))
        assertEquals(2953, Qr.maxBytes(40, Ecc.L)); assertEquals(1273, Qr.maxBytes(40, Ecc.H))
        assertEquals(62, Qr.dataCodewords(5, Ecc.Q))
        assertEquals(2, Qr.versionFor(15, Ecc.M)); assertNull(Qr.versionFor(2954, Ecc.L))
    }

    @Test fun fixedPatternsLeaveExactlyTheDataModules() {
        assertArrayEquals(intArrayOf(6, 18), Qr.alignmentPositions(2))
        assertArrayEquals(intArrayOf(6, 22, 38), Qr.alignmentPositions(7))
        assertArrayEquals(intArrayOf(6, 34, 60, 86, 112, 138), Qr.alignmentPositions(32))
        assertArrayEquals(intArrayOf(6, 30, 58, 86, 114, 142, 170), Qr.alignmentPositions(40))
        assertEquals(208, Qr.rawDataModules(1)); assertEquals(29648, Qr.rawDataModules(40))
        for (v in 1..40) {
            val free = Qr.fixedMap(v).sumOf { r -> r.count { !it } }
            assertEquals("version $v", Qr.rawDataModules(v), free)
        }
    }

    @Test fun drawnCodeHasFindersTimingAndFormat() {
        val c = Qr.encode("Hi".toByteArray(), Ecc.L)
        assertEquals(1, c.version); assertEquals(21, c.size)
        val m = c.dark
        // Finder: dark 7x7 border, light ring, dark 3x3 centre; light separator.
        assertTrue((0..6).all { m[0][it] && m[6][it] && m[it][0] && m[it][6] })
        assertTrue((1..5).all { !m[1][it] && !m[5][it] })
        assertTrue((2..4).all { y -> (2..4).all { x -> m[y][x] } })
        assertTrue((0..7).all { !m[7][it] && !m[it][7] })
        assertTrue((8..12).all { m[6][it] == (it % 2 == 0) })
        assertTrue(m[c.size - 8][8])
        // Format bits around the top-left finder, bit 14 first: (row 8, x 0..5,7), (8,8), then up column 8.
        val f = Qr.formatBits(Ecc.L, c.mask)
        val read = listOf(m[8][0], m[8][1], m[8][2], m[8][3], m[8][4], m[8][5], m[8][7], m[8][8], m[7][8], m[5][8], m[4][8], m[3][8], m[2][8], m[1][8], m[0][8])
        assertEquals(f, read.fold(0) { a, b -> (a shl 1) or if (b) 1 else 0 })
    }
}
