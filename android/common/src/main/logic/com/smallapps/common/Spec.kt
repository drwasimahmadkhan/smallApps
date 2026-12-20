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
        if (min != null && n < min) fail("${sentence(label)} must be at least ${fmtSmart(min)}.")
        if (max != null && n > max) fail("${sentence(label)} must be at most ${fmtSmart(max)}.")
        return n
    }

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
        val s = String.format(Locale.US, "%,.${maxDecimals}f", n).trimEnd('0').trimEnd('.')
        return if (allZero(s)) tiny(n) else s
    }

    /** "12.50%", or "—" (no % sign) when there is no number. */
    fun pct(n: Double, decimals: Int = 2) = if (n.isNaN() || n.isInfinite()) "—" else fmt(n, decimals) + "%"

    fun round(n: Double, decimals: Int = 2): Double {
        val f = Math.pow(10.0, decimals.toDouble())
        return Math.round(n * f) / f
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
