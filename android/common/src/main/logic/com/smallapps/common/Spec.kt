package com.smallapps.common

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
    fun parse(value: String?, label: String, min: Double? = null, max: Double? = null, positive: Boolean = false): Double {
        val n = value?.replace(",", "")?.trim()?.toDoubleOrNull() ?: fail("Enter a valid number for $label.")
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

    fun optional(value: String?): Double? = value?.replace(",", "")?.trim()?.toDoubleOrNull()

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
