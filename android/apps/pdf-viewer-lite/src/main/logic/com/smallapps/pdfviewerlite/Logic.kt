package com.smallapps.pdfviewerlite

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.temporal.ChronoUnit
import kotlin.math.ceil
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt
import kotlin.math.roundToLong
import kotlin.math.sqrt

/** What can be read from a PDF's own bytes without drawing it. */
data class PdfFacts(val version: String, val pages: Int?, val title: String?, val encrypted: Boolean, val complete: Boolean)

/** Reads a PDF's version, page count, title and whether it is password-protected, straight from its bytes. */
object PdfInfo {
    private val header = Regex("""%PDF-(\d\.\d)""")

    /** A file over [max] bytes (8 MB: the text copy searched takes twice that again) is read as its first and last part (the header, and the trailer with its objects). */
    fun sample(size: Long, max: Long = 8L * 1024 * 1024): Pair<Long, Long> = if (size <= max) size to 0L else (max / 2) to (max / 2)

    fun read(bytes: ByteArray): PdfFacts {
        val s = String(bytes, Charsets.ISO_8859_1)
        val head = header.find(s.take(1024)) ?: fail("This file is not a PDF: it does not start with %PDF-.")
        val encrypted = Regex("""/Encrypt\s*(?:\d+\s+\d+\s+R|<<)""").containsMatchIn(s)
        val complete = s.takeLast(2048).contains("%%EOF")
        return PdfFacts(head.groupValues[1], pageCount(s), if (encrypted) null else title(s), encrypted, complete)
    }

    /** The text of object [num] (its last version, after any later edits), or null when it is packed in a compressed stream. */
    fun obj(s: String, num: Int): String? {
        val m = Regex("""(?<![0-9])$num\s+\d+\s+obj\b""").findAll(s).lastOrNull() ?: return null
        val end = s.indexOf("endobj", m.range.last).let { if (it < 0) s.length else it }
        return s.substring(m.range.last + 1, end)
    }

    private fun ref(text: String, key: String): Int? =
        Regex("""/$key\s+(\d+)\s+\d+\s+R""").findAll(text).lastOrNull()?.groupValues?.get(1)?.toInt()

    /** Pages from the catalog's page tree (/Root -> /Pages -> /Count); otherwise the page objects counted; null if packed away. */
    fun pageCount(s: String): Int? {
        val root = ref(s, "Root")?.let { obj(s, it) }
        val tree = root?.let { ref(it, "Pages") }?.let { obj(s, it) }
        Regex("""/Count\s+(\d{1,7})""").find(tree ?: "")?.let { return it.groupValues[1].toInt() }
        val n = Regex("""/Type\s*/Page(?![A-Za-z])""").findAll(s).count()
        return if (n > 0) n else null
    }

    fun title(s: String): String? {
        val info = ref(s, "Info")?.let { obj(s, it) } ?: return null
        val at = Regex("""/Title\s*""").find(info) ?: return null
        val rest = info.substring(at.range.last + 1)
        val raw = when {
            rest.startsWith("(") -> literal(rest)
            rest.startsWith("<") && !rest.startsWith("<<") -> hex(rest)
            else -> null
        } ?: return null
        val text = decode(raw).trim().filter { it >= ' ' }
        return text.ifEmpty { null }
    }

    /** The bytes of a PDF literal string "(…)": nested brackets, \n \r \t \b \f \( \) \\, octal \ddd and line-end continuation. */
    fun literal(s: String): ByteArray? {
        val out = java.io.ByteArrayOutputStream()
        var depth = 0; var i = 0
        while (i < s.length) {
            val c = s[i]
            when {
                c == '\\' && i + 1 < s.length -> {
                    val n = s[i + 1]; i += 2
                    when (n) {
                        'n' -> out.write(10); 'r' -> out.write(13); 't' -> out.write(9); 'b' -> out.write(8); 'f' -> out.write(12)
                        '\r' -> if (i < s.length && s[i] == '\n') i++
                        '\n' -> {}
                        in '0'..'7' -> {
                            var v = n - '0'; var k = 0
                            while (k < 2 && i < s.length && s[i] in '0'..'7') { v = v * 8 + (s[i] - '0'); i++; k++ }
                            out.write(v and 255)
                        }
                        else -> out.write(n.code and 255)
                    }
                    continue
                }
                c == '(' -> { depth++; if (depth > 1) out.write(40) }
                c == ')' -> { depth--; if (depth == 0) return out.toByteArray(); out.write(41) }
                else -> out.write(c.code and 255)
            }
            i++
        }
        return null
    }

