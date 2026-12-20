package com.smallapps.tripplanner

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.time.temporal.ChronoUnit
import java.util.Locale

/** [time] is minutes after midnight, or null for "any time". */
data class Stop(val day: Int, val time: Int?, val what: String, val cost: Double)

fun parseTime(s: String, label: String): Int {
    val m = Regex("""^(\d{1,2})[:.](\d{2})$""").matchEntire(s) ?: fail("Write $label as 24-hour time, like 09:30, or leave it empty.")
    val h = m.groupValues[1].toInt(); val min = m.groupValues[2].toInt()
    if (h > 23 || min > 59) fail("$label is not a real time of day.")
    return h * 60 + min
}

fun clock(t: Int?) = t?.let { "%02d:%02d".format(it / 60, it % 60) } ?: "Any time"

/** Lines like "2, 09:00, Jeep to Saif-ul-Malook, 8000": day number, time (optional), what, cost in rupees (optional). */
fun parsePlan(text: String?, days: Int): List<Stop> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add at least one plan, like \"1, 09:00, Leave Islamabad, 0\".")
    if (lines.size > 300) fail("Keep the plan to 300 lines or fewer.")
    return lines.mapIndexed { i, line ->
        val p = Rows.fields(line, 3..4)
        if (p.size !in 3..4 || p[2].isEmpty()) fail("Line ${i + 1}: write day, time, what, cost, like \"2, 09:00, Jeep to the lake, 8000\".")
        val day = Num.parseInt(p[0].removePrefix("Day").removePrefix("day").trim(), "The day on line ${i + 1}", min = 1, max = 60)
        if (day > days) fail("Line ${i + 1} is for day $day, but the trip is $days days long.")
        val time = p[1].takeIf { it.isNotEmpty() }?.let { parseTime(it, "The time on line ${i + 1}") }
        val cost = p.getOrNull(3)?.takeIf { it.isNotEmpty() }
            ?.let { Num.parse(it.replace(Regex("""^(?i)rs\.?\s*"""), ""), "The cost on line ${i + 1}", min = 0.0, max = 1e8) } ?: 0.0
        Stop(day, time, p[2], cost)
    }.sortedWith(compareBy({ it.day }, { it.time ?: Int.MAX_VALUE }))
}

private val short = DateTimeFormatter.ofPattern("EEE d MMM", Locale.US)
private val full = DateTimeFormatter.ofPattern("EEEE d MMMM", Locale.US)
private fun rs(n: Double) = "Rs ${Num.fmt(n, 0)}"
private fun dayCount(n: Long) = if (n == 1L) "1 day" else "$n days"

fun buildSpec() = AppSpec(
    title = "Trip Planner",
    tagline = "Itinerary by day",
    fields = listOf(
        Field("start", "First day of the trip", FieldType.DATE, "2026-12-22"),
        Field("days", "Number of days", default = "4"),
        Field("people", "People sharing the cost", default = "4"),
        Field("plan", "Plan: day, time, what, cost (Rs)", FieldType.MULTILINE,
            "1, 06:00, Leave Islamabad by car, 0\n1, 13:00, Lunch at Balakot, 4000\n1, 17:00, Check in at hotel in Naran (3 nights), 36000\n2, 09:00, Jeep to Lake Saif-ul-Malook, 8000\n2, 14:00, Lunch at the lake, 3500\n3, 08:00, Drive to Babusar Top, 0\n3, 19:00, Barbecue dinner, 6000\n4, 10:00, Drive back to Islamabad, 0\n4, , Fuel for the round trip, 20000",
            help = "Leave the time empty for things without a set time, and the cost empty if it is free."),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val start = Dates.parse(v["start"], "the first day")
    val days = Num.parseInt(v["days"], "Number of days", min = 1, max = 60)
    val people = Num.parseInt(v["people"], "People", min = 1, max = 100)
    val plan = parsePlan(v["plan"], days)
    val today = Dates.parse(v["today"], "today")
    val end = start.plusDays(days - 1L)
    fun date(d: Int): LocalDate = start.plusDays(d - 1L)
    val perDay = (1..days).associateWith { d -> plan.filter { it.day == d } }
    val total = plan.sumOf { it.cost }
    val costliest = perDay.maxByOrNull { e -> e.value.sumOf { it.cost } }!!
    val empty = perDay.filter { it.value.isEmpty() }.keys
    val clashes = plan.filter { it.time != null }.groupBy { it.day to it.time }.filter { it.value.size > 1 }
        .map { (k, g) -> "Day ${k.first} ${clock(k.second)}: " + g.joinToString(" and ") { it.what } }
    val toStart = ChronoUnit.DAYS.between(today, start)
    val dayNow = ChronoUnit.DAYS.between(start, today).toInt() + 1
    Output(
        items = listOf(
            "Dates" to "${start.format(short)}${if (start.year != end.year) " ${start.year}" else ""} to ${end.format(short)} ${end.year} (${dayCount(days.toLong())}, ${dayCount(days - 1L).replace("day", "night")})",
            "Trip" to when {
                toStart > 0 -> "Starts in ${dayCount(toStart)}"
                dayNow <= days -> "Day $dayNow today: " + (perDay[dayNow]!!.joinToString("; ") { "${clock(it.time)} ${it.what}" }.ifEmpty { "nothing planned" })
                else -> "Ended ${dayCount(ChronoUnit.DAYS.between(end, today))} ago"
            },
            "Planned cost" to rs(total),
            "Per person" to rs(total / people),
            "Costliest day" to if (total == 0.0) "No costs entered" else "Day ${costliest.key} (${date(costliest.key).format(short)}): ${rs(costliest.value.sumOf { it.cost })}",
            "Days with nothing planned" to empty.joinToString(", ") { "Day $it (${date(it).format(short)})" }.ifEmpty { "None" },
            "Time clashes" to clashes.joinToString("; ").ifEmpty { "None" },
        ),
        text = (1..days).joinToString("\n") { d ->
            "Day $d, ${date(d).format(full)}" + perDay[d]!!.joinToString("") { "\n  ${clock(it.time)} ${it.what}" + if (it.cost > 0) " (${rs(it.cost)})" else "" }
                .ifEmpty { "\n  Free day" }
        },
        columns = listOf("Day", "Date", "Time", "What", "Cost"),
        rows = plan.map { listOf("${it.day}", date(it.day).format(short), clock(it.time), it.what, if (it.cost > 0) Num.fmt(it.cost, 0) else "—") },
    )
}
