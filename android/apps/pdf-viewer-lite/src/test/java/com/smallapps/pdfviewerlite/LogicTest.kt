package com.smallapps.pdfviewerlite

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val d = buildSpec().defaults() + mapOf("today" to "2026-12-20", "target" to "2027-01-03")
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().compute(d + m)
    private fun pdf(s: String) = s.toByteArray(Charsets.ISO_8859_1)

    private val small = "%PDF-1.7\n%\u00E2\u00E3\n" +
        "1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n" +
        "2 0 obj\n<< /Type /Pages /Kids [3 0 R 4 0 R 5 0 R] /Count 3 >>\nendobj\n" +
        "3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] >>\nendobj\n" +
        "4 0 obj\n<< /Type /Page /Parent 2 0 R >>\nendobj\n" +
        "5 0 obj\n<< /Type /Page /Parent 2 0 R >>\nendobj\n" +
        "6 0 obj\n<< /Title (Fee \\(2026\\) list) /Author (A) >>\nendobj\n" +
        "xref\n0 7\ntrailer\n<< /Size 7 /Root 1 0 R /Info 6 0 R >>\nstartxref\n500\n%%EOF\n"

    @Test fun readingPlanDefaults() {
        // 240 pages, 60 read: 180 left, 25%. 180 × 2 min = 360 min = 6 h 0 min; 360 / 30 = 12 days from Sun 20 Dec -> Thu 31 Dec.
        // By 3 Jan: 20 Dec..3 Jan is 15 days; 180 / 15 = 12 pages a day = 24 min.
        val o = run()
        assertEquals("180", o.items[0].second)
        assertEquals("25%", o.items[1].second)
        assertEquals("6 h 0 min", o.items[2].second)
        assertEquals("Days at 30 min a day (from today)" to "12, finishing Thursday, 31 December 2026", o.items[3])
        assertEquals("12 pages a day (about 24 min a day, 15 days)", o.items[4].second)
        assertEquals(5, o.items.size)
    }

    @Test fun printingAndFinishedBook() {
        // 1-5, 8, 10-12 = 5 + 1 + 3 = 9 pages: 5 sheets printed on both sides, 9 on one side.
        val o = run(mapOf("print" to "1-5, 8, 10-12"))
        assertEquals("9", o.items[5].second); assertEquals("5 (both sides)", o.items[6].second)
        assertEquals("9 (one side)", run(mapOf("print" to "1-5, 8, 10-12", "duplex" to "false")).items[6].second)
        val done = run(mapOf("read" to "240"))
        assertEquals("0", done.items[0].second); assertEquals("100%", done.items[1].second); assertEquals("Finished — well done", done.items[3].second)
        // No deadline: no "finish by" line. 7 pages left at 1.5 min = 10.5 min -> 1 day, today.
        val noTarget = run(mapOf("target" to "", "read" to "233", "perPage" to "1.5"))
        assertEquals("1, finishing Sunday, 20 December 2026", noTarget.items[3].second)
        assertEquals(4, noTarget.items.size)
        assertEquals(listOf(1, 2, 3, 4), PageRanges.parse("1-3; 2-4", 10))
        assertEquals(listOf(2, 3, 4, 9), PageRanges.parse("2–4, 9", 10))   // a phone keyboard's en dash
    }

    @Test fun refusesBadInput() {
        assertThrows(InputError::class.java) { run(mapOf("read" to "300")) }
        assertThrows(InputError::class.java) { run(mapOf("total" to "abc")) }
        assertThrows(InputError::class.java) { run(mapOf("perPage" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("target" to "2026-12-01")) }
        assertThrows(InputError::class.java) { run(mapOf("today" to "2026-02-30")) }
        assertThrows(InputError::class.java) { PageRanges.parse("5-1", 10) }
        assertThrows(InputError::class.java) { PageRanges.parse("0", 10) }
        assertThrows(InputError::class.java) { PageRanges.parse("12", 10) }
        assertThrows(InputError::class.java) { PageRanges.parse("a-b", 10) }
    }

    @Test fun factsFromAHandBuiltPdf() {
        val f = PdfInfo.read(pdf(small))
        assertEquals(PdfFacts("1.7", 3, "Fee (2026) list", encrypted = false, complete = true), f)
        // An edit saved at the end (incremental update) adds a page: the later page tree counts.
        val edited = small + "2 0 obj\n<< /Type /Pages /Kids [3 0 R 4 0 R 5 0 R 7 0 R] /Count 4 >>\nendobj\n7 0 obj\n<< /Type /Page /Parent 2 0 R >>\nendobj\n" +
            "trailer\n<< /Size 8 /Root 1 0 R /Info 6 0 R /Prev 500 >>\nstartxref\n900\n%%EOF\n"
        assertEquals(4, PdfInfo.read(pdf(edited)).pages)
        // Without a readable page tree, the page objects are counted.
        assertEquals(3, PdfInfo.pageCount(small.replace("/Count 3", "")))
    }

    @Test fun titlesProtectionAndDamage() {
        // <FEFF 0042 006F 006F 006B> is "Book" in UTF-16; \351 is octal 233 = é in Latin-1.
        assertEquals("Book", PdfInfo.read(pdf(small.replace("(Fee \\(2026\\) list)", "<FEFF0042006F006F006B>"))).title)
        assertEquals("ار", PdfInfo.read(pdf(small.replace("(Fee \\(2026\\) list)", "<FE FF 0627 0631>"))).title)
        assertEquals("Café (menu)", PdfInfo.read(pdf(small.replace("(Fee \\(2026\\) list)", "(Caf\\351 (menu))"))).title)
        val locked = PdfInfo.read(pdf(small.replace("/Info 6 0 R", "/Info 6 0 R /Encrypt 8 0 R")))
        assertTrue(locked.encrypted); assertNull(locked.title)
        assertFalse(PdfInfo.read(pdf(small.substringBefore("%%EOF"))).complete)
        // Everything packed in compressed object streams: the page count cannot be read from the bytes.
        assertNull(PdfInfo.read(pdf("%PDF-1.5\n9 0 obj\n<< /Type /XRef /Root 1 0 R /Filter /FlateDecode >>\nstream\nxx\nendstream\nendobj\n%%EOF\n")).pages)
        assertThrows(InputError::class.java) { PdfInfo.read(pdf("hello, not a pdf")) }
        assertEquals(10L to 0L, PdfInfo.sample(10, 16)); assertEquals(8L to 8L, PdfInfo.sample(40, 16))
    }

    @Test fun renderSizesStayBounded() {
        // A4 (595 × 842 pt) at 1,000 px wide: 842 / 595 × 1,000 = 1,415.1 -> 1,415.
        assertEquals(1000 to 1415, Viewer.renderSize(595.0, 842.0, 1000, 1.0))
        // 100 × 200 pt at 3×: 3,000 × 6,000, capped to 2,048 × 4,096 (8,388,608 px), then × √(8,000,000 / 8,388,608) = 0.9765625 -> 2,000 × 4,000.
        assertEquals(2000 to 4000, Viewer.renderSize(100.0, 200.0, 1000, 3.0))
        assertThrows(InputError::class.java) { Viewer.renderSize(0.0, 842.0, 1000, 1.0) }
        assertEquals(1.5, Viewer.nextZoom(1.0, true), 0.0); assertEquals(1.5, Viewer.nextZoom(1.2, true), 0.0)
        assertEquals(1.0, Viewer.nextZoom(1.2, false), 0.0); assertEquals(4.0, Viewer.nextZoom(4.0, true), 0.0)
        assertEquals(4.0, Viewer.clampZoom(9.0), 0.0); assertEquals(1.0, Viewer.clampZoom(Double.NaN), 0.0)
    }

    @Test fun jumpingAndRemembering() {
        assertEquals(2, Viewer.jump("3", 10))
        assertThrows(InputError::class.java) { Viewer.jump("11", 10) }
        assertThrows(InputError::class.java) { Viewer.jump("2.5", 10) }
        assertThrows(InputError::class.java) { Viewer.jump("1", 0) }
        assertEquals("Page 3 of 10", Viewer.pageText(2, 10))
        var list = emptyList<Recent>()
        for (i in 1..10) list = Recents.add(list, Recent("content://docs/$i", "Doc $i"))
        assertEquals(8, list.size); assertEquals("content://docs/10", list[0].uri); assertEquals("content://docs/3", list[7].uri)
        list = Recents.add(list, Recent("content://docs/5", "Doc\t5"))
        assertEquals(Recent("content://docs/5", "Doc 5"), list[0]); assertEquals(8, list.size)
        assertEquals(list, Recents.decode(Recents.encode(list) + "\nfile:///sdcard/x.pdf\tX"))
        assertEquals(7, Recents.remove(list, "content://docs/5").size)
        assertEquals(4, Recents.startPage(7, 5)); assertEquals(0, Recents.startPage(-1, 5))
        assertEquals("6 h 0 min", hoursText(360.0)); assertEquals("1 h 30 min", hoursText(89.6)); assertEquals("24 min", hoursText(24.0))
        assertEquals(25, percentRead(59, 240))
    }
}
