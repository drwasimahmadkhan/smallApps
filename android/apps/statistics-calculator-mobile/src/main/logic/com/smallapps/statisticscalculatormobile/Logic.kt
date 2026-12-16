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
    val q1: Double, val q3: Double,
)

/** Quartile by linear interpolation between sorted values (Excel QUARTILE.INC, R type 7). */
fun quantile(sorted: List<Double>, p: Double): Double {
    val h = (sorted.size - 1) * p
    val lo = Math.floor(h).toInt()
    val hi = minOf(lo + 1, sorted.size - 1)
    return sorted[lo] + (h - lo) * (sorted[hi] - sorted[lo])
}

fun parseNumbers(text: String): List<Double> {
    val parts = text.split(Regex("""[\s,;]+""")).filter { it.isNotBlank() }
    if (parts.isEmpty()) fail("Enter some numbers.")
    if (parts.size > 100_000) fail("Enter at most 100,000 numbers.")
    return parts.map { Num.parse(it, "The value \"$it\"", min = -1e15, max = 1e15) }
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
    fields = listOf(Field("data", "Numbers (separated by spaces, commas or lines)", FieldType.MULTILINE, "12 15 15 18 20 22 25")),
) { v ->
    val xs = parseNumbers(v["data"] ?: "")
    val st = stats(xs)
    val freq = xs.groupingBy { it }.eachCount().entries.sortedBy { it.key }
    Output(
        items = listOf(
            "Mean" to Num.fmtSmart(st.mean, 4), "Median" to Num.fmtSmart(st.median, 4),
            "Mode" to if (st.modes.isEmpty()) "No repeated value" else st.modes.joinToString { Num.fmtSmart(it, 4) },
            "Standard deviation (sample)" to if (st.n < 2) "Needs 2 or more numbers" else Num.fmtSmart(st.sampleSd, 4), "Standard deviation (population)" to Num.fmtSmart(st.popSd, 4),
            "Count" to st.n.toString(), "Sum" to Num.fmtSmart(st.sum, 4), "Range" to "${Num.fmtSmart(st.min, 4)} to ${Num.fmtSmart(st.max, 4)} (spread ${Num.fmtSmart(st.max - st.min, 4)})",
            "Quartiles Q1 / Q3" to "${Num.fmtSmart(st.q1, 4)} / ${Num.fmtSmart(st.q3, 4)}",
            "Interquartile range" to Num.fmtSmart(st.q3 - st.q1, 4),
        ),
        columns = if (freq.size <= 30) listOf("Value", "Count", "Share") else emptyList(),
        rows = if (freq.size <= 30) freq.map { listOf(Num.fmtSmart(it.key, 4), "${it.value}", Num.pct(it.value * 100.0 / st.n, 1)) } else emptyList(),
        note = "Quartiles use linear interpolation, as Excel's QUARTILE.INC does." + if (freq.size > 30) " The count table is shown only for 30 or fewer different values." else "",
    )
}
