package com.smallapps.documentscanner

import com.smallapps.common.InputError
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.math.abs

class LogicTest {
    private val d = buildSpec().defaults()
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().compute(d + m)
    private fun near(e: Pt, a: Pt, tol: Double) = assertTrue("expected $e, got $a", abs(e.x - a.x) <= tol && abs(e.y - a.y) <= tol)

    @Test fun formDefaults() {
        // A4 at 200 dpi: 210 / 25.4 × 200 = 1,653.5 -> 1,654 px; 297 / 25.4 × 200 = 2,338.6 -> 2,339 px; 1,654 × 2,339 = 3,868,706 = 3.9 MP.
        // At 70% fill: 3.8687 / 0.7 = 5.5 MP. A 12 MP camera at 70%: 8.4 M px over 8.2677 × 11.6929 = 96.67 sq in -> √86,890 = 295 dpi.
        // This app keeps 2,480 px over 11.6929 in = 212 dpi, which is above 200.
        val o = run()
        assertEquals("Yes: pages come out at about 212 dpi", o.items[0].second)
        assertEquals("295 dpi", o.items[1].second)
        assertEquals("1,654 × 2,339 (3.9 MP)", o.items[2].second)
        assertEquals("5.5 MP", o.items[3].second)
        assertEquals("212 dpi (pages up to 2,480 px long)", o.items[4].second)
        // 210 mm = 595.28 pt, 297 mm = 841.89 pt (72 pt to the inch).
        assertEquals("210 × 297 mm (595.3 × 841.9 pt), picture area 210 × 297 mm", o.items[5].second)
    }

    @Test fun formVerdicts() {
        // 300 dpi needs more than the 295 the camera gives: move closer.
        assertTrue(run(mapOf("dpi" to "300")).items[0].second.startsWith("No: hold the phone closer"))
        // A 20 MP camera gives √(14,000,000 / 96.67) = 381 dpi, but the app keeps 212: a flatbed is needed for 250.
        val o = run(mapOf("dpi" to "250", "camera" to "20"))
        assertEquals("381 dpi", o.items[1].second)
        assertEquals("No: this app saves up to 212 dpi on this paper; use a flatbed scanner for 250 dpi", o.items[0].second)
        // Letter is exactly 8.5 × 11 in: 1,700 × 2,200 px at 200 dpi = 3.74 MP; 10 mm margins leave 195.9 × 259.4 mm.
        val l = run(mapOf("paper" to Paper.LETTER.label, "margin" to "10"))
        assertEquals("1,700 × 2,200 (3.7 MP)", l.items[2].second)
        assertTrue(l.items[5].second.endsWith("picture area 195.9 × 259.4 mm"))
        assertEquals("My bill.pdf", run(mapOf("title" to "My bill")).items[6].second)
    }

