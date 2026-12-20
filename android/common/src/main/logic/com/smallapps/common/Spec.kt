package com.smallapps.common

import java.math.BigDecimal
import java.math.MathContext
import java.util.Locale
import kotlin.math.abs
import kotlin.math.roundToLong

/** A problem with what the user typed; shown as a friendly message, never a crash. */
class InputError(message: String) : Exception(message)

fun fail(message: String): Nothing = throw InputError(message)

/**
 * A label made fit to start a sentence: "the date on line 3" -> "The date on line 3".
 * A one-letter name ("a", "x") or a word with its own capitals ("pH", "eBay") is kept as written.
 */
fun sentence(label: String): String {
    val word = label.substringBefore(' ')
    if (word.length < 2 || word.drop(1).any { it.isUpperCase() }) return label
    return label.replaceFirstChar { it.uppercaseChar() }
}

enum class FieldType { NUMBER, TEXT, MULTILINE, SELECT, CHECK, DATE }

data class Field(
    val id: String,
    val label: String,
    val type: FieldType = FieldType.NUMBER,
    val default: String = "",
    val options: List<String> = emptyList(),
    val help: String = "",
)

data class Output(
    val items: List<Pair<String, String>> = emptyList(),
    val text: String? = null,
    val columns: List<String> = emptyList(),
    val rows: List<List<String>> = emptyList(),
    val note: String = "",
)

/** Everything a calculator-style app needs: fields and a pure compute function. */
class AppSpec(
    val title: String,
    val tagline: String,
    val fields: List<Field>,
    val compute: (Map<String, String>) -> Output,
) {
    init {
        require(fields.map { it.id }.toSet().size == fields.size) { "field ids must be unique" }
        fields.filter { it.type == FieldType.SELECT }.forEach { require(it.options.isNotEmpty()) { "${it.id} needs options" } }
    }

    fun defaults(): Map<String, String> = fields.associate { it.id to it.default }

    /**
     * What to keep on the phone: a value the user changed is saved, and a value left at its default
     * is not (null means "remove"). A default such as today's date then stays fresh on later days
     * instead of being pinned to the day the app was last opened.
     */
    fun toSave(values: Map<String, String>): Map<String, String?> =
        fields.associate { f -> f.id to values[f.id]?.takeIf { it != f.default } }

    /**
     * Values to show when the app opens: each saved value, or the default when nothing was saved or
     * a saved SELECT value is no longer one of the field's options (an app update renamed it).
     */
    fun restore(saved: Map<String, String?>): Map<String, String> =
        fields.associate { f ->
            val v = saved[f.id]
            f.id to if (v == null || (f.type == FieldType.SELECT && v !in f.options)) f.default else v
        }
}

object Num {
    // Plain decimal with an optional exponent ("1e300" must still reach an app's own "too large" check).
    private val plain = Regex("""^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$""")
    private val withCommas = Regex("""^([+-]?)([\d,]*)((?:\.\d*)?(?:[eE][+-]?\d+)?)$""")
    // Thousands grouping (1,234,567) or Indian/Pakistani lakh grouping (1,23,45,678).
    private val grouped = Regex("""^(?:\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3})$""")
    private val commaNumber = Regex("""^[+-]?[\d,.]+$""")

    /**
     * Reads what the user typed: the number, null when blank, or an [InputError] naming [label] when the
     * text is not a plain decimal number. Commas are allowed only as thousands or lakh grouping, so
     * "1,5" and "120,50" are refused rather than read as 15 and 12050; hex, NaN and Infinity are refused.
     */
    private fun read(value: String?, label: String): Double? {
        val s = value?.trim() ?: return null
        if (s.isEmpty()) return null
        var t = s
        if (',' in s) {
            val m = withCommas.matchEntire(s)
            if (m == null || !grouped.matches(m.groupValues[2])) {
                if (commaNumber.matches(s)) fail("Commas in $label may only group thousands, like 1,234,567 or 1,23,45,678. Use a point for decimals, like 1.5.")
                fail("Enter a valid number for $label.")
            }
            t = m.groupValues[1] + m.groupValues[2].replace(",", "") + m.groupValues[3]
        }
        if (!plain.matches(t)) fail("Enter a valid number for $label.")
        val n = t.toDouble()
        if (n.isNaN() || n.isInfinite()) fail("Enter a valid number for $label.")
        return n
    }

    fun parse(value: String?, label: String, min: Double? = null, max: Double? = null, positive: Boolean = false): Double {
        val n = read(value, label) ?: fail("Enter a valid number for $label.")
        if (positive && n <= 0) fail("${sentence(label)} must be greater than 0.")
        if (min != null && n < min) fail("${sentence(label)} must be at least ${limit(min)}.")
        if (max != null && n > max) fail("${sentence(label)} must be at most ${limit(max)}.")
        return n
    }

    /** A limit in a message: whole numbers under 10,000 stay ungrouped, so a year reads "2026", not "2,026". */
    private fun limit(n: Double): String =
        if (n == Math.floor(n) && abs(n) < 10_000) n.toLong().toString() else fmtSmart(n)

