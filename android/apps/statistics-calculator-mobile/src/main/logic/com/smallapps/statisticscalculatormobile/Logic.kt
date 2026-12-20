package com.smallapps.statisticscalculatormobile

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

data class Stats(
    val n: Int, val sum: Double, val mean: Double, val median: Double, val modes: List<Double>,
    val min: Double, val max: Double, val sampleSd: Double, val popSd: Double,
    val q1: Double, val q3: Double,
)

/** Quartile by linear interpolation between sorted values (Excel QUARTILE.INC, R type 7). */
fun quantile(sorted: List<Double>, p: Double): Double {
    val h = (sorted.size - 1) * p
    val lo = Math.floor(h).toInt()
    val hi = minOf(lo + 1, sorted.size - 1)
    return sorted[lo] + (h - lo) * (sorted[hi] - sorted[lo])
}

private val GROUPED = Regex("""^[+-]?(?:\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3})(?:\.\d+)?$""")

/**
 * Values are separated by spaces, new lines, semicolons or a comma followed by a space. A comma between
 * digits is read as thousands or lakh grouping (8,400 or 1,25,000), so "8,400 9,100" is two values,
 * never four. Only when the whole input has no other separator ("1,2,3") does each comma separate values.
 */
fun parseNumbers(text: String): List<Double> {
    val trimmed = text.trim()
    if (trimmed.isEmpty()) fail("Enter some numbers.")
    var parts = trimmed.split(Regex(""",?[\s;]+|,$""")).filter { it.isNotBlank() }
    if (parts.size == 1 && ',' in parts[0]) parts = parts[0].split(',').filter { it.isNotBlank() }
    if (parts.isEmpty()) fail("Enter some numbers.")
    if (parts.size > 100_000) fail("Enter at most 100,000 numbers.")
    return parts.map { p ->
        if (',' in p && !GROUPED.matches(p)) fail("Can't read \"$p\": a comma inside a number must group thousands, like 8,400 or 1,25,000. Put a space after a comma that separates two values.")
        Num.parse(p, "The value \"$p\"", min = -1e15, max = 1e15)
    }
}

fun stats(xs: List<Double>): Stats {
    val s = xs.sorted()
    val n = s.size
    val mean = s.sum() / n
    val median = if (n % 2 == 1) s[n / 2] else (s[n / 2 - 1] + s[n / 2]) / 2
    val counts = s.groupingBy { it }.eachCount()
    val top = counts.values.maxOrNull() ?: 1
    val modes = if (top == 1) emptyList() else counts.filterValues { it == top }.keys.sorted()
    val ss = s.sumOf { (it - mean) * (it - mean) }
    return Stats(n, s.sum(), mean, median, modes, s.first(), s.last(), if (n > 1) Math.sqrt(ss / (n - 1)) else Double.NaN, Math.sqrt(ss / n), quantile(s, 0.25), quantile(s, 0.75))
}

fun buildSpec() = AppSpec(
    title = "Statistics Calculator (mobile)",
    tagline = "Mean, median and SD",
    fields = listOf(
        Field("data", "Numbers (separated by spaces, new lines or \", \")", FieldType.MULTILINE, "12 15 15 18 20 22 25",
            help = "A comma between digits groups thousands: 8,400 is one value. Separate values with a space or \", \"."),
        Field("check", "Value to compare (optional)", default = ""),
        Field("dp", "Decimal places", default = "4"),
    ),
) { v ->
    val xs = parseNumbers(v["data"] ?: "")
    val dp = Num.parseInt(v["dp"], "Decimal places", min = 0, max = 10)
    val check = v["check"]?.takeIf { it.isNotBlank() }?.let { Num.parse(it, "Value to compare", min = -1e15, max = 1e15) }
    val st = stats(xs)
    fun f(x: Double) = Num.fmtSmart(x, dp)
    val freq = xs.groupingBy { it }.eachCount().entries.sortedBy { it.key }
    val compare = check?.let { c ->
        val atOrBelow = xs.count { it <= c } * 100.0 / st.n
        val z = when {
            st.n < 2 -> "needs 2 or more numbers for a z-score"
            st.sampleSd == 0.0 -> "all values are equal, so there is no z-score"
            else -> "z-score ${Num.fmt((c - st.mean) / st.sampleSd, 2)}"
        }
        listOf("Compared with ${f(c)}" to "${Num.pct(atOrBelow, 1)} of values are at or below it; $z")
    } ?: emptyList()
    Output(
        items = listOf(
            "Mean" to f(st.mean), "Median" to f(st.median),
            "Mode" to if (st.modes.isEmpty()) "No repeated value" else st.modes.joinToString { f(it) },
            "Standard deviation (sample)" to if (st.n < 2) "Needs 2 or more numbers" else f(st.sampleSd), "Standard deviation (population)" to f(st.popSd),
            "Count" to st.n.toString(), "Sum" to f(st.sum), "Range" to "${f(st.min)} to ${f(st.max)} (spread ${f(st.max - st.min)})",
            "Quartiles Q1 / Q3" to "${f(st.q1)} / ${f(st.q3)}",
            "Interquartile range" to f(st.q3 - st.q1),
        ) + compare,
        columns = if (freq.size <= 30) listOf("Value", "Count", "Share") else emptyList(),
        rows = if (freq.size <= 30) freq.map { listOf(f(it.key), "${it.value}", Num.pct(it.value * 100.0 / st.n, 1)) } else emptyList(),
        note = "Quartiles use linear interpolation, as Excel's QUARTILE.INC does. The z-score uses the sample standard deviation." +
            if (freq.size > 30) " The count table is shown only for 30 or fewer different values." else "",
    )
}
