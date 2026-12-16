package com.smallapps.bloodpressurediary

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.LocalDate

data class Bp(val date: LocalDate, val sys: Int, val dia: Int, val pulse: Int?)

/** Category by the 2017 ACC/AHA table; the higher of the two numbers decides. */
fun category(sys: Int, dia: Int): String = when {
    sys > 180 || dia > 120 -> "Very high (seek care now)"
    sys >= 140 || dia >= 90 -> "High, stage 2"
    sys >= 130 || dia >= 80 -> "High, stage 1"
    sys >= 120 -> "Elevated"
    else -> "Normal"
}

/** Lines like "2026-12-01 128/82 72" (date, top/bottom, pulse optional). */
fun parseBp(text: String?): List<Bp> {
    val re = Regex("""^(\S+)\s+(\d{2,3})\s*/\s*(\d{2,3})(?:\s+(\d{2,3}))?$""")
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val m = re.matchEntire(line) ?: fail("Line ${i + 1}: write the date and reading, like \"2026-12-01 128/82 72\".")
        val s = m.groupValues[2].toInt(); val d = m.groupValues[3].toInt()
        if (s !in 60..260 || d !in 30..160 || d >= s) fail("Line ${i + 1}: $s/$d doesn't look like a blood pressure reading.")
        val pulse = m.groupValues[4].takeIf { it.isNotEmpty() }?.toInt()
        if (pulse != null && pulse !in 30..220) fail("Line ${i + 1}: a pulse of $pulse doesn't look right.")
        Bp(Dates.parse(m.groupValues[1], "the date on line ${i + 1}"), s, d, pulse)
    }.sortedBy { it.date }
    if (out.isEmpty()) fail("Add at least one reading.")
    return out
}

fun buildSpec() = AppSpec(
    title = "Blood Pressure Diary",
    tagline = "Readings with category and trend",
    fields = listOf(
        Field("log", "Readings: date top/bottom pulse", FieldType.MULTILINE, "2026-12-01 136/86 78\n2026-12-04 132/84 74\n2026-12-08 128/82 72\n2026-12-12 126/80 70\n2026-12-15 124/79 71"),
        Field("last", "Average of the last readings", default = "7"),
    ),
) { v ->
    val all = parseBp(v["log"])
    val n = Num.parseInt(v["last"], "Number of readings", min = 1, max = 365)
    val recent = all.takeLast(n)
    val s = recent.map { it.sys }.average(); val d = recent.map { it.dia }.average()
    val half = all.size / 2
    val trend = if (all.size < 4) "Need 4 readings" else {
        val a = all.take(half).map { it.sys }.average(); val b = all.takeLast(half).map { it.sys }.average()
        when { b - a <= -3 -> "Going down"; b - a >= 3 -> "Going up"; else -> "Steady" }
    }
    val pulses = recent.mapNotNull { it.pulse }
    Output(
        items = listOf("Average of the last ${recent.size}" to "${Math.round(s)}/${Math.round(d)}", "Category" to category(Math.round(s).toInt(), Math.round(d).toInt()), "Trend (top number)" to trend) +
            (if (pulses.isNotEmpty()) listOf("Average pulse" to "${Math.round(pulses.average())}") else emptyList()),
        columns = listOf("Date", "Reading", "Pulse", "Category"),
        rows = all.map { listOf(it.date.toString(), "${it.sys}/${it.dia}", it.pulse?.toString() ?: "", category(it.sys, it.dia)) },
        note = "This diary doesn't diagnose. Sit quietly for 5 minutes before measuring, and share the log with your doctor. A reading above 180/120 with chest pain, breathlessness or weakness needs emergency care.",
    )
}
