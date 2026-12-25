package com.smallapps.textscannerocr

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.InputError
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

/*
 * Text Scanner: the reader itself is in Ocr.kt (pure Kotlin, no libraries). The screen above the form picks a photo
 * or takes a camera frame, reads it and shows the text in an editable box with Copy and Share. This file is the
 * form below it: a tidy-up tool for scanned (or pasted) text, which joins broken lines and hyphenated words, fixes
 * letter/digit mix-ups inside numbers and lists the numbers it finds (phone numbers, dates, CNIC numbers, amounts).
 *
 * It reads clean printed English letters and digits only: not handwriting, not Urdu or other scripts.
 */

const val MAX_CHARS = 50_000

const val KEEP = "Keep lines as scanned"
const val JOIN = "Join lines into paragraphs"

/** What a photo needs to read well; shown in the app. */
const val LIMITS = "Reads clean printed English letters (A-Z, a-z), digits and the signs . , : ; - / ( ) % & @ # + = ! ? \$ * ' \". " +
    "It does not read handwriting, Urdu or other scripts, italics or fancy fonts. For best results: flat page, even light, " +
    "text level and sharp, and capital letters at least about 16 pixels tall (fill the frame with the lines you need)."

/** A run of characters that could be a number with letters misread inside it (O for 0, l for 1). */
private val TOKEN = Regex("""[0-9A-Za-z|][0-9A-Za-z|,./:-]*""")

/** "12B", "10D." or "35/14B": a letter after a house or flat number, not a misread digit. */
private val HOUSE = Regex("""[\d/-]*\d[BD][,.:/-]*""")

private val TO_DIGIT = mapOf('O' to '0', 'o' to '0', 'D' to '0', 'I' to '1', 'l' to '1', '|' to '1', 'S' to '5', 'B' to '8')

/**
 * Inside a word that is mostly digits (at least two digits, more digits than letters, and every letter one that is
 * often a misread digit) the letters become digits: "1O,5OO" -> "10,500", "O3OO-l234567" -> "0300-1234567".
 * Words such as "BOOK", "Rs" or "A4" are left alone, and so are house numbers such as "12B" or "35/14D".
 */
fun fixNumbers(text: String): String = TOKEN.replace(text) { m ->
    val t = m.value
    if (HOUSE.matches(t)) return@replace t
    val digits = t.count { it.isDigit() }
    val letters = t.filter { it.isLetter() || it == '|' }
    if (digits >= 2 && digits > letters.length && letters.all { it in TO_DIGIT }) t.map { TO_DIGIT[it] ?: it }.joinToString("") else t
}

private val SPLIT_END = Regex("""([A-Za-z]+)-$""")
private val NEXT_START = Regex("""^([a-z]\S*)(.*)$""") // with its full stop or comma

/** Lines as scanned, but a word cut with a hyphen at a line's end ("infor-" / "mation is") is put back together. */
fun joinHyphens(lines: List<String>): List<String> {
    val out = lines.map { it.trim() }.toMutableList()
    var i = 0
    while (i < out.size - 1) {
        val a = SPLIT_END.find(out[i])
        val b = NEXT_START.find(out[i + 1])
        if (a != null && b != null) {
            out[i] = out[i].dropLast(1) + b.groupValues[1]
            out[i + 1] = b.groupValues[2].trim()
        }
        i++
    }
    return out.filterIndexed { k, s -> s.isNotEmpty() || lines[k].isBlank() }
}

/** Lines joined into paragraphs: lines next to each other become one, and a blank line starts a new paragraph. */
fun paragraphs(lines: List<String>): List<String> {
    val out = ArrayList<String>()
    val cur = StringBuilder()
    for (l in lines) {
        val s = l.trim()
        if (s.isEmpty()) {
            if (cur.isNotEmpty()) { out += cur.toString(); cur.clear() }
            continue
        }
        if (cur.isNotEmpty()) cur.append(' ')
        cur.append(s)
    }
    if (cur.isNotEmpty()) out += cur.toString()
    return out
}

/** One number found in the text. */
data class Found(val line: Int, val text: String, val kind: String, val value: Double?)

private val PATTERNS = listOf(
    "CNIC number" to Regex("""\b\d{5}-\d{7}-\d\b"""),
    "Phone number" to Regex("""(?:\+92[ -]?|\b0)3\d{2}[ -]?\d{7}\b|\b0\d{2,4}-\d{6,8}\b"""),
    "Date" to Regex("""\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}[/.-]\d{1,2}[/.-](?:\d{4}|\d{2})\b"""),
    "Time" to Regex("""\b\d{1,2}:\d{2}\b"""),
    "Amount or number" to Regex("""(?<![\d,])\d{1,3}(?:,\d{3})+(?:\.\d+)?(?![\d,])|(?<![\d,])\d{1,2}(?:,\d{2})+,\d{3}(?:\.\d+)?(?![\d,])|(?<![\d,])\d+(?:\.\d+)?(?![\d,]|\.\d)"""),
)

/**
 * The numbers in [lines], left to right: CNIC numbers, Pakistani phone numbers, dates and times first, then any
 * other number (with thousands or lakh commas and decimals) as an amount with its value.
 */
fun findNumbers(lines: List<String>): List<Found> {
    val out = ArrayList<Found>()
    for ((i, line) in lines.withIndex()) {
        val taken = BooleanArray(line.length)
        val here = ArrayList<Pair<Int, Found>>()
        for ((kind, re) in PATTERNS) for (m in re.findAll(line)) {
            if (m.range.any { taken[it] }) continue
            m.range.forEach { taken[it] = true }
            val value = if (kind == "Amount or number") try { Num.parse(m.value, "the number") } catch (e: InputError) { null } else null
            here += m.range.first to Found(i + 1, m.value, kind, value)
        }
        out += here.sortedBy { it.first }.map { it.second }
    }
    return out
}

