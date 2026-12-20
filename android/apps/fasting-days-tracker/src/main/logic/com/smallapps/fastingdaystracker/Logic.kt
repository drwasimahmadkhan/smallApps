package com.smallapps.fastingdaystracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.DayOfWeek
import java.time.LocalDate
import java.time.temporal.ChronoUnit

/** Lines like "2025, 7" or "1446, 7": a year (Gregorian, or Hijri from 1300 to 1500) and the fasts missed in that Ramadan. */
fun parseMissed(text: String?, start: LocalDate): List<Pair<Int, Int>> {
    val rows = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = line.split(Regex("""[\s,:]+""")).filter { it.isNotEmpty() }
        if (p.size != 2) fail("Line ${i + 1}: write the year and the count, like \"2025, 7\".")
        val year = Num.parseInt(p[0], "Year on line ${i + 1}", min = 1300, max = 2200)
        if (year > start.year) fail("Line ${i + 1}: $year is after the start date, so no fasts can be missed in it yet.")
        if (year in 1501..1899) fail("Line ${i + 1}: write the year as a Gregorian year like 2025 or a Hijri year like 1446.")
        year to Num.parseInt(p[1], "Count on line ${i + 1}", min = 0, max = 30)
    }
    if (rows.isEmpty()) fail("Add at least one year with missed fasts.")
    rows.groupBy { it.first }.entries.firstOrNull { it.value.size > 1 }?.let { fail("${it.key} is on more than one line. Write each year once, with its total.") }
    return rows
}

/** Dates not to fast on: lines like "2027-03-10" or a range "2027-02-08 to 2027-03-09". */
fun parseSkips(text: String?): List<ClosedRange<LocalDate>> =
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = line.split(Regex("""\s+to\s+""", RegexOption.IGNORE_CASE))
        if (p.size > 2) fail("Skip line ${i + 1}: write one date, or a range like \"2027-02-08 to 2027-03-09\".")
        val a = Dates.parse(p[0], "the date on skip line ${i + 1}")
        val b = if (p.size == 2) Dates.parse(p[1], "the end date on skip line ${i + 1}") else a
        if (b.isBefore(a)) fail("Skip line ${i + 1}: the end date is before the start date.")
        a..b
    }

fun buildSpec() = AppSpec(
    title = "Fasting Days Tracker",
    tagline = "Missed fasts to make up",
    fields = listOf(
        Field("missed", "Missed fasts: year, count", FieldType.MULTILINE, "2024, 3\n2025, 7\n2026, 5",
            help = "One Ramadan per line, at most 30. A Hijri year such as 1446 also works."),
        Field("done", "Fasts already made up", default = "4"),
        Field("days", "Days you will fast", FieldType.SELECT, "Mondays and Thursdays", listOf("Mondays and Thursdays", "Every day", "Mondays only", "Thursdays only", "Weekends")),
        Field("from", "Start from", FieldType.DATE, Dates.today()),
        Field("skip", "Dates to skip (optional): a date or \"date to date\" per line", FieldType.MULTILINE, "",
            help = "Add Ramadan, the Eid days and any other days you cannot fast. Check the dates with your local calendar."),
    ),
) { v ->
    val start = Dates.parse(v["from"], "Start date")
    val rows = parseMissed(v["missed"], start)
    val skips = parseSkips(v["skip"])
    val total = rows.sumOf { it.second }
    val done = Num.parseInt(v["done"], "Fasts made up", min = 0, max = 10000)
    val left = (total - done).coerceAtLeast(0)
    val pick: (DayOfWeek) -> Boolean = when (v["days"]) {
        "Every day" -> { _ -> true }
        "Mondays only" -> { d -> d == DayOfWeek.MONDAY }
        "Thursdays only" -> { d -> d == DayOfWeek.THURSDAY }
        "Weekends" -> { d -> d == DayOfWeek.SATURDAY || d == DayOfWeek.SUNDAY }
        else -> { d -> d == DayOfWeek.MONDAY || d == DayOfWeek.THURSDAY }
    }
    var d = start; var n = 0; var skipped = 0
    val plan = mutableListOf<String>()
    val perWeek = (1..7).count { pick(DayOfWeek.of(it)) }
    while (n < left) {
        if (pick(d.dayOfWeek)) {
            if (skips.any { d in it }) skipped++ else { n++; if (plan.size < 60) plan += d.toString() }
        }
        if (n < left) d = d.plusDays(1)
        if (d.year > 2200) fail("The plan runs past the year 2200. Fast on more days a week or skip fewer dates.")
    }
    val made = minOf(done, total)
    Output(
        items = listOf("Still to make up" to "$left of $total", "Finish by" to if (left == 0) "All made up" else Dates.long(d),
            "Fasts per week on this plan" to "$perWeek",
            "Weeks needed" to if (left == 0) "0" else Num.fmt((ChronoUnit.DAYS.between(start, d) + 1) / 7.0, 1),
            "Made up so far" to "$made (${Num.pct(if (total == 0) 100.0 else made * 100.0 / total, 0)})",
            "Planned days skipped" to "$skipped"),
        columns = listOf("Year", "Missed"), rows = rows.map { listOf("${it.first}", "${it.second}") },
        text = if (left > 0) "Fasting dates:\n" + plan.joinToString("\n") + if (left > plan.size) "\n… and ${left - plan.size} more" else "" else null,
        note = (if (done > total) "You entered ${done - total} more made-up fasts than missed ones. " else "") +
            "This only counts days. It does not know the Islamic calendar, so add Ramadan and the Eid days to the skip list. " +
            "For rulings, such as fidya, please ask a scholar you trust.",
    )
}
