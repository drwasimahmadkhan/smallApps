package com.smallapps.periodandcycletracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.temporal.ChronoUnit

fun buildSpec() = AppSpec(
    title = "Period & Cycle Tracker",
    tagline = "Private cycle predictions",
    fields = listOf(
        Field("starts", "Start dates of recent periods, one per line", FieldType.MULTILINE, "2026-08-03\n2026-08-31\n2026-09-29\n2026-10-26\n2026-11-24"),
        Field("length", "Days a period usually lasts", default = "5"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val ds = v["starts"].orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, s -> Dates.parse(s, "the date on line ${i + 1}") }.sorted().distinct()
    if (ds.size < 2) fail("Add at least two start dates.")
    val cycles = ds.zipWithNext().map { (a, b) -> ChronoUnit.DAYS.between(a, b) }
    if (cycles.any { it < 15 || it > 90 }) fail("A gap between two dates is under 15 or over 90 days. Check the dates.")
    val avg = Math.round(cycles.takeLast(6).average())
    val len = Num.parseInt(v["length"], "Period length", min = 1, max = 15).toLong()
    val today = Dates.parse(v["today"], "Today")
    var next = ds.last().plusDays(avg)
    while (next.plusDays(len - 1).isBefore(today)) next = next.plusDays(avg)
    val ovulation = next.minusDays(14)
    val day = ChronoUnit.DAYS.between(ds.last(), today) + 1
    val spread = cycles.max() - cycles.min()
    Output(
        items = listOf("Next period around" to Dates.long(next), "Average cycle" to "$avg days",
            "Cycle day today" to if (day in 1..avg + 15) "$day" else "—",
            "Likely fertile days" to "${ovulation.minusDays(5)} to ${ovulation.plusDays(1)}"),
        columns = listOf("Started", "Cycle length"), rows = ds.zipWithNext().map { (a, b) -> listOf(a.toString(), "${ChronoUnit.DAYS.between(a, b)} days") },
        note = (if (day - 1 > avg && day <= avg + 15) "Today is ${day - 1 - avg} days past the expected start; add the start date once your period comes. " else "") +
            (if (spread > 7) "Your cycle length varies by $spread days, so these dates are rougher than usual. " else "") +
            "Predictions are estimates and are not birth control. Android cloud backup is disabled for your cycle data.",
    )
}