    fun parseInt(value: String?, label: String, min: Int? = null, max: Int? = null): Int {
        val d = parse(value, label, min?.toDouble(), max?.toDouble())
        if (d != Math.floor(d)) fail("${sentence(label)} must be a whole number.")
        return d.toInt()
    }

    /** Blank means "not given" (null); text that is not a number is refused, naming [label]. */
    fun optional(value: String?, label: String = "this field"): Double? = read(value, label)

    private val superscript = mapOf('-' to '⁻', '0' to '⁰', '1' to '¹', '2' to '²', '3' to '³', '4' to '⁴', '5' to '⁵', '6' to '⁶', '7' to '⁷', '8' to '⁸', '9' to '⁹')

    /** A non-zero value too small for the decimals asked: 3 significant figures, powers of ten below 1e-9. */
    private fun tiny(n: Double): String {
        if (abs(n) < 1e-9) {
            val (m, e) = String.format(Locale.US, "%.2e", n).split('e')
            val mantissa = m.trimEnd('0').trimEnd('.')
            return mantissa + " × 10" + e.toInt().toString().map { superscript.getValue(it) }.joinToString("")
        }
        return BigDecimal.valueOf(n).round(MathContext(3)).stripTrailingZeros().toPlainString()
    }

    private fun allZero(s: String) = s.all { it == '0' || it == '.' || it == ',' || it == '-' }

    /**
     * 1234567.891 -> "1,234,567.89", always [decimals] places, and never "-0.00". A value that rounds
     * to zero shows as "0.00" (right for money and scores); pass [keepTiny] = true to show a tiny
     * non-zero value with 3 significant figures instead ("0.004").
     */
    fun fmt(n: Double, decimals: Int = 2, keepTiny: Boolean = false): String {
        if (n.isNaN() || n.isInfinite()) return "—"
        val s = String.format(Locale.US, "%,.${decimals}f", n)
        if (!allZero(s)) return s
        return if (keepTiny && n != 0.0) tiny(n) else s.removePrefix("-")
    }

    /** Drop needless zeros: 2.50 -> "2.5", 3.0 -> "3". A tiny non-zero value is not shown as 0. */
    fun fmtSmart(n: Double, maxDecimals: Int = 6): String {
        if (n.isNaN() || n.isInfinite()) return "—"
        // Below 1e-12 a value is almost always floating-point noise (0.1 + 0.2 - 0.3), so it shows as 0.
        if (n == 0.0 || abs(n) < 1e-12) return "0"
        if (abs(n) < 1e-9) return tiny(n)
        if (abs(n - n.roundToLong()) < 1e-9 && abs(n) < 1e15) return String.format(Locale.US, "%,d", n.roundToLong())
        val raw = String.format(Locale.US, "%,.${maxDecimals.coerceAtLeast(0)}f", n)
        // Trim zeros only after a decimal point: with no point, "1,200,000,000,000,000" or "1,230" (0 decimals)
        // must keep its zeros.
        val s = if ('.' in raw) raw.trimEnd('0').trimEnd('.') else raw
        return if (allZero(s)) tiny(n) else s
    }

    /** "12.50%", or "—" (no % sign) when there is no number. */
    fun pct(n: Double, decimals: Int = 2) = if (n.isNaN() || n.isInfinite()) "—" else fmt(n, decimals) + "%"

    /**
     * [n] rounded to [decimals] places (halves go up, as Math.round does). A value too large to have any
     * digits at that place (|n × 10^decimals| of 2^52 or more, where every double is a whole number) is
     * returned unchanged; Math.round would otherwise cap it at Long.MAX_VALUE (1e300 became 9.2e16).
     * NaN and infinities come back unchanged instead of becoming 0 or 9.2e16.
     */
    fun round(n: Double, decimals: Int = 2): Double {
        val f = Math.pow(10.0, decimals.toDouble())
        val scaled = n * f
        if (!(abs(scaled) < TWO_POW_52)) return n
        return Math.round(scaled) / f
    }

    private const val TWO_POW_52 = 4503599627370496.0
}

/**
 * Reading one typed line of a list ("Rice, 8,400" or "in, 1,25,000, sales") as fields.
 *
 * Amounts in Pakistan are written with grouping commas, so a plain split(",") would read "8,400" as two
 * fields, 8 and 400. The rule here:
 *  - A comma is a separator when it is followed by a space or anything but a digit, when it does not
 *    follow a digit, or when the field before it does not end in a number ("2026-01-05,500" is a date
 *    then 500; "PC-88231,42000" is PC-88231 then 42000).
 *  - A comma between two digits, where the field so far ends in a number (digits and commas, with an
 *    optional + or -, at the start of the field or after a space), belongs to that number: "Rice, 8,400"
 *    is Rice | 8,400, "in, 1,25,000, sales" is in | 1,25,000 | sales, and "paid 10,000" or "Rs 3,500"
 *    stay one field. The first such comma is kept even when the grouping is wrong ("12,5"), so Num.parse
 *    refuses it with a clear message instead of the line being silently misread as 12 and 5. A later
 *    comma is kept only while the number is still a thousands or lakh grouping, so "48,200,5,000" is
 *    48,200 | 5,000 (a group of one digit cannot follow 48,200).
 *  - Ambiguity: a line written with no space after any comma ("Sugar,2,150") gives no hint whether a
 *    comma between digits groups a number or separates fields; the rule above reads it as Sugar | 2,150.
 *    When the caller says how many fields a line has ([expected]) and that reading has the wrong count
 *    but reading every comma as a separator has the right one, the second reading is used
 *    (Sugar | 2 | 150). A line that has a comma followed by a space anywhere uses ", " between fields,
 *    so its other commas are grouping and are never re-read this way ("Sugar, 2,150" stays Sugar | 2,150).
 *    When both readings fit (an app taking "item, calories" or "item, qty, calories" reads "Roti,2,120"
 *    as 2,120 calories), the rule reading is kept; writing ", " between fields avoids the question.
 *  - With [limit] > 0 there are at most [limit] fields; the last one keeps the rest of the line, commas
 *    and all (for a free-text note at the end).
 * Fields are trimmed. A blank line is one empty field, as with split(",").
 */
