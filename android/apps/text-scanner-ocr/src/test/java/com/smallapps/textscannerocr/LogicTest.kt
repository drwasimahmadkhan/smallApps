package com.smallapps.textscannerocr

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Test
import java.io.File
import java.util.Locale
import java.util.Random
import kotlin.math.abs
import kotlin.math.roundToInt
import kotlin.math.tan

class LogicTest {
    private val spec = buildSpec()
    private fun run(m: Map<String, String>) = spec.compute(spec.defaults() + m)

    // ----- the tidy-up form -----

    private val scan = "Invoice No. 2O471\nTotal Rs 12,45O.00 for 3 items\nCall 0300-1234567 by 14/03/2026 at 09:45\nThe infor-\nmation is\nattached."

    @Test fun tidyUpWorkedByHand() {
        val o = run(mapOf("text" to scan))
        // 2O471 -> 20471 and 12,45O.00 -> 12,450.00 (mostly digits); "infor-" + "mation" -> "information".
        assertEquals("Invoice No. 20471\nTotal Rs 12,450.00 for 3 items\nCall 0300-1234567 by 14/03/2026 at 09:45\nThe information\nis\nattached.", o.text)
        // Words: 3 + 6 + 6 + 2 + 1 + 1 = 19; six lines.
        assertEquals("19", o.items[0].second)
        assertEquals("6", o.items[1].second)
        // Line lengths 17 + 30 + 40 + 15 + 2 + 9 = 113; minus 2 + 5 + 5 + 1 = 13 spaces = 100.
        assertEquals("113 (100)", o.items[2].second)
        assertEquals("6: 1 phone number, 1 date, 1 time, 3 other numbers", o.items[3].second)
        // 20,471 + 12,450 + 3 = 32,924 (the phone, date and time are not added).
        assertEquals("32,924", o.items[4].second)
        assertEquals(listOf("2", "12,450.00", "Amount or number"), o.rows[1])
        assertEquals(listOf("3", "0300-1234567", "Phone number"), o.rows[3])
        assertEquals(listOf("3", "14/03/2026", "Date"), o.rows[4])
    }

    @Test fun paragraphsAndOptionsOff() {
        val o = run(mapOf("text" to scan, "layout" to JOIN, "numbers" to "false", "hyphens" to "false"))
        assertEquals("Invoice No. 2O471 Total Rs 12,45O.00 for 3 items Call 0300-1234567 by 14/03/2026 at 09:45 The infor- mation is attached.", o.text)
        assertEquals("1", o.items[1].second)
        // A blank line keeps two paragraphs apart; runs of spaces close up.
        assertEquals(listOf("Dear  Sir, thank you.", "Regards"), paragraphs(listOf("Dear  Sir,", "thank you.", "", "", "Regards")))
        assertEquals("a b\n\nc", tidy("a   b\n\n\n\nc", KEEP, true, true).text)
    }

    @Test fun numbersFixedOnlyInsideNumbers() {
        assertEquals("0300-1234567", fixNumbers("O3OO-l234567"))
        // l00 has two digits and one letter, so it is 100; l0O has one digit and stays as it is.
        assertEquals("Rs 100 and BOOK A4 S0 l0O", fixNumbers("Rs l00 and BOOK A4 S0 l0O"))
        // The second half of the word moves up; "G-" before a digit is not a split word.
        assertEquals(listOf("Sector G-", "10/2", "information", "is"), joinHyphens(listOf("Sector G-", "10/2", "infor-", "mation is")))
        val f = findNumbers(listOf("CNIC 35202-1234567-1, fee Rs.350 and 1,25,000 on 2026-11-30, +92 321 7654321"))
        assertEquals(listOf("35202-1234567-1", "350", "1,25,000", "2026-11-30", "+92 321 7654321"), f.map { it.text })
        assertEquals(listOf("CNIC number", "Amount or number", "Amount or number", "Date", "Phone number"), f.map { it.kind })
        // 1,25,000 is the lakh grouping of 125,000.
        assertEquals(125_000.0, f[2].value!!, 0.0)
    }

    @Test fun badInputIsRefusedKindly() {
        val blank = assertThrows(InputError::class.java) { run(mapOf("text" to "  \n ")) }
        assertTrue(blank.message!!.contains("Pick a photo"))
        val long = assertThrows(InputError::class.java) { run(mapOf("text" to "a".repeat(MAX_CHARS + 1))) }
        assertEquals("That is 50,001 characters; tidy up at most 50,000 at a time (a few pages).", long.message)
        assertThrows(InputError::class.java) { tidy("text", "Sideways", true, true) }
        assertEquals("None", run(mapOf("text" to "No numbers here")).items[3].second)
        assertEquals("—", run(mapOf("text" to "No numbers here")).items[4].second)
    }

