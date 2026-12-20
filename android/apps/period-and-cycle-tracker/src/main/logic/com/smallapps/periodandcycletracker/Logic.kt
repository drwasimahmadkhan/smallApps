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
    val lines = v["starts"].orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.size > 200) fail("Keep the list to 200 dates or fewer.")
    val ds = lines.mapIndexed { i, s -> Dates.parse(s, "the date on line ${i + 1}") }.sorted().distinct()
    if (ds.size < 2) fail("Add at least two start dates.")
    val len = Num.parseInt(v["length"], "Period length", min = 1, max = 15).toLong()
    val today = Dates.parse(v["today"], "Today")
    if (ds.last().isAfter(today)) fail("A start date (${ds.last()}) is after today.")
    val cycles = ds.zipWithNext().map { (a, b) -> ChronoUnit.DAYS.between(a, b) }
    if (cycles.any { it < 15 || it > 90 }) fail("A gap between two dates is under 15 or over 90 days. Check the dates.")
    // The average of the last six cycles, rounded to whole days.
    val avg = Math.round(cycles.takeLast(6).average())
    val day = ChronoUnit.DAYS.between(ds.last(), today) + 1
    val due = ds.last().plusDays(avg)
    val late = day - 1 - avg                    // days past the expected start
    // Up to 15 days late, the expected date stands; later than that, a start was probably not logged, so look ahead.
    var next = due
    if (late > 15) while (next.plusDays(len - 1).isBefore(today)) next = next.plusDays(avg)
    val ovulation = next.minusDays(14)
    val spread = cycles.max() - cycles.min()
    Output(
        items = listOf("Next period around" to Dates.long(next) + if (late in 1..15) " ($late days late)" else "",
            "Average cycle" to "$avg days",
            "Cycle day today" to if (day in 1..avg + 15) "$day" else "—",
            "Period expected to end" to Dates.long(next.plusDays(len - 1)),
            "Likely fertile days" to "${ovulation.minusDays(5)} to ${ovulation.plusDays(1)}",
            "Shortest and longest cycle" to "${cycles.min()} and ${cycles.max()} days"),
        columns = listOf("Started", "Cycle length"), rows = ds.zipWithNext().map { (a, b) -> listOf(a.toString(), "${ChronoUnit.DAYS.between(a, b)} days") },
        note = (if (late in 1..15) "Today is $late days past the expected start; add the start date once your period comes. " else "") +
            (if (late > 15) "No start has been logged for ${day - 1} days, so the next date is projected from your average cycle. " else "") +
            (if (spread > 7) "Your cycle length varies by $spread days, so these dates are rougher than usual. " else "") +
            "Fertile days assume ovulation about 14 days before the next period (the usual textbook estimate). Predictions are estimates and are not birth control. Android cloud backup is disabled for your cycle data.",
    )
}