    fun hex(s: String): ByteArray? {
        val end = s.indexOf('>'); if (end < 0) return null
        val digits = s.substring(1, end).filter { !it.isWhitespace() }
        if (digits.any { it !in "0123456789abcdefABCDEF" }) return null
        val d = if (digits.length % 2 == 1) digits + "0" else digits
        return ByteArray(d.length / 2) { d.substring(2 * it, 2 * it + 2).toInt(16).toByte() }
    }

    /** UTF-16 when the bytes start with FE FF (or UTF-8's EF BB BF), otherwise read as Latin-1 (close to PDFDocEncoding). */
    fun decode(b: ByteArray): String = when {
        b.size >= 2 && (b[0].toInt() and 255) == 0xFE && (b[1].toInt() and 255) == 0xFF -> String(b, 2, b.size - 2, Charsets.UTF_16BE)
        b.size >= 3 && (b[0].toInt() and 255) == 0xEF && (b[1].toInt() and 255) == 0xBB && (b[2].toInt() and 255) == 0xBF -> String(b, 3, b.size - 3, Charsets.UTF_8)
        else -> String(b, Charsets.ISO_8859_1)
    }
}

/** Sizes and steps for showing one page at a time, with memory kept in bounds. */
object Viewer {
    val ZOOMS = listOf(1.0, 1.5, 2.0, 3.0, 4.0)
    const val MAX_ZOOM = 4.0

    /**
     * Bitmap size for a page of [pageW] × [pageH] points shown [viewW] pixels wide at [zoom] (1 = fit the width), made
     * smaller where needed so neither side passes [maxSide] and the whole has at most [maxPixels] (4 bytes each).
     */
    fun renderSize(pageW: Double, pageH: Double, viewW: Int, zoom: Double, maxSide: Int = 4096, maxPixels: Long = 8_000_000): Pair<Int, Int> {
        if (!(pageW > 0 && pageH > 0)) fail("This page has no size, so it cannot be shown.")
        if (viewW <= 0) fail("The screen is not ready yet.")
        var w = viewW * zoom.coerceIn(0.25, MAX_ZOOM); var h = w * pageH / pageW
        val side = max(w, h)
        if (side > maxSide) { w *= maxSide / side; h *= maxSide / side }
        if (w * h > maxPixels) { val k = sqrt(maxPixels / (w * h)); w *= k; h *= k }
        return max(1, (w + 1e-6).toInt()) to max(1, (h + 1e-6).toInt())
    }

    /** The next zoom step up or down from [current]; stays put at either end. */
    fun nextZoom(current: Double, up: Boolean): Double =
        if (up) ZOOMS.firstOrNull { it > current + 1e-9 } ?: ZOOMS.last() else ZOOMS.lastOrNull { it < current - 1e-9 } ?: ZOOMS.first()

    fun clampZoom(z: Double) = if (z.isNaN()) 1.0 else z.coerceIn(1.0, MAX_ZOOM)

    /** The page index (from 0) for a typed page number, refused with a friendly message outside 1..[count]. */
    fun jump(typed: String?, count: Int): Int {
        if (count <= 0) fail("Open a PDF first.")
        return Num.parseInt(typed, "the page number", min = 1, max = count) - 1
    }

    /** "Page 3 of 12". */
    fun pageText(index: Int, count: Int) = "Page ${index + 1} of $count"
}

/** A document opened before: its address on the phone (content URI) and its name. */
data class Recent(val uri: String, val name: String)

object Recents {
    const val MAX = 8
    private fun clean(s: String) = s.replace('\t', ' ').replace('\n', ' ').replace('\r', ' ').trim()

    fun encode(list: List<Recent>) = list.joinToString("\n") { clean(it.uri) + "\t" + clean(it.name) }

    fun decode(s: String?): List<Recent> = s.orEmpty().lines().mapNotNull { line ->
        val p = line.split('\t')
        if (p.size == 2 && p[0].startsWith("content://")) Recent(p[0], p[1].ifEmpty { "PDF" }) else null
    }.distinctBy { it.uri }.take(MAX)

    /** [r] moved to the top (opened most recently), without repeats, at most [MAX]. */
    fun add(list: List<Recent>, r: Recent) = (listOf(Recent(clean(r.uri), clean(r.name).ifEmpty { "PDF" })) + list.filter { it.uri != r.uri }).take(MAX)

    fun remove(list: List<Recent>, uri: String) = list.filter { it.uri != uri }

    /** The page to open a document at: the remembered one, kept inside the document's pages. */
    fun startPage(saved: Int, count: Int) = if (count <= 0) 0 else saved.coerceIn(0, count - 1)
}