object Rows {
    private val numberSoFar = Regex("""(?:^|\s)[+-]?(\d[\d,]*)$""")
    // A whole thousands or lakh grouping, or a lakh grouping still waiting for its last three digits (1,25).
    private val groupingSoFar = Regex("""^(?:\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})*,\d{3}|\d{1,2}(?:,\d{2})+)$""")
    private val spaceAfterComma = Regex(""",\s""")

    fun fields(line: String, expected: Int? = null, limit: Int = 0): List<String> =
        read(line, expected?.let { it..it }, limit, words = false)

    /** As [fields], for an app that accepts any count in [expected] (for example 3..4 with an optional field). */
    fun fields(line: String, expected: IntRange, limit: Int = 0): List<String> = read(line, expected, limit, words = false)

    /**
     * As [fields], but spaces separate fields too, for lines like "2026-11-01 12,345" or "2026-10, 45,000"
     * (empty fields are dropped, as with split(Regex("[\s,]+")) on a trimmed line).
     */
    fun words(line: String, expected: Int? = null): List<String> = read(line, expected?.let { it..it }, 0, words = true)

    private fun read(line: String, expected: IntRange?, limit: Int, words: Boolean): List<String> {
        val grouped = split(line, limit, words, keepNumbers = true)
        if (expected == null || grouped.size in expected || spaceAfterComma.containsMatchIn(line)) return grouped
        val plain = split(line, limit, words, keepNumbers = false)
        return if (plain.size in expected) plain else grouped
    }

    private fun isDigit(c: Char) = c in '0'..'9'

    /** Whether the comma at [comma] (digits on both sides) continues the number that starts the field at [start]. */
    private fun inNumber(line: String, start: Int, comma: Int): Boolean {
        val digits = numberSoFar.find(line.substring(start, comma).trim())?.groupValues?.get(1) ?: return false
        if (',' !in digits) return true
        var end = comma + 1
        while (end < line.length && isDigit(line[end])) end++
        return groupingSoFar.matches(digits + line.substring(comma, end))
    }

    private fun split(line: String, limit: Int, words: Boolean, keepNumbers: Boolean): List<String> {
        val out = ArrayList<String>()
        var start = 0
        var i = 0
        fun cut(end: Int) {
            val f = line.substring(start, end).trim()
            if (!words || f.isNotEmpty()) out += f
            start = end + 1
        }
        while (i < line.length && (limit <= 0 || out.size < limit - 1)) {
            val c = line[i]
            if (c == ',') {
                val betweenDigits = i > 0 && isDigit(line[i - 1]) && i + 1 < line.length && isDigit(line[i + 1])
                if (!(keepNumbers && betweenDigits && inNumber(line, start, i))) cut(i)
            } else if (words && c.isWhitespace()) cut(i)
            i++
        }
        val last = line.substring(start).trim()
        if (!words || last.isNotEmpty()) out += last
        return out
    }
}

object Dates {
    private val iso = Regex("""^(\d{4})-(\d{2})-(\d{2})$""")

    /**
     * Reads YYYY-MM-DD. Years outside [minYear]..[maxYear] (1900 to 2200 unless an app widens them) are
     * refused, so a typo such as 0026 or 2o26 never becomes a date two thousand years away.
     */
    fun parse(value: String?, label: String, minYear: Int = 1900, maxYear: Int = 2200): java.time.LocalDate {
        val m = iso.matchEntire(value?.trim() ?: "") ?: fail("Enter $label as YYYY-MM-DD.")
        val year = m.groupValues[1].toInt()
        if (year !in minYear..maxYear) fail("${sentence(label)} must be between the years $minYear and $maxYear.")
        return try {
            java.time.LocalDate.of(year, m.groupValues[2].toInt(), m.groupValues[3].toInt())
        } catch (e: java.time.DateTimeException) {
            fail("${sentence(label)} is not a real calendar date.")
        }
    }

    fun today(): String = java.time.LocalDate.now().toString()

    fun long(d: java.time.LocalDate): String =
        d.format(java.time.format.DateTimeFormatter.ofPattern("EEEE, d MMMM yyyy", Locale.US))
}
