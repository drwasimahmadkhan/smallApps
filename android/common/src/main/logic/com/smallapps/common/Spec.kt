package com.smallapps.common

import java.text.DecimalFormatSymbols
import java.util.Locale
import kotlin.math.abs
import kotlin.math.roundToLong

/** A problem with what the user typed; shown as a friendly message, never a crash. */
class InputError(message: String) : Exception(message)

fun fail(message: String): Nothing = throw InputError(message)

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
}

object Num {
    /*
     * Number format rule (locale/grouping-aware, without guessing):
     *  - A dot is always the decimal separator and may appear at most once.
     *  - Commas are thousands grouping when every group is valid: the first group has
     *    1-3 digits and does not start with zero, and each later group has exactly 3
     *    digits, e.g. "1,500" -> 1500 and "1,234,567.89" -> 1234567.89.
     *  - A single comma with no dot that is not valid grouping is a decimal comma:
     *    "1,5" -> 1.5 and "12,50" -> 12.5. This also covers "1,50".
     *  - For a single comma without a dot, comma-decimal locales take precedence.
     *    For example, "1,500" is 1.5 in Germany and 1500 in the US.
     *  - Any other comma use (",5", "5,", "1,23,456", "1,50,000", or a comma next to a dot
     *    that is not valid grouping such as "1,50.5") is rejected as malformed.
     */
    private fun parseNumber(raw: String): Double? {
        if (raw.isEmpty()) return null
        if (',' !in raw) return raw.toDoubleOrNull()

        var s = raw
        var sign = ""
        if (s[0] == '+' || s[0] == '-') {
            sign = s.substring(0, 1)
            s = s.substring(1)
        }
        if (s.isEmpty()) return null

        val dot = s.indexOf('.')
        if (dot >= 0 && dot != s.lastIndexOf('.')) return null
        val intPart = if (dot >= 0) s.substring(0, dot) else s
        val fracPart = if (dot >= 0) s.substring(dot + 1) else null
        if (intPart.isEmpty()) return null
        if (!intPart.all { it in '0'..'9' || it == ',' }) return null
        if (fracPart != null && (fracPart.isEmpty() || !fracPart.all { it in '0'..'9' })) return null

        val groups = intPart.split(',')
        if (groups.any { g -> g.isEmpty() || !g.all { it in '0'..'9' } }) return null
        val normalized = when {
            fracPart == null && groups.size == 2 &&
                DecimalFormatSymbols.getInstance(Locale.getDefault(Locale.Category.FORMAT)).decimalSeparator == ',' ->
                groups.joinToString(".")
            isValidGrouping(groups) -> groups.joinToString("") + (fracPart?.let { ".$it" } ?: "")
            fracPart == null && groups.size == 2 -> groups[0] + "." + groups[1]
            else -> return null
        }
        return (sign + normalized).toDoubleOrNull()
    }

    private fun isValidGrouping(groups: List<String>): Boolean {
        if (groups.size < 2) return false
        val first = groups[0]
        if (first.length !in 1..3) return false
        if (first == "0" || (first.length > 1 && first[0] == '0')) return false
        return groups.drop(1).all { it.length == 3 }
    }

    fun parse(value: String?, label: String, min: Double? = null, max: Double? = null, positive: Boolean = false): Double {
        val n = parseNumber(value?.trim().orEmpty()) ?: fail("Enter a valid number for $label.")
        if (n.isNaN() || n.isInfinite()) fail("Enter a valid number for $label.")
        if (positive && n <= 0) fail("$label must be greater than 0.")
        if (min != null && n < min) fail("$label must be at least ${fmtSmart(min)}.")
        if (max != null && n > max) fail("$label must be at most ${fmtSmart(max)}.")
        return n
    }

    fun parseInt(value: String?, label: String, min: Int? = null, max: Int? = null): Int {
        val d = parse(value, label, min?.toDouble(), max?.toDouble())
        if (d != Math.floor(d)) fail("$label must be a whole number.")
        return d.toInt()
    }

    fun optional(value: String?): Double? {
        val raw = value?.trim().orEmpty()
        if (raw.isEmpty()) return null
        val n = parseNumber(raw) ?: fail("Enter a valid number.")
        if (n.isNaN() || n.isInfinite()) fail("Enter a valid number.")
        return n
    }

    /** 1234567.891 -> "1,234,567.89" */
    fun fmt(n: Double, decimals: Int = 2): String =
        if (n.isNaN() || n.isInfinite()) "—" else String.format(Locale.US, "%,.${decimals}f", n)

    /** Drop needless zeros: 2.50 -> "2.5", 3.0 -> "3". */
    fun fmtSmart(n: Double, maxDecimals: Int = 6): String {
        if (n.isNaN() || n.isInfinite()) return "—"
        if (abs(n - n.roundToLong()) < 1e-9 && abs(n) < 1e15) return String.format(Locale.US, "%,d", n.roundToLong())
        val s = String.format(Locale.US, "%,.${maxDecimals}f", n).trimEnd('0').trimEnd('.')
        return if (s == "-0") "0" else s
    }

    fun pct(n: Double, decimals: Int = 2) = fmt(n, decimals) + "%"

    fun round(n: Double, decimals: Int = 2): Double {
        val f = Math.pow(10.0, decimals.toDouble())
        return Math.round(n * f) / f
    }
}

object Dates {
    private val iso = Regex("""^(\d{4})-(\d{2})-(\d{2})$""")

    fun parse(value: String?, label: String): java.time.LocalDate {
        val m = iso.matchEntire(value?.trim() ?: "") ?: fail("Enter $label as YYYY-MM-DD.")
        return try {
            java.time.LocalDate.of(m.groupValues[1].toInt(), m.groupValues[2].toInt(), m.groupValues[3].toInt())
        } catch (e: java.time.DateTimeException) {
            fail("$label is not a real calendar date.")
        }
    }

    fun today(): String = java.time.LocalDate.now().toString()

    fun long(d: java.time.LocalDate): String =
        d.format(java.time.format.DateTimeFormatter.ofPattern("EEEE, d MMMM yyyy", Locale.US))
}
