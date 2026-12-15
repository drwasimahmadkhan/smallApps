package com.smallapps.statisticscalculatormobile

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

data class Stats(
    val n: Int, val sum: Double, val mean: Double, val median: Double, val modes: List<Double>,
    val min: Double, val max: Double, val sampleSd: Double, val popSd: Double,
)

fun parseNumbers(text: String): List<Double> {
    val parts = text.split(Regex("""[\s,;]+""")).filter { it.isNotBlank() }
    if (parts.isEmpty()) fail("Enter some numbers.")
    return parts.map { it.toDoubleOrNull()?.takeIf { d -> d.isFinite() } ?: fail("\"$it\" is not a number.") }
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
    return Stats(n, s.sum(), mean, median, modes, s.first(), s.last(), if (n > 1) Math.sqrt(ss / (n - 1)) else Double.NaN, Math.sqrt(ss / n))
}

fun buildSpec() = AppSpec(
    title = "Statistics Calculator (mobile)",
    tagline = "Mean, median and SD",
    fields = listOf(Field("data", "Numbers (separated by spaces, commas or lines)", FieldType.MULTILINE, "12 15 15 18 20 22 25")),
) { v ->
    val st = stats(parseNumbers(v["data"] ?: ""))
    Output(
        items = listOf(
            "Mean" to Num.fmtSmart(st.mean, 4), "Median" to Num.fmtSmart(st.median, 4),
            "Mode" to if (st.modes.isEmpty()) "No repeated value" else st.modes.joinToString { Num.fmtSmart(it, 4) },
            "Standard deviation (sample)" to Num.fmtSmart(st.sampleSd, 4), "Standard deviation (population)" to Num.fmtSmart(st.popSd, 4),
            "Count" to st.n.toString(), "Sum" to Num.fmtSmart(st.sum, 4), "Range" to "${Num.fmtSmart(st.min, 4)} to ${Num.fmtSmart(st.max, 4)}",
        ),
    )
}