    @Test fun formRefusesBadInput() {
        assertThrows(InputError::class.java) { run(mapOf("dpi" to "abc")) }
        assertThrows(InputError::class.java) { run(mapOf("dpi" to "1200")) }
        assertThrows(InputError::class.java) { run(mapOf("camera" to "1,5")) }
        assertThrows(InputError::class.java) { run(mapOf("fill" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("margin" to "-2")) }
        assertThrows(InputError::class.java) { run(mapOf("paper" to "B5")) }
        assertThrows(InputError::class.java) { run(mapOf("title" to "x".repeat(81))) }
    }

    @Test fun homographyScaleAndPerspective() {
        val square = listOf(Pt(0.0, 0.0), Pt(1.0, 0.0), Pt(1.0, 1.0), Pt(0.0, 1.0))
        // Doubling the square: H = diag(2, 2, 1).
        assertArrayEquals(doubleArrayOf(2.0, 0.0, 0.0, 0.0, 2.0, 0.0, 0.0, 0.0, 1.0),
            Geometry.homography(square, square.map { Pt(it.x * 2, it.y * 2) }), 1e-9)
        // H with bottom row (1, 0, 1) sends (x, y) to (x/(x+1), y/(x+1)): the corners go to (0,0), (0.5,0), (0.5,0.5), (0,1).
        val to = listOf(Pt(0.0, 0.0), Pt(0.5, 0.0), Pt(0.5, 0.5), Pt(0.0, 1.0))
        val h = Geometry.homography(square, to)
        assertArrayEquals(doubleArrayOf(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 1.0, 0.0, 1.0), h, 1e-9)
        square.zip(to).forEach { (a, b) -> near(b, Geometry.apply(h, a), 1e-9) }
        near(Pt(1.0 / 3, 1.0 / 3), Geometry.apply(h, Pt(0.5, 0.5)), 1e-9)
        assertThrows(InputError::class.java) { Geometry.homography(square, listOf(Pt(0.0, 0.0), Pt(1.0, 1.0), Pt(2.0, 2.0), Pt(3.0, 3.0))) }
    }

    @Test fun cornersOrderAreaConvexity() {
        val q = listOf(Pt(80.0, 90.0), Pt(10.0, 10.0), Pt(5.0, 70.0), Pt(90.0, 20.0))
        val o = Geometry.order(q)
        assertEquals(listOf(Pt(10.0, 10.0), Pt(90.0, 20.0), Pt(80.0, 90.0), Pt(5.0, 70.0)), o)
        // Shoelace: (-700 + 6,500 + 5,150 - 650) / 2 = 5,150.
        assertEquals(5150.0, Geometry.area(o), 1e-9)
        assertTrue(Geometry.isConvex(o))
        assertFalse(Geometry.isConvex(listOf(Pt(0.0, 0.0), Pt(10.0, 10.0), Pt(10.0, 0.0), Pt(0.0, 10.0)))) // bow tie
        assertFalse(Geometry.isConvex(listOf(Pt(0.0, 0.0), Pt(10.0, 0.0), Pt(3.0, 3.0), Pt(0.0, 10.0))))   // dent
        assertTrue(Geometry.inside(o, Pt(50.0, 50.0))); assertFalse(Geometry.inside(o, Pt(95.0, 95.0)))
    }

    @Test fun hullAndLargestQuad() {
        val hull = Geometry.convexHull(listOf(Pt(0.0, 0.0), Pt(5.0, 0.0), Pt(10.0, 0.0), Pt(10.0, 10.0), Pt(0.0, 10.0), Pt(4.0, 6.0)))
        assertEquals(setOf(Pt(0.0, 0.0), Pt(10.0, 0.0), Pt(10.0, 10.0), Pt(0.0, 10.0)), hull.toSet())
        // Pentagon = square (area 100) + a roof (5,11): dropping the roof keeps 100; dropping a corner keeps 80 or 55.
        val pent = Geometry.convexHull(listOf(Pt(0.0, 0.0), Pt(10.0, 0.0), Pt(10.0, 10.0), Pt(5.0, 11.0), Pt(0.0, 10.0)))
        val best = Geometry.largestQuad(pent)!!
        assertEquals(100.0, Geometry.area(Geometry.order(best)), 1e-9)
        assertFalse(Pt(5.0, 11.0) in best)
        assertNull(Geometry.largestQuad(listOf(Pt(0.0, 0.0), Pt(1.0, 0.0), Pt(0.0, 1.0))))
    }

    @Test fun turningPictures() {
        // A 40 × 30 file; (10, 5) turned a quarter clockwise is (30 - 5, 10) in the 30 × 40 upright picture.
        val p = Pt(10.0, 5.0)
        assertEquals(Pt(25.0, 10.0), Geometry.turn(p, 40.0, 30.0, 90))
        assertEquals(Pt(30.0, 25.0), Geometry.turn(p, 40.0, 30.0, 180))
        assertEquals(Pt(5.0, 30.0), Geometry.turn(p, 40.0, 30.0, 270))
        for (deg in listOf(0, 90, 180, 270)) assertEquals(p, Geometry.unturn(Geometry.turn(p, 40.0, 30.0, deg), 40.0, 30.0, deg))
        assertThrows(InputError::class.java) { Geometry.turn(p, 40.0, 30.0, 45) }
    }

    @Test fun flatSizeOfCorners() {
        assertEquals(300 to 400, Geometry.flatSize(listOf(Pt(0.0, 0.0), Pt(300.0, 0.0), Pt(300.0, 400.0), Pt(0.0, 400.0))))
        assertEquals(150 to 200, Geometry.flatSize(listOf(Pt(0.0, 0.0), Pt(300.0, 0.0), Pt(300.0, 400.0), Pt(0.0, 400.0)), 200))
        // Trapezoid: top 100, bottom 140 -> 140 wide; sides √(20² + 50²) = 53.85 -> 54 tall.
        assertEquals(140 to 54, Geometry.flatSize(listOf(Pt(0.0, 0.0), Pt(100.0, 0.0), Pt(120.0, 50.0), Pt(-20.0, 50.0))))
        assertThrows(InputError::class.java) { Geometry.flatSize(List(4) { Pt(5.0, 5.0) }) }
    }

    @Test fun greyBlurOtsuRegion() {
        assertEquals(76, Pixels.grey(0xFFFF0000.toInt()))   // (299 × 255 + 500) / 1000 = 76.7 -> 76
        assertEquals(255, Pixels.grey(0xFFFFFFFF.toInt()))
        val b = Pixels.blur3(intArrayOf(0, 0, 0, 0, 90, 0, 0, 0, 0), 3, 3)
        assertEquals(10, b[4])   // (90 + 4) / 9
        val half = IntArray(100) { if (it < 50) 50 else 200 }
        val t = Pixels.otsu(half)
        assertTrue(t in 50..199)
        // Two light regions of 2 and 4 pixels; a diagonal touch does not join them.
        val on = booleanArrayOf(true, true, false, false, false,
                                false, false, true, true, false,
                                false, false, false, true, true)
        assertEquals(4, Pixels.largestRegion(on, 5, 3).size)
    }

    @Test fun findsATiltedPage() {
        val w = 60; val h = 40
        val page = listOf(Pt(12.0, 6.0), Pt(50.0, 9.0), Pt(46.0, 34.0), Pt(8.0, 30.0))
        val g = IntArray(w * h) { if (Geometry.inside(page, Pt((it % w).toDouble(), (it / w).toDouble()))) 220 else 40 }
        val found = Pixels.findPage(g, w, h)!!
        page.zip(found).forEach { (e, a) -> near(e, a, 2.0) }
        // A plain picture has no page in it.
        assertNull(Pixels.findPage(IntArray(w * h) { 128 }, w, h))
        assertNull(Pixels.findPage(IntArray(4), 2, 2))
    }

    @Test fun bilinearAndWarp() {
        val grey = { v: Int -> (0xFF shl 24) or (v shl 16) or (v shl 8) or v }
        val src = intArrayOf(grey(0), grey(100), grey(100), grey(200))
        assertEquals(grey(100), Pixels.bilinear(src, 2, 2, 0.5, 0.5))   // top 50, bottom 150 -> 100
        assertEquals(grey(0), Pixels.bilinear(src, 2, 2, -5.0, -5.0))    // outside: the edge pixel
        val img = IntArray(16) { grey(it * 10) }
        assertArrayEquals(img, Pixels.warp(img, 4, 4, listOf(Pt(0.0, 0.0), Pt(3.0, 0.0), Pt(3.0, 3.0), Pt(0.0, 3.0)), 4, 4))
        // The top-left 3 × 3 corner of the picture, cut out flat.
        val cut = Pixels.warp(img, 4, 4, listOf(Pt(0.0, 0.0), Pt(2.0, 0.0), Pt(2.0, 2.0), Pt(0.0, 2.0)), 3, 3)
        assertArrayEquals(intArrayOf(0, 1, 2, 4, 5, 6, 8, 9, 10).map { grey(it * 10) }.toIntArray(), cut)
    }

    @Test fun blackAndWhiteThreshold() {
        // 5 × 5 of 200 with a 100 in the middle, window 5 × 5: sum 4,900, average 196.
        // Middle: 100 × 25 × 100 = 250,000 <= 4,900 × 85 = 416,500 -> black. Others: 200 × 25 × 100 = 500,000 > 416,500 -> white.
        val px = IntArray(25) { if (it == 12) 0xFF646464.toInt() else 0xFFC8C8C8.toInt() }
        Pixels.toBlackWhite(px, 5, 5, radius = 2, percent = 15)
        assertEquals(0xFF000000.toInt(), px[12]); assertEquals(0xFFFFFFFF.toInt(), px[0]); assertEquals(0xFFFFFFFF.toInt(), px[13])
        // A blank, evenly lit page stays white everywhere.
        val blank = IntArray(25) { 0xFFC8C8C8.toInt() }
        Pixels.toBlackWhite(blank, 5, 5, radius = 2)
        assertTrue(blank.all { it == 0xFFFFFFFF.toInt() })
        val red = intArrayOf(0xFFFF0000.toInt()); Pixels.toGrey(red); assertEquals(0xFF4C4C4C.toInt(), red[0])   // 76 = 0x4C
    }

    @Test fun sizesAndPageOrder() {
        assertEquals(4, Pixels.sampleSize(4032, 3024, 1600)); assertEquals(1, Pixels.sampleSize(1000, 800, 1600)); assertEquals(2, Pixels.sampleSize(3200, 100, 1600))
        val sizes = listOf(4032 to 3024, 4000 to 3000, 3264 to 2448, 1920 to 1080)
        assertEquals(4032 to 3024, Pixels.choosePictureSize(sizes))
        assertEquals(3264 to 2448, Pixels.choosePictureSize(sizes, 10_000_000))
        assertEquals(5000 to 4000, Pixels.choosePictureSize(listOf(6000 to 5000, 5000 to 4000)))
        val pages = listOf("a.jpg", "b.jpg", "c.jpg")
        assertEquals(listOf("b.jpg", "a.jpg", "c.jpg"), PageOrder.move(pages, 0, 1))
        assertEquals(pages, PageOrder.move(pages, 2, 1))
        assertEquals(listOf("a.jpg", "c.jpg"), PageOrder.remove(pages, 1))
        assertEquals(listOf("p1.jpg", "p2.jpg"), PageOrder.decode("p1.jpg, ../x.jpg,p1.jpg,p2.jpg"))
    }

    private fun fakeJpeg(w: Int, h: Int, comps: Int = 3, marker: Int = 0xC0) = byteArrayOf(
        0xFF.toByte(), 0xD8.toByte(),
        0xFF.toByte(), 0xE0.toByte(), 0, 4, 0, 0,                                     // APP0, 2 bytes of data
        0xFF.toByte(), marker.toByte(), 0, 17, 8, (h shr 8).toByte(), h.toByte(), (w shr 8).toByte(), w.toByte(), comps.toByte(),
        1, 0x22, 0, 2, 0x11, 1, 3, 0x11, 1,
        0xFF.toByte(), 0xD9.toByte())

    @Test fun jpegHeaderAndPlacement() {
        assertEquals(JpegInfo(600, 500, 3), PdfWriter.jpegInfo(fakeJpeg(600, 500)))
        assertEquals(JpegInfo(300, 2480, 1), PdfWriter.jpegInfo(fakeJpeg(300, 2480, 1, 0xC2)))   // progressive, grey
        assertNull(PdfWriter.jpegInfo("%PDF-1.4".toByteArray()))
        // A4 is 595.28 × 841.89 pt; a wide picture turns the page sideways.
        val (w, h) = PdfWriter.pageSize(Paper.A4, 600, 500)
        assertEquals(841.89, w, 0.01); assertEquals(595.28, h, 0.01)
        assertEquals(595.28, PdfWriter.pageSize(Paper.A4, 500, 600).first, 0.01)
        // 600 × 800 page, 50 pt margins: room 500 × 700, a square picture scales by 0.5 to 500 × 500 at (50, 150).
        assertArrayEquals(doubleArrayOf(50.0, 150.0, 500.0, 500.0), PdfWriter.place(1000, 1000, 600.0, 800.0, 50.0), 1e-9)
        assertEquals("(Bill \\(May\\)\\\\)", PdfWriter.pdfString("Bill (May)\\"))
        assertEquals("<FEFF004600650065002020A8>", PdfWriter.pdfString("Fee ₨"))
        assertEquals("my bill May.pdf", PdfWriter.fileName("  my/bill: May ", "20261220143005"))
        assertEquals("Scan 2026-12-20 1430.pdf", PdfWriter.fileName("", "20261220143005"))
        // 1,754 × 2,480 px on A4 (8.27 × 11.69 in): 1,754 / 8.268 = 212.1 and 2,480 / 11.693 = 212.1 dpi.
        assertEquals(212.1, pageDpi(1754, 2480, Paper.A4), 0.05)
        // The same page sideways on Letter (8.5 × 11 in): min(1,754 / 8.5 = 206.4, 2,480 / 11 = 225.5) = 206.4.
        assertEquals(206.4, pageDpi(2480, 1754, Paper.LETTER), 0.05)
    }

    @Test fun pdfBytesParse() {
        val j1 = fakeJpeg(600, 800); val j2 = fakeJpeg(800, 600)
        val pdf = PdfWriter.build(listOf(PdfImagePage(j1, 595.28, 841.89), PdfImagePage(j2, 841.89, 595.28, 28.35)), "Bill (May)", "20261220143005")
        val s = String(pdf, Charsets.ISO_8859_1)
        assertTrue(s.startsWith("%PDF-1.4\n"))
        assertTrue(s.endsWith("%%EOF\n"))
        val start = Regex("""startxref\n(\d+)\n%%EOF""").find(s)!!.groupValues[1].toInt()
        assertTrue(s.startsWith("xref\n0 10\n", start))   // catalog, pages, info + 3 objects for each of 2 pages = 9, plus entry 0
        val entries = s.substring(start).lines().drop(3).take(9)
        entries.forEachIndexed { i, e ->
            assertEquals(20, e.length + 1)   // every xref line is exactly 20 bytes with its line end
            assertTrue("object ${i + 1}", s.startsWith("${i + 1} 0 obj", e.substring(0, 10).toInt()))
        }
        assertTrue(s.contains("/Type /Pages /Kids [4 0 R 7 0 R] /Count 2"))
        assertEquals(2, Regex("""/Type /Page /""").findAll(s).count())
        assertTrue(s.contains("/Width 600 /Height 800 /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${j1.size} >>"))
        // Page 2: 841.89 × 595.28 with 28.35 pt margins leaves 785.19 × 538.58; an 800 × 600 picture scales by 0.8976 to 718.1 × 538.6.
        assertTrue(s.contains("q 718.11 0 0 538.58 61.89 28.35 cm /Im0 Do Q"))
        assertTrue(s.contains("/Title (Bill \\(May\\)) /Producer (smallApps Document Scanner) /CreationDate (D:20261220143005)"))
        assertThrows(InputError::class.java) { PdfWriter.build(emptyList(), "x", "20261220143005") }
        assertThrows(InputError::class.java) { PdfWriter.build(listOf(PdfImagePage("not a jpeg".toByteArray(), 100.0, 100.0)), "x", "20261220143005") }
        assertThrows(InputError::class.java) { PdfWriter.build(listOf(PdfImagePage(j1, 100.0, 100.0)), "x", "2026-12-20") }
    }
}
