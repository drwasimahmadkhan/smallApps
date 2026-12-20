package com.smallapps.bodymeasurementslog

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.LocalDate

data class Entry(val date: LocalDate, val waist: Double, val hips: Double, val chest: Double?)

fun buildSpec() = AppSpec(
    title = "Body Measurements Log",
    tagline = "Chest, waist, hips over time",
    fields = listOf(
        Field("unit", "Unit", FieldType.SELECT, "cm", listOf("cm", "inches")),
        Field("sex", "Waist guide for", FieldType.SELECT, "Woman", listOf("Woman", "Man")),
        Field("log", "Entries: date, waist, hips, chest", FieldType.MULTILINE, "2026-09-01, 88, 104, 96\n2026-10-01, 86, 103, 95\n2026-11-01, 84.5, 102, 95\n2026-12-01, 83, 101.5, 94"),
    ),
) { v ->
    val log = v["log"].orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        if (p.size !in 3..4) fail("Line ${i + 1}: write date, waist, hips (and chest).")
        Entry(Dates.parse(p[0], "the date on line ${i + 1}"), Num.parse(p[1], "Waist on line ${i + 1}", positive = true, max = 400.0), Num.parse(p[2], "Hips on line ${i + 1}", positive = true, max = 400.0),
            p.getOrNull(3)?.let { Num.parse(it, "Chest on line ${i + 1}", positive = true, max = 400.0) })
    }.sortedBy { it.date }
    if (log.isEmpty()) fail("Add at least one entry.")
    val u = v["unit"] ?: "cm"; val cm = if (u == "cm") 1.0 else 2.54
    val first = log.first(); val last = log.last()
    val whr = last.waist / last.hips
    val limit = if (v["sex"] == "Man") 0.90 else 0.85
    // WHO waist guide (cm): women above 80 increased risk, above 88 high; men above 94 and 102.
    val (w1, w2) = if (v["sex"] == "Man") 94.0 to 102.0 else 80.0 to 88.0
    val waistCm = last.waist * cm
    val waistRisk = when { waistCm > w2 -> "high risk (above ${w2.toInt()} cm)"; waistCm > w1 -> "increased risk (above ${w1.toInt()} cm)"; else -> "low risk" }
    val chests = log.mapNotNull { it.chest }
    // Round first, then pick the sign, so a 0.04 change shows "0", not "+0".
    fun change(a: Double, b: Double) = Num.round(b - a, 1).let { c -> (if (c > 0) "+" else "") + Num.fmtSmart(if (c == 0.0) 0.0 else c, 1) } + " $u"
    Output(
        items = listOf("Waist change" to change(first.waist, last.waist), "Hips change" to change(first.hips, last.hips),
            "Waist-to-hip ratio" to "${Num.fmt(whr, 2)} (${if (whr < limit) "below" else "at or above"} ${Num.fmt(limit, 2)})",
            "Waist now" to "${Num.fmtSmart(last.waist, 1)} $u (${Num.fmtSmart(Num.round(waistCm, 1), 1)} cm, $waistRisk)") +
            (if (chests.size >= 2) listOf("Chest change" to change(chests.first(), chests.last())) else emptyList()),
        columns = listOf("Date", "Waist", "Hips", "Chest", "Ratio"),
        rows = log.map { listOf(it.date.toString(), Num.fmtSmart(it.waist, 1), Num.fmtSmart(it.hips, 1), it.chest?.let { c -> Num.fmtSmart(c, 1) } ?: "", Num.fmt(it.waist / it.hips, 2)) },
        note = "Measure in the morning at the same spot each time. The WHO guide uses a waist-to-hip ratio of 0.85 for women and 0.90 for men, and waist sizes of 80/88 cm for women and 94/102 cm for men.",
    )
}