    @Test fun photoHelpers() {
        // 4000 px -> 2000 (one halving brings it under 1.5 x 2600 = 3900); 8000 -> 2000; small photos are not shrunk.
        assertEquals(2, sampleStep(4000))
        assertEquals(4, sampleStep(8000))
        assertEquals(1, sampleStep(3000))
        assertEquals(1, sampleStep(0))
        assertEquals(1, quartersForExif(6)); assertEquals(2, quartersForExif(3)); assertEquals(3, quartersForExif(8)); assertEquals(0, quartersForExif(1))
        // A 3 x 2 picture turned clockwise: the bottom-left pixel (3) becomes the top-left one.
        val g = GreyImage(3, 2, byteArrayOf(0, 1, 2, 3, 4, 5))
        val t = Ocr.turn(g, 1)
        assertEquals(2, t.width); assertEquals(3, t.height)
        assertEquals(listOf(3, 0, 4, 1, 5, 2), t.pixels.map { it.toInt() })
        assertEquals(listOf(5, 4, 3, 2, 1, 0), Ocr.turn(g, 2).pixels.map { it.toInt() })
        assertEquals(g.pixels.toList(), Ocr.turn(Ocr.turn(g, 3), 1).pixels.toList())
        assertEquals("1 line, 2 characters · straightened by 1.5° · light text on dark", readingSummary(OcrResult("ab", 1, 2, 1.5, 0, true)))
        // 3 of 20 is 15%: that many poor matches asks for a better photo; 0.1° is too small to mention.
        assertEquals("3 lines, 20 characters · 3 unclear: try a closer, sharper, evenly lit photo", readingSummary(OcrResult("x", 3, 20, 0.1, 3, false)))
        assertTrue(readingSummary(OcrResult("", 0, 0, 0.0, 0, false)).startsWith("No printed text found"))
        // Opaque red (76 grey: 0.299 x 255) and a see-through pixel (white paper).
        assertEquals(listOf(76, 255), Ocr.fromArgb(intArrayOf(0xFFFF0000.toInt(), 0x00000000), 2, 1).pixels.map { it.toInt() and 255 })
    }

    // ----- the reader's steps on pictures worked out by hand -----

    private fun canvas(w: Int, h: Int, paper: Int = 230) = ByteArray(w * h) { paper.toByte() }

    @Test fun thresholdBlobsAndSkew() {
        // Half the pixels 40, half 200: every level from 40 to 199 splits them; Otsu takes the middle, (40 + 199) / 2.
        assertEquals(119, Ocr.otsu(GreyImage(4, 1, byteArrayOf(40, 40, 200.toByte(), 200.toByte()))))
        // A 10 x 6 dark block on paper is 60 ink pixels, and one blob; a diagonal touch still makes one blob (8-connected).
        val w = 80
        val h = 60
        val p = canvas(w, h)
        for (y in 20 until 26) for (x in 30 until 40) p[y * w + x] = 30
        p[26 * w + 40] = 30
        val ink = Ocr.binarize(GreyImage(w, h, p))
        assertEquals(61, ink.count { it })
        val (_, blobs) = Ocr.label(ink, w, h)
        assertEquals(1, blobs.size)
        assertEquals(listOf(30, 20, 40, 26, 61), blobs[0].let { listOf(it.minX, it.minY, it.maxX, it.maxY, it.area) })
        // Rows of dashes falling 3 degrees to the right (y grows by x tan 3°): the skew found is 3.0 (to 0.2).
        val sw = 600
        val sh = 400
        val s = canvas(sw, sh)
        for (row in 0 until 8) for (x in 20 until 580) {
            if (x / 14 % 3 == 2) continue
            val y0 = 60 + row * 36 + (x * tan(Math.toRadians(3.0))).roundToInt()
            for (y in y0 until y0 + 12) if (y in 0 until sh) s[y * sw + x] = 25
        }
        val sk = Ocr.binarize(GreyImage(sw, sh, s))
        assertEquals(3.0, Ocr.skewDegrees(sk, sw, sh), 0.2)
        // A blank page, a black page and a picture too small to hold text give no text and no crash.
        assertEquals("", Ocr.read(GreyImage(300, 200, canvas(300, 200, 255))).text)
        assertEquals("", Ocr.read(GreyImage(300, 200, ByteArray(60_000))).text)
        assertEquals(0, Ocr.read(GreyImage(5, 5, canvas(5, 5))).characters)
        assertEquals(0, Ocr.read(GreyImage(0, 0, ByteArray(0))).lines)
    }

    @Test fun houseNumbersKeepTheirLetter() {
        assertEquals("House 12B, Block 10D. Flat 35/14B", fixNumbers("House 12B, Block 10D. Flat 35/14B"))
        // Letters inside a number, or that no address uses, are still fixed.
        assertEquals("Rs 1,850 and 250", fixNumbers("Rs 1,B50 and 25O"))
    }

    @Test fun punctuationMovesUpWithTheRestOfASplitWord() {
        assertEquals(listOf("the information.", "It is here"), joinHyphens(listOf("the infor-", "mation. It is here")))
        assertEquals("the information, and more", tidy("the infor-\nmation, and more", JOIN, true, true).text)
    }
}
