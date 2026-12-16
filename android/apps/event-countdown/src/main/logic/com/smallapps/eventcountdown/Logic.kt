package com.smallapps.eventcountdown

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.LocalDate
import java.time.temporal.ChronoUnit

/** Lines like "Eid, 2027-03-10". "every year" at the end repeats yearly (birthdays). */
data class Event(val name: String, val date: LocalDate, val yearly: Boolean)

fun parseEvents(text: String?): List<Event> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        if (p.size !in 2..3) fail("Line ${i + 1}: write name, YYYY-MM-DD (and optionally: every year).")
        val repeat = p.getOrNull(2)?.lowercase()
        if (repeat != null && repeat !in setOf("every year", "yearly")) fail("Line ${i + 1}: the last part can only be \"every year\".")
        Event(p[0].ifEmpty { "Event ${i + 1}" }, Dates.parse(p[1], "the date on line ${i + 1}"), repeat != null)
    }
    if (out.isEmpty()) fail("Add at least one event.")
    return out
}

fun nextDate(e: Event, today: LocalDate): LocalDate {
    if (!e.yearly || !e.date.isBefore(today)) return e.date   // a yearly event that has not happened yet starts on its own date
    var d = e.date.withYear(today.year)
    if (d.isBefore(today)) d = e.date.withYear(today.year + 1)
    return d
}

fun buildSpec() = AppSpec(
    title = "Event Countdown",
    tagline = "Days left to events",
    fields = listOf(
        Field("events", "Events: name, YYYY-MM-DD", FieldType.MULTILINE, "Exams, 2027-03-01\nAmmi's birthday, 1965-08-20, every year\nNew Year, 2028-01-01"),
        Field("soon", "Coming up means within (days)", default = "30"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val soon = Num.parseInt(v["soon"] ?: "30", "Coming up days", min = 1, max = 3650)
    val list = parseEvents(v["events"]).map { it to nextDate(it, today) }.sortedBy { it.second }
    val rows = list.map { (e, d) ->
        val days = ChronoUnit.DAYS.between(today, d)
        listOf(e.name, d.toString(), when { days == 0L -> "Today"; days < 0 -> "${-days} days ago"; else -> "$days days" }, if (days > 0) "${days / 7} w ${days % 7} d" else "",
            if (e.yearly && d.year > e.date.year) "${d.year - e.date.year} years" else "")
    }
    val next = list.firstOrNull { !it.second.isBefore(today) }
    Output(
        items = listOf("Next" to (next?.let { "${it.first.name}, ${Dates.long(it.second)}" } ?: "Nothing ahead"),
            "Days left" to (next?.let { "${ChronoUnit.DAYS.between(today, it.second)}" } ?: "—"),
            "Within the next $soon days" to "${list.count { ChronoUnit.DAYS.between(today, it.second) in 0..soon.toLong() }}",
            "Already passed" to "${list.count { it.second.isBefore(today) }}"),
        columns = listOf("Event", "Date", "Left", "Weeks", "Turns"), rows = rows,
    )
}
