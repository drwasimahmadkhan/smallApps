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


/** OCR accuracy on text drawn with Java2D. Java2D exists only on a desktop JVM, so this runs in the JVM check (android/jvm-check), not in the Android unit tests. */
class OcrAccuracyTest {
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
