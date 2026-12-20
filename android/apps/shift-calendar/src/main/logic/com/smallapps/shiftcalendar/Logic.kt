package com.smallapps.shiftcalendar

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.LocalDate
import java.time.temporal.ChronoUnit

/** Rotation entries read as a day off (any case). */
val OFF_WORDS = setOf("off", "o", "rest", "r", "chutti", "leave", "holiday")

fun parsePattern(s: String?): List<String> {
    val p = s.orEmpty().split(",").map { it.trim() }.filter { it.isNotEmpty() }
    if (p.isEmpty()) fail("Enter the rotation, like D, D, N, N, Off, Off.")
    if (p.size > 60) fail("The rotation is longer than 60 days.")
    return p
}

fun shiftOn(pattern: List<String>, start: LocalDate, day: LocalDate): String =
    pattern[Math.floorMod(ChronoUnit.DAYS.between(start, day), pattern.size.toLong()).toInt()]

fun buildSpec() = AppSpec(
    title = "Shift Calendar",
    tagline = "Work shifts and rotations",
    fields = listOf(
        Field("pattern", "Rotation, comma separated", FieldType.TEXT, "Day, Day, Night, Night, Off, Off"),
        Field("start", "First day of the rotation", FieldType.DATE, "2026-12-01"),
        Field("from", "Show from", FieldType.DATE, Dates.today()),
        Field("days", "Days to show", default = "14"),
        Field("check", "Check a date (optional)", FieldType.TEXT, ""),
    ),
) { v ->
    val pat = parsePattern(v["pattern"]); val start = Dates.parse(v["start"], "the first day")
    val from = Dates.parse(v["from"], "the show-from date"); val n = Num.parseInt(v["days"], "Days to show", min = 1, max = 366)
    val days = (0 until n).map { from.plusDays(it.toLong()) }
    val counts = days.groupingBy { shiftOn(pat, start, it) }.eachCount()
    val off = pat.filter { it.lowercase() in OFF_WORDS }.toSet()
    val nextOff = generateSequence(from) { it.plusDays(1) }.take(pat.size + 1).firstOrNull { shiftOn(pat, start, it) in off }
    val check = v["check"]?.takeIf { it.isNotBlank() }?.let { Dates.parse(it, "the date to check") }
    Output(
        items = listOf("On ${from}" to shiftOn(pat, start, from)) +
            (check?.let { listOf("On $it" to shiftOn(pat, start, it)) } ?: emptyList()) +
            listOf("Next day off" to (nextOff?.let { Dates.long(it) + if (it == from) " (the first day shown)" else "" } ?: "No off day in the rotation"),
                "In these $n days" to counts.entries.sortedBy { pat.indexOf(it.key) }.joinToString(", ") { "${it.value} ${it.key}" }),
        columns = listOf("Date", "Day", "Shift"),
        rows = days.map { listOf(it.toString(), it.dayOfWeek.name.take(3).lowercase().replaceFirstChar { c -> c.uppercase() }, shiftOn(pat, start, it)) },
        note = "Write days off as Off, Rest or Chutti so the app can find your next day off. The rotation repeats from its first day, also before it.",
    )
}
