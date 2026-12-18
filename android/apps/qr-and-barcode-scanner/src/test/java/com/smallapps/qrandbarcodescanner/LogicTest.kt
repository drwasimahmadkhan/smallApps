package com.smallapps.qrandbarcodescanner

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDateTime

class LogicTest {
    private val d = buildSpec().defaults()
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().compute(d + m)
    private fun item(o: com.smallapps.common.Output, label: String) = o.items.first { it.first == label }.second

    @Test fun checkDigitsFromPublishedExamples() {
        // 4006381333931 (the usual EAN-13 example): odd places 4+0+3+1+3+9 = 20, even places (0+6+8+3+3+3) x 3 = 69,
        // 89 -> check digit 1. Prefix 400 is GS1 Germany.
        val o = run()
        assertEquals("Valid EAN-13", item(o, "Barcode check"))
        assertEquals("1 is right", item(o, "Check digit"))
        assertEquals("GS1 Germany", item(o, "Number issued by"))
        assertEquals("Should be 1, not 2 (or another digit was misread)", checkCode("4006381333932")[1].second)
        // UPC-A 036000291452: (0+6+0+2+1+5) x 3 + (3+0+0+9+4) = 58 -> 2.
        assertEquals("Valid UPC-A", checkCode("0 36000 29145 2")[0].second)
        assertEquals("Check digit added: full UPC-A is 036000291452", checkCode("03600029145")[0].second)
        // EAN-8 96385074: 9x3+6+3x3+8+5x3+0+7x3 = 86 -> 4.
        assertEquals("Valid EAN-8", checkCode("9638-5074")[0].second)
        assertEquals("4", checkCode("9638507")[1].second)
        // ISBN 0-306-40615-2: 10x0+9x3+8x0+7x6+6x4+5x0+4x6+3x1+2x5+1x2 = 132 = 11 x 12; ISBN-13 978-0-306-40615-7.
        val isbn = checkCode("0-306-40615-2")
        assertEquals("Valid ISBN-10", isbn[0].second); assertEquals("9780306406157", isbn[2].second)
        assertEquals("GS1 Pakistan", gs1Prefix("8961000000000"))
    }

    @Test fun badInputIsRefusedKindly() {
        val e = assertThrows(InputError::class.java) { run(mapOf("code" to "40063A1333931")) }
        assertEquals("Use only digits in the barcode number (and X only at the end of an ISBN-10).", e.message)
        assertThrows(InputError::class.java) { run(mapOf("code" to "12345")) }
        assertThrows(InputError::class.java) { run(mapOf("code" to "", "history" to "")) }
        assertThrows(InputError::class.java) { parseHistory("2026-12-17 25:10, QR, hi") }
        assertThrows(InputError::class.java) { parseHistory("2026-02-30 10:10, QR, hi") }
        assertThrows(InputError::class.java) { parseHistory("2026-12-17 10:10, PDF417, hi") }
        assertThrows(InputError::class.java) { parseHistory("2026-12-17 10:10, QR") }
    }

    @Test fun historySearchAndLinks() {
        val h = "2026-12-15 09:00, QR, https://bit.ly/abc\n2026-12-16 18:30, EAN-13, 8961000000000\n2026-12-17 10:05, QR, Price 1,250, sale today"
        val o = run(mapOf("code" to "", "history" to h))
        assertEquals("3", item(o, "Scans in history")); assertEquals("1", item(o, "Links among them (not opened)"))
        assertEquals(listOf("2026-12-17 10:05", "QR", "Text", "Price 1,250, sale today"), o.rows[0]) // newest first, commas kept
        assertEquals("1", item(run(mapOf("code" to "", "history" to h, "show" to "Product barcodes")), "Shown below"))
        assertEquals("1", item(run(mapOf("code" to "", "history" to h, "search" to "SALE")), "Shown below"))
        assertEquals("2026-12-17 09:05, QR, line one / line two", historyLine(LocalDateTime.of(2026, 12, 17, 9, 5), "QR", "line one\r\nline two"))
        val w = linkWarnings("http://paypal.com@xn--pypal-4ve.com/login")
        assertEquals(4, w.size) // always, http, @ trick, look-alike letters
        assertTrue(w[2].endsWith("xn--pypal-4ve.com."))
        assertEquals(2, linkWarnings("https://bit.ly/x").size)
        assertEquals(Triple("Home; Net", "WPA", "pa:ss"), wifiInfo("WIFI:T:WPA;S:Home\\; Net;P:pa\\:ss;;"))
        assertEquals("Phone number", kindOf("tel:+923001234567")); assertEquals("Link", kindOf("HTTPS://example.com"))
    }

    @Test fun readsPublishedCodewordExamples() {
        // "01234567", version 1-M, numeric mode (ISO/IEC 18004 annex I): 0001 0000001000 0000001100 0101011001 1000011 0000 ...
        assertEquals("01234567", QrDecoder.parseData(intArrayOf(16, 32, 12, 86, 97, 128, 236, 17, 236, 17, 236, 17, 236, 17, 236, 17), 1))
        // "HELLO WORLD", version 1-M, alphanumeric (thonky.com tutorial): HE = 17x45+14 = 779, LL = 21x45+21 = 966, ...
        val hello = intArrayOf(32, 91, 11, 120, 209, 114, 220, 77, 67, 64, 236, 17, 236, 17, 236, 17)
        assertEquals("HELLO WORLD", QrDecoder.parseData(hello, 1))
        // The same codewords drawn as a full symbol with mask 2 and read back from the grid.
        val sym = TestQr.encodeWords(hello, 1, TEcc.M, 2)
        val r = QrDecoder.decode(sym.dark)
        assertEquals("HELLO WORLD", r.text); assertEquals(1, r.version); assertEquals('M', r.level); assertEquals(0, r.corrected)
    }

