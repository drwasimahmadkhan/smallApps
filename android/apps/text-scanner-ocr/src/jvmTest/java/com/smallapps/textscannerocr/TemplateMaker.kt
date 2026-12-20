package com.smallapps.textscannerocr

import java.awt.Color
import java.awt.Font
import java.awt.RenderingHints
import java.awt.image.BufferedImage
import java.io.File
import kotlin.math.abs

/**
 * Makes Templates.kt (not a test, and not part of the app): each known character is drawn by Java2D in 8 free
 * typefaces at 26 and 48 px, sharp and with a slight 3 x 3 blur, put through the reader's own threshold and feature
 * steps, and written out as text. Run its main() on a desktop with the fonts below installed (Debian/Ubuntu packages
 * fonts-liberation, fonts-dejavu-core and fonts-freefont-ttf), from the folder android/apps/text-scanner-ocr.
 */
object TemplateMaker {
    const val CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz.,:;-'!?()/&%+=@#\$*"
    val FONTS = listOf(
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSerif.ttf",
    )
    val SIZES = listOf(26f, 48f)
    val BLURS = listOf(0, 1)

    private fun draw(f: Font, size: Float, ch: Char, blur: Int): GreyImage {
        val s = (size * 3).toInt()
        val img = BufferedImage(s, s, BufferedImage.TYPE_BYTE_GRAY)
        val g = img.createGraphics()
        g.color = Color.WHITE; g.fillRect(0, 0, s, s)
        g.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING, RenderingHints.VALUE_TEXT_ANTIALIAS_ON)
        g.setRenderingHint(RenderingHints.KEY_FRACTIONALMETRICS, RenderingHints.VALUE_FRACTIONALMETRICS_ON)
        g.color = Color(25, 25, 25); g.font = f
        g.drawString(ch.toString(), (size * 0.8).toInt(), (size * 2).toInt())
        g.dispose()
        var px = IntArray(s * s) { img.raster.getSample(it % s, it / s, 0) }
        repeat(blur) {
            val b = IntArray(s * s)
            for (y in 0 until s) for (x in 0 until s) {
                var sum = 0; var c = 0
                for (dy in -1..1) for (dx in -1..1) {
                    val yy = y + dy; val xx = x + dx
                    if (yy in 0 until s && xx in 0 until s) { val k = (2 - abs(dx)) * (2 - abs(dy)); sum += px[yy * s + xx] * k; c += k }
                }
                b[y * s + x] = sum / c
            }
            px = b
        }
        return GreyImage(s, s, ByteArray(s * s) { px[it].toByte() })
    }

    private fun glyphOf(img: GreyImage): Glyph? {
        val (lab, blobs) = Ocr.label(Ocr.binarize(img), img.width, img.height)
        return if (blobs.isEmpty()) null else Ocr.glyph(blobs, lab, img.width)
    }

    /** The text of Templates.kt. */
    fun make(): String {
        val chunks = ArrayList<String>()
        for (path in FONTS) for (size in SIZES) for (blur in BLURS) {
            val f = Font.createFont(Font.TRUETYPE_FONT, File(path)).deriveFont(size)
            val h = glyphOf(draw(f, size, 'H', blur))!!
            // Dotless i and j as well, labelled i and j: a faint dot is often lost in a photo.
            val pairs = CHARS.map { it to it } + listOf('\u0131' to 'i', '\u0237' to 'j').filter { f.canDisplay(it.first) }
            val recs = pairs.mapNotNull { (drawn, ch) -> glyphOf(draw(f, size, drawn, blur))?.let { Ocr.encode(ch, Ocr.features(it, h.maxY, h.h.toDouble())) } }
            chunks += recs.joinToString(" ").replace("\$", "\\\$")
        }
        val out = StringBuilder()
        out.append("package com.smallapps.textscannerocr\n\n")
        out.append("/*\n * Stored examples for the character reader, made by rendering each character in ${FONTS.size} free typefaces\n")
        out.append(" * (Liberation Sans and Serif regular and bold, DejaVu Sans and Serif, FreeSans, FreeSerif) at 26 and 48 pixels,\n")
        out.append(" * sharp and slightly blurred, putting each through the same threshold and feature steps as a photo\n")
        out.append(" * (Ocr.features), and storing the 132 features as letters 0-63 (Ocr.encode). One string per typeface, size and\n")
        out.append(" * blur; records are separated by spaces. Made by TemplateMaker (in the tests folder); do not edit by hand.\n */\n")
        out.append("object Templates {\n    val DATA: Array<String> = arrayOf(\n")
        for (c in chunks) out.append("        \"").append(c).append("\",\n")
        out.append("    )\n}\n")
        return out.toString()
    }

    @JvmStatic fun main(args: Array<String>) {
        System.setProperty("java.awt.headless", "true")
        File(args.firstOrNull() ?: "src/main/logic/com/smallapps/textscannerocr/Templates.kt").writeText(make())
    }
}
