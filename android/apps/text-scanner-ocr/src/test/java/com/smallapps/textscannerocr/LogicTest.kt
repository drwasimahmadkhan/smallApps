package com.smallapps.textscannerocr

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Test
import java.awt.Color
import java.awt.Font
import java.awt.RenderingHints
import java.awt.image.BufferedImage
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

    // ----- reading rendered text: the accuracy bar -----

    private val lines = listOf(
        "The quick brown fox jumps over the lazy dog.",
        "Please bring your national identity card to the office.",
        "Fresh vegetables are sold at the market every morning.",
        "Meeting with the bank manager is on Monday at noon.",
        "Keep the receipt safe until the warranty period ends.",
        "Water supply will remain suspended for six hours.",
        "Students must submit the form before the last date.",
        "Electricity bill includes fuel adjustment and taxes.",
        "Call the plumber if the kitchen tap is still leaking.",
        "Each packet contains twelve biscuits and a free toy.",
        "The train to Lahore leaves from platform number two.",
        "Read the instructions carefully before you begin.",
        "Tea, sugar, rice and flour were bought from the shop.",
        "Visiting hours are from four in the evening till eight.",
        "Return the library books by the end of this month!",
        "Is the parcel ready? Send it with the morning courier.",
        "Wash your hands with soap for at least twenty seconds.",
        "JUST WRITE CLEARLY IN CAPITAL LETTERS ON THE FORM",
        "Quality checked by Zubair; packed by Yasmin and Kamran.",
        "Fix the gate, paint the wall and clean the garage.",
        "Invoice 20471 dated 14/03/2026",
        "Total: Rs. 12,450.00 (incl. tax 1,890.50)",
        "Phone: 0300-1234567 or 042-35761234",
        "Order #58213 - 3 items - 7.5 kg",
        "Account 0012 3456 7890 1122",
        "Meter reading 48291 units on 2026-11-30",
        "Due 25 Dec 2026, late fee Rs 350",
        "Flight PK 303 departs at 09:45, gate 17",
        "Room 406, Block C, Street 9, Sector G-10/2",
        "Price per kg: 280; 2.5 kg = 700",
        "CNIC 35202-1234567-1",
        "1 2 3 4 5 6 7 8 9 0",
        "Pin code 54000 and postal box 1068",
        "Balance 98,765.43 on 01/01/2027",
        "Serial 7730-4815-1623-4200",
        "Temperature 38.6 at 10:20 pm, 99% humidity",
    )

    /** A page of text drawn by Java2D (test only), then turned, blurred, shaded and given grain, like a phone photo. */
    private fun page(text: List<String>, f: Font, angle: Double, blur: Boolean, noise: Double, shade: Boolean, seed: Long): GreyImage {
        val probe = BufferedImage(1, 1, BufferedImage.TYPE_BYTE_GRAY).createGraphics()
        probe.font = f
        val fm = probe.fontMetrics
        val lineH = (fm.height * 1.15).roundToInt()
        val textW = text.maxOf { fm.stringWidth(it) }
        val margin = maxOf(f.size * 2, (textW * 0.06).roundToInt())
        val w = textW + 2 * margin
        val h = lineH * text.size + 2 * margin
        val img = BufferedImage(w, h, BufferedImage.TYPE_BYTE_GRAY)
        val g = img.createGraphics()
        g.color = Color.WHITE; g.fillRect(0, 0, w, h)
        g.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING, RenderingHints.VALUE_TEXT_ANTIALIAS_ON)
        g.setRenderingHint(RenderingHints.KEY_FRACTIONALMETRICS, RenderingHints.VALUE_FRACTIONALMETRICS_ON)
        g.rotate(Math.toRadians(angle), w / 2.0, h / 2.0)
        g.color = Color(25, 25, 25); g.font = f
        text.forEachIndexed { i, s -> g.drawString(s, margin, margin + fm.ascent + i * lineH) }
        g.dispose()
        var px = IntArray(w * h) { img.raster.getSample(it % w, it / w, 0) }
        if (blur) { // 3 x 3 blur with weights 1 2 1 / 2 4 2 / 1 2 1
            val b = IntArray(w * h)
            for (y in 0 until h) for (x in 0 until w) {
                var s = 0; var c = 0
                for (dy in -1..1) for (dx in -1..1) {
                    val yy = y + dy; val xx = x + dx
                    if (yy in 0 until h && xx in 0 until w) { val k = (2 - abs(dx)) * (2 - abs(dy)); s += px[yy * w + xx] * k; c += k }
                }
                b[y * w + x] = s / c
            }
            px = b
        }
        val rnd = Random(seed)
        return GreyImage(w, h, ByteArray(w * h) { i ->
            var v = px[i].toDouble()
            if (shade) v *= 1.0 - 0.35 * (i % w) / w
            (v + rnd.nextGaussian() * noise).roundToInt().coerceIn(0, 255).toByte()
        })
    }

    private class Tally { var digits = 0; var digitsOk = 0; var letters = 0; var lettersOk = 0 }

    /** Lines up the truth and what was read (edit distance) and counts each true digit and letter read right. */
    private fun score(truth: String, read: String, t: Tally) {
        val n = truth.length
        val m = read.length
        val d = Array(n + 1) { IntArray(m + 1) }
        for (i in 0..n) d[i][0] = i
        for (j in 0..m) d[0][j] = j
        for (i in 1..n) for (j in 1..m) d[i][j] = minOf(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + if (truth[i - 1] == read[j - 1]) 0 else 1)
        var i = n
        var j = m
        while (i > 0) {
            val c = truth[i - 1]
            var ok = false
            if (j > 0 && d[i][j] == d[i - 1][j - 1] + if (c == read[j - 1]) 0 else 1) { ok = c == read[j - 1]; i--; j-- }
            else if (j > 0 && d[i][j] == d[i][j - 1] + 1) { j--; continue }
            else i--
            if (c in '0'..'9') { t.digits++; if (ok) t.digitsOk++ }
            if (c in 'A'..'Z' || c in 'a'..'z') { t.letters++; if (ok) t.lettersOk++ }
        }
    }

    /** The first of [names] found in a font folder on this machine, or Java's own [logical] font when none is. */
    private fun font(names: List<String>, logical: String, size: Float): Font {
        val dirs = listOf("/usr/share/fonts/truetype/liberation", "/usr/share/fonts/truetype/liberation2", "/usr/share/fonts/truetype/dejavu",
            "/usr/share/fonts/truetype/crosextra", "/usr/share/fonts/truetype/carlito", "/usr/share/fonts/truetype/freefont")
        for (n in names) for (d in dirs) {
            val f = File(d, n)
            if (f.isFile) return Font.createFont(Font.TRUETYPE_FONT, f).deriveFont(size)
        }
        return Font(logical, Font.PLAIN, 1).deriveFont(size)
    }

    @Test fun readsPrintedTextInThreeFontsAboveTheBar() {
        System.setProperty("java.awt.headless", "true")
        // Java needs at least one font to draw with; without any (a bare server) this check cannot run.
        val canDraw = try { BufferedImage(10, 10, BufferedImage.TYPE_BYTE_GRAY).createGraphics().fontMetrics.stringWidth("A") > 0 } catch (e: Throwable) { false }
        assumeTrue(canDraw)
        // Four typefaces, sizes from 20 to 30 px (capital letters 14 to 20 px tall), turned 1.2 to 3 degrees,
        // with blur, uneven light and grain. Carlito (a Calibri look-alike) is not among the stored examples at all.
        class Case(val font: Font, val angle: Double, val blur: Boolean, val noise: Double, val shade: Boolean)
        val cases = listOf(
            Case(font(listOf("LiberationSans-Regular.ttf"), Font.SANS_SERIF, 22f), 2.5, true, 12.0, true),
            Case(font(listOf("LiberationSerif-Regular.ttf"), Font.SERIF, 30f), -3.0, true, 10.0, false),
            Case(font(listOf("DejaVuSans.ttf"), Font.DIALOG, 20f), 1.2, false, 14.0, true),
            Case(font(listOf("Carlito-Regular.ttf", "DejaVuSerif.ttf"), Font.SERIF, 26f), -1.5, true, 12.0, false),
        )
        val all = Tally()
        val report = StringBuilder()
        for ((k, c) in cases.withIndex()) {
            val r = Ocr.read(page(lines, c.font, c.angle, c.blur, c.noise, c.shade, 7L + k))
            val t = Tally()
            score(lines.joinToString("\n"), r.text, t)
            score(lines.joinToString("\n"), r.text, all)
            report.append(String.format(Locale.US, "%s %.0f px: digits %.1f%%, letters %.1f%%; ", c.font.fontName, c.font.size2D, 100.0 * t.digitsOk / t.digits, 100.0 * t.lettersOk / t.letters))
            assertEquals(report.toString(), lines.size, r.lines)
            assertEquals(report.toString(), c.angle, r.skewDegrees, 0.3)
            assertTrue(report.toString(), t.lettersOk >= 0.9 * t.letters)
        }
        println(report)
        // 36 lines in each of 4 typefaces: 144 lines, 760 digits and 4,204 letters in all.
        assertEquals(4 * 190, all.digits)
        assertEquals(4 * 1051, all.letters)
        assertTrue(report.toString(), all.digitsOk >= 0.97 * all.digits)
        assertTrue(report.toString(), all.lettersOk >= 0.90 * all.letters)
    }

    @Test fun lightTextOnDarkIsTurnedRound() {
        System.setProperty("java.awt.headless", "true")
        val canDraw = try { BufferedImage(10, 10, BufferedImage.TYPE_BYTE_GRAY).createGraphics().fontMetrics.stringWidth("A") > 0 } catch (e: Throwable) { false }
        assumeTrue(canDraw)
        val text = listOf("Gate 7 opens at 10:30", "Fare Rs 1,250 only")
        val img = Ocr.invert(page(text, font(listOf("DejaVuSans.ttf"), Font.DIALOG, 30f), 0.0, false, 6.0, false, 3L))
        val r = Ocr.read(img)
        assertTrue(r.inverted)
        assertEquals(text.joinToString("\n"), r.text)
        assertFalse(readingSummary(r).contains("No printed text"))
    }
}