    @Test fun reedSolomonFixesUpToHalfTheEccBytes() {
        // ISO example block: 16 data + 10 error-correction bytes fixes up to 5 wrong bytes, and refuses 6.
        val good = intArrayOf(16, 32, 12, 86, 97, 128, 236, 17, 236, 17, 236, 17, 236, 17, 236, 17, 165, 36, 212, 193, 237, 54, 199, 135, 44, 85)
        val bad = good.copyOf(); bad[0] = 0; bad[5] = 255; bad[9] = 1; bad[17] = 0; bad[25] = 7
        assertEquals(5, ReedSolomon.correct(bad, 10))
        assertEquals(good.toList(), bad.toList())
        val worse = good.copyOf(); for (i in intArrayOf(1, 3, 5, 7, 9, 11)) worse[i] = worse[i] xor 0x5A
        assertThrows(NotQr::class.java) { ReedSolomon.correct(worse, 10) }
    }

    @Test fun decodesEveryLevelSizeAndTextKind() {
        val texts = listOf("https://example.com/menu?table=7", "Hi", "سلام", "WIFI:T:WPA;S:Ghar;P:12345678;;",
            "A".repeat(150), "Rs 1,250 paid to Ali Traders on 17 Dec 2026, receipt no. 4471. Thank you for shopping with us!".repeat(3))
        for (t in texts) for (e in TEcc.values()) {
            val code = TestQr.encode(t.toByteArray(Charsets.UTF_8), e)
            assertEquals("$t at $e", t, QrDecoder.decode(code.dark).text)
        }
        // Damage: 3 dark-light swaps in the data area of a version 2-H code are corrected.
        val code = TestQr.encode("Pakistan Zindabad 1947".toByteArray(), TEcc.H)
        val g = Array(code.size) { code.dark[it].copyOf() }
        for ((x, y) in listOf(12 to 20, 15 to 15, 20 to 12)) g[y][x] = !g[y][x]
        val r = QrDecoder.decode(g)
        assertEquals("Pakistan Zindabad 1947", r.text); assertTrue(r.corrected in 1..3)
    }

    @Test fun findsCodesInCameraLikeFrames() {
        val small = TestQr.encode("https://smallapps.example/qr".toByteArray(), TEcc.M)
        // Upright, 4 pixels per module.
        val (a, w1, h1) = Render.qr(small.dark, 4.0)
        assertEquals("https://smallapps.example/qr", QrDetect.scan(a, w1, h1)?.text)
        // Turned 30 degrees, uneven light and noise, inside a 640 x 480 frame.
        val (b, w2, h2) = Render.qr(small.dark, 5.0, angleDeg = 30.0, w = 640, h = 480, cx = 300.0, cy = 250.0, gradient = 90, noise = 20)
        assertEquals("https://smallapps.example/qr", QrDetect.scan(b, w2, h2)?.text)
        // Upside down, and a larger version 7 code held at a slant (trapezoid).
        val (c, w3, h3) = Render.qr(small.dark, 4.0, angleDeg = 180.0)
        assertEquals("https://smallapps.example/qr", QrDetect.scan(c, w3, h3)?.text)
        val big = TestQr.encode(("Invoice 2026-118: " + "x".repeat(100)).toByteArray(), TEcc.M)
        assertEquals(7, big.version)
        val (e, w4, h4) = Render.qr(big.dark, 4.0, angleDeg = -12.0, w = 720, h = 720, keystone = 0.12, noise = 10)
        assertEquals("Invoice 2026-118: " + "x".repeat(100), QrDetect.scan(e, w4, h4)?.text)
        // A blank frame has no code.
        assertNull(QrDetect.scan(ByteArray(320 * 240) { 120 }, 320, 240))
    }

    @Test fun readsProductBarcodes() {
        assertEquals(1, Barcode.checkDigit("400638133393")); assertEquals(2, Barcode.checkDigit("03600029145")); assertEquals(4, Barcode.checkDigit("9638507"))
        val ean = Barcode.scanLine(Render.line(Render.eanModules("4006381333931"), 2.5, noise = 15))
        assertEquals("EAN-13", ean?.type); assertEquals("4006381333931", ean?.digits)
        // Read from right to left (the code upside down) and as a UPC-A (an EAN-13 starting with 0).
        val upc = Barcode.scanLine(Render.line(Render.eanModules("0036000291452"), 3.0).reversedArray())
        assertEquals("UPC-A", upc?.type); assertEquals("036000291452", upc?.digits)
        assertEquals("96385074", Barcode.scanLine(Render.line(Render.eanModules("96385074"), 2.0))?.digits)
        // A wrong check digit is never reported as a read.
        assertNull(Barcode.scanLine(Render.line(Render.eanModules("4006381333932"), 2.5)))
        // Whole frames: bars across (phone held sideways) and along.
        val frame = Render.barcodeFrame(Render.eanModules("8961000000006"), 3.0, 640, 480, vertical = false)
        assertEquals("8961000000006", Barcode.scan(frame, 640, 480)?.digits)
        val turned = Render.barcodeFrame(Render.eanModules("8961000000006"), 2.0, 480, 640, vertical = true)
        assertNotNull(Barcode.scan(turned, 480, 640))
    }
}