/** Pages chosen for printing, typed like "1-5, 8, 10-12". */
object PageRanges {
    fun parse(text: String, total: Int): List<Int> {
        val pages = sortedSetOf<Int>()
        text.replace('–', '-').replace('—', '-').split(',', ';').map { it.trim() }.filter { it.isNotEmpty() }.forEach { part ->
            val m = Regex("""^(\d+)\s*(?:-\s*(\d+))?$""").matchEntire(part)
                ?: fail("Write page ranges like 1-5, 8, 10-12 (\"$part\" is not a page or a range).")
            val a = Num.parseInt(m.groupValues[1], "the page number $part", min = 1, max = total)
            val b = if (m.groupValues[2].isEmpty()) a else Num.parseInt(m.groupValues[2], "the last page of $part", min = 1, max = total)
            if (b < a) fail("The range $part runs backwards. Write it as $b-$a.")
            for (p in a..b) pages += p
        }
        return pages.toList()
    }
}

/** "6 h 5 min" from minutes, rounded to the nearest minute. */
fun hoursText(minutes: Double): String {
    val m = minutes.roundToLong()
    return if (m < 60) "$m min" else "${m / 60} h ${m % 60} min"
}

fun buildSpec() = AppSpec(
    title = "PDF Viewer (lite)",
    tagline = "Open PDFs offline",
    fields = listOf(
        Field("total", "Pages in the document", default = "240", help = "\"Use this PDF below\" above fills in the open document."),
        Field("read", "Last page you finished", default = "60"),
        Field("perPage", "Minutes you take per page", default = "2"),
        Field("perDay", "Minutes you can read a day", default = "30"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
        Field("target", "Finish by (blank: no deadline)", FieldType.DATE, LocalDate.now().plusDays(14).toString()),
        Field("print", "Pages to print (like 1-5, 8; blank: none)", FieldType.TEXT, ""),
        Field("duplex", "Print on both sides of the paper", FieldType.CHECK, "true"),
    ),
) { v ->
    val total = Num.parseInt(v["total"], "the pages in the document", min = 1, max = 100_000)
    val read = Num.parseInt(v["read"], "the last page you finished", min = 0, max = 100_000)
    if (read > total) fail("The last page you finished ($read) is past the end of the document ($total pages).")
    val perPage = Num.parse(v["perPage"], "the minutes per page", min = 0.1, max = 120.0)
    val perDay = Num.parse(v["perDay"], "the minutes a day", min = 1.0, max = 1440.0)
    val today = Dates.parse(v["today"], "today")
    val target = v["target"]?.trim().orEmpty().let { if (it.isEmpty()) null else Dates.parse(it, "the finish-by date") }
    if (target != null && target.isBefore(today)) fail("The finish-by date ($target) is before today. Pick a later date or leave it blank.")
    val left = total - read
    val minutesLeft = left * perPage
    val items = mutableListOf(
        "Pages left" to Num.fmtSmart(left.toDouble()),
        "Read so far" to Num.pct(read * 100.0 / total, 0),
        "Reading time left" to hoursText(minutesLeft),
    )
    if (left == 0) items += "Finish date" to "Finished — well done"
    else {
        val days = max(1L, ceil(minutesLeft / perDay - 1e-9).toLong())
        items += "Days at ${Num.fmtSmart(perDay)} min a day (from today)" to "$days, finishing ${Dates.long(today.plusDays(days - 1))}"
        if (target != null) {
            val avail = ChronoUnit.DAYS.between(today, target) + 1
            val pagesDay = ceil(left.toDouble() / avail - 1e-9).toLong()
            items += "To finish by ${Dates.long(target)}" to "$pagesDay pages a day (about ${hoursText(pagesDay * perPage)} a day, $avail days)"
        }
    }
    val printText = v["print"].orEmpty().trim()
    if (printText.isNotEmpty()) {
        val pages = PageRanges.parse(printText, total)
        val duplex = v["duplex"] == "true"
        items += "Pages to print" to "${pages.size}"
        items += "Sheets of paper" to "${if (duplex) (pages.size + 1) / 2 else pages.size}" + if (duplex) " (both sides)" else " (one side)"
    }
    Output(items = items, note = "Time per page varies with the text; time yourself on a few pages for a better figure. " +
        "Finish dates count today as the first reading day.")
}

/** Rounded figure used by the live screen: what share of a document has been read. */
fun percentRead(page: Int, count: Int): Int = if (count <= 0) 0 else ((page + 1) * 100.0 / count).roundToInt().coerceIn(0, 100)

/** Whole-number clamp shared by the live screen. */
fun clampPage(p: Int, count: Int) = if (count <= 0) 0 else min(max(p, 0), count - 1)