/** The whole tidy-up: the cleaned text and what it holds. */
fun tidy(text: String, layout: String, hyphens: Boolean, numbers: Boolean): Output {
    if (text.isBlank()) fail("Pick a photo above and press \"Tidy up below\", or paste some text here.")
    if (text.length > MAX_CHARS) fail("That is ${Num.fmtSmart(text.length.toDouble())} characters; tidy up at most ${Num.fmtSmart(MAX_CHARS.toDouble())} at a time (a few pages).")
    if (layout != KEEP && layout != JOIN) fail("Choose how to lay out the lines.")
    var lines = text.replace("\r\n", "\n").replace('\r', '\n').split('\n').map { it.replace(Regex("""[ \t]+"""), " ").trim() }
    if (hyphens) lines = joinHyphens(lines)
    if (numbers) lines = lines.map { fixNumbers(it) }
    if (layout == JOIN) lines = paragraphs(lines)
    // No more than one blank line in a row, none at the start or end.
    val clean = lines.joinToString("\n").replace(Regex("""\n{3,}"""), "\n\n").trim('\n')
    val outLines = clean.split('\n')
    val words = Regex("""\S+""").findAll(clean).count()
    val found = findNumbers(outLines)
    val kinds = found.groupingBy { it.kind }.eachCount()
    val amounts = found.filter { it.kind == "Amount or number" }
    val sum = amounts.mapNotNull { it.value }.sum()
    val summary = if (found.isEmpty()) "None" else "${found.size}: " +
        PATTERNS.map { it.first }.filter { it in kinds }.joinToString(", ") { "${kinds[it]} ${label(it, kinds[it]!!)}" }
    return Output(
        items = listOf(
            "Words" to Num.fmtSmart(words.toDouble()),
            "Lines" to Num.fmtSmart(outLines.count { it.isNotBlank() }.toDouble()),
            "Characters (without spaces)" to "${Num.fmtSmart(clean.count { it != '\n' }.toDouble())} (${Num.fmtSmart(clean.count { !it.isWhitespace() }.toDouble())})",
            "Numbers found" to summary,
            "Sum of the amounts and other numbers" to if (amounts.isEmpty()) "—" else Num.fmtSmart(Num.round(sum, 6)),
        ),
        text = clean,
        columns = if (found.isEmpty()) emptyList() else listOf("Line", "Found", "Kind"),
        rows = found.map { listOf(it.line.toString(), it.text, it.kind) },
        note = "The sum adds every number that is not a phone, CNIC, date or time, quantities included: check it before you rely on it.",
    )
}

private fun label(kind: String, n: Int): String {
    val word = when (kind) {
        "CNIC number" -> "CNIC number"
        "Phone number" -> "phone number"
        "Date" -> "date"
        "Time" -> "time"
        else -> "other number"
    }
    return if (n == 1) word else word + "s"
}

/**
 * The power-of-two step (BitmapFactory's inSampleSize) for decoding a photo whose longer side is [longest] pixels:
 * the smallest that brings it to at most 1.5 x [maxSide], so a 12-megapixel photo (4000 px) is decoded at 2000 px
 * instead of filling the phone's memory. The app then scales anything still over [maxSide] down the rest of the way.
 */
fun sampleStep(longest: Int, maxSide: Int = Ocr.MAX_SIDE): Int {
    if (longest <= 0 || maxSide <= 0) return 1
    var s = 1
    while (longest / s > maxSide * 3 / 2) s *= 2
    return s
}

/** Clockwise quarter turns for a photo's EXIF orientation (6 = turned 90 degrees, 3 = 180, 8 = 270); 0 otherwise. */
fun quartersForExif(orientation: Int): Int = when (orientation) {
    6 -> 1
    3 -> 2
    8 -> 3
    else -> 0
}

/** A short line about a reading, for the screen. */
fun readingSummary(r: OcrResult): String {
    if (r.characters == 0) return "No printed text found. Try a sharper photo with the text level and filling the frame."
    val parts = ArrayList<String>()
    parts += "${r.lines} ${if (r.lines == 1) "line" else "lines"}, ${r.characters} characters"
    if (abs1(r.skewDegrees) >= 0.3) parts += "straightened by ${Num.fmtSmart(r.skewDegrees, 1)}°"
    if (r.inverted) parts += "light text on dark"
    if (r.unsure * 100 >= r.characters * 15) parts += "${r.unsure} unclear: try a closer, sharper, evenly lit photo"
    else if (r.unsure > 0) parts += "${r.unsure} unsure: check the text"
    return parts.joinToString(" · ")
}

private fun abs1(d: Double) = if (d < 0) -d else d

fun buildSpec() = AppSpec(
    title = "Text Scanner (OCR)",
    tagline = "Copy text from photos",
    fields = listOf(
        Field("text", "Text to tidy up", FieldType.MULTILINE, "",
            help = "Press \"Tidy up below\" after a scan, or paste any text."),
        Field("layout", "Lines", FieldType.SELECT, KEEP, options = listOf(KEEP, JOIN)),
        Field("hyphens", "Join words split with a hyphen at the end of a line", FieldType.CHECK, "true"),
        Field("numbers", "Fix O/0, l/1, S/5 and B/8 mix-ups inside numbers", FieldType.CHECK, "true"),
    ),
    compute = { v ->
        tidy(v["text"].orEmpty(), v["layout"] ?: KEEP, v["hyphens"] == "true", v["numbers"] == "true")
    },
)
