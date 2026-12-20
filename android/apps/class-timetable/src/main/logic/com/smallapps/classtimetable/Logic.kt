package com.smallapps.classtimetable

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail

data class Period(val day: Int, val start: Int, val end: Int, val subject: String, val place: String)

val DAY_NAMES = listOf("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
private val LONG_DAYS = listOf("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")

fun dayIndex(s: String, line: Int): Int {
    val t = s.trim().lowercase()
    val i = LONG_DAYS.indexOfFirst { it.lowercase() == t || it.lowercase().take(3) == t }
    if (i < 0) fail("Line $line: \"$s\" is not a day. Use Mon, Tue, Wed, Thu, Fri, Sat or Sun.")
    return i
}

/** "Mon" -> [0], "Mon-Fri" -> [0..4]. */
fun days(s: String, line: Int): List<Int> {
    val p = s.split("-", "–")
    if (p.size > 2) fail("Line $line: write one day or a range like Mon-Fri.")
    val a = dayIndex(p[0], line); val b = if (p.size == 2) dayIndex(p[1], line) else a
    if (b < a) fail("Line $line: write the day range from the earlier day, like Mon-Fri.")
    return (a..b).toList()
}

private val TIME = Regex("""^(\d{1,2})[:.](\d{2})$""")

fun minutes(s: String?, label: String): Int {
    val m = TIME.matchEntire(s?.trim() ?: "") ?: fail("Enter $label as HH:MM, like 08:15.")
    val h = m.groupValues[1].toInt(); val min = m.groupValues[2].toInt()
    if (h > 23 || min > 59) fail("$label is not a real time of day.")
    return h * 60 + min
}

fun clock(m: Int) = String.format(java.util.Locale.US, "%02d:%02d", m / 60, m % 60)
fun hm(m: Int): String = when { m >= 60 && m % 60 != 0 -> "${m / 60} h ${m % 60} min"; m >= 60 -> "${m / 60} h"; else -> "$m min" }

/** Lines like "Mon, 08:15-09:00, Maths, Room 7" or "Mon-Fri, 08:00-08:15, Assembly". */
fun parseTimetable(text: String?): List<Period> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add a class, like \"Mon, 08:15-09:00, Maths, Room 7\".")
    if (lines.size > 300) fail("Keep the timetable to 300 lines or fewer.")
    return lines.flatMapIndexed { i, line ->
        val n = i + 1
        val p = Rows.fields(line, limit = 4)
        if (p.size < 3 || p[2].isEmpty()) fail("Line $n: write day, start-end, subject (and room or teacher), like \"Mon, 08:15-09:00, Maths, Room 7\".")
        val t = p[1].split("-", "–")
        if (t.size != 2) fail("Line $n: write the time as start-end, like 08:15-09:00.")
        val a = minutes(t[0], "the start time on line $n"); val b = minutes(t[1], "the end time on line $n")
        if (b <= a) fail("Line $n: the class must end after it starts.")
        if (p[2].length > 60) fail("Line $n: keep the subject under 60 characters.")
        days(p[0], n).map { Period(it, a, b, p[2], p.getOrElse(3) { "" }) }
    }.sortedWith(compareBy({ it.day }, { it.start }))
}

fun buildSpec() = AppSpec(
    title = "Class Timetable",
    tagline = "Weekly class schedule",
    fields = listOf(
        Field("table", "Classes: day, start-end, subject, room or teacher", FieldType.MULTILINE,
            "Mon-Fri, 08:00-08:15, Assembly\nMon, 08:15-09:00, Maths, Room 7\nMon, 09:00-09:45, English, Room 7\nMon, 09:45-10:30, Urdu, Room 7\n" +
                "Tue, 08:15-09:00, Physics, Lab 2\nTue, 09:00-09:45, Maths, Room 7\nTue, 09:45-10:30, Islamiat, Room 7\n" +
                "Wed, 08:15-09:00, Maths, Room 7\nWed, 09:00-09:45, Chemistry, Lab 1\nWed, 09:45-10:30, Computer, Lab 3\n" +
                "Thu, 08:15-09:00, English, Room 7\nThu, 09:00-09:45, Maths, Room 7\nThu, 09:45-10:30, Pak Studies, Room 7\n" +
                "Fri, 08:15-09:00, Physics, Lab 2\nFri, 09:00-09:45, Urdu, Room 7",
            help = "Use a range like Mon-Fri for something every day."),
        Field("show", "Show", FieldType.SELECT, "Today", options = listOf("Today") + DAY_NAMES + "Whole week"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
        Field("now", "Time now (optional)", FieldType.TEXT, java.time.LocalTime.now().let { clock(it.hour * 60 + it.minute) }, help = "HH:MM, 24-hour clock."),
    ),
) { v ->
    val all = parseTimetable(v["table"])
    val today = Dates.parse(v["today"], "Today").dayOfWeek.value - 1
    val now = v["now"]?.takeIf { it.isNotBlank() }?.let { minutes(it, "Time now") }
    val clashes = all.flatMapIndexed { i, a -> all.drop(i + 1).filter { it.day == a.day && it.start < a.end && a.start < it.end }.map { a to it } }
    val clashSet = clashes.flatMap { listOf(it.first, it.second) }.toSet()
    val todays = all.filter { it.day == today }
    val current = now?.let { n -> todays.lastOrNull { n >= it.start && n < it.end } }
    val next = now?.let { n -> todays.firstOrNull { it.start > n } }
    val show = v["show"]?.takeIf { it == "Whole week" || it in DAY_NAMES } ?: "Today"
    val shown = when (show) { "Whole week" -> all; "Today" -> todays; else -> all.filter { it.day == DAY_NAMES.indexOf(show) } }
    val shownDay = when (show) { "Whole week" -> null; "Today" -> today; else -> DAY_NAMES.indexOf(show) }
    val bySubject = all.groupBy { it.subject.lowercase() }.values.map { ps -> Triple(ps[0].subject, ps.sumOf { it.end - it.start }, ps.size) }
    val top = bySubject.maxByOrNull { it.second }!!
    fun where(p: Period) = if (p.place.isEmpty()) "" else ", ${p.place}"
    Output(
        items = listOf(
            "Now" to when { now == null -> "Enter the time to see this"; current != null -> "${current.subject} until ${clock(current.end)}${where(current)}"; else -> "No class right now" },
            "Next class today" to when { now == null -> "—"; next != null -> "${next.subject} at ${clock(next.start)}${where(next)}"; else -> "No more classes today" },
            (if (shownDay == null) "Whole week" else "Classes on ${LONG_DAYS[shownDay]}") to
                if (shown.isEmpty()) "No classes" else "${shown.size} ${if (shown.size == 1) "class" else "classes"}, ${clock(shown.minOf { it.start })} to ${clock(shown.maxOf { it.end })}",
            "Class time in a week" to "${hm(all.sumOf { it.end - it.start })} in ${all.size} periods",
            "Most time on" to "${top.first}, ${hm(top.second)} a week (${top.third} periods)",
            "Clashes" to clashes.joinToString("; ") { "${DAY_NAMES[it.first.day]} ${it.first.subject} and ${it.second.subject}" }.ifEmpty { "None" },
        ),
        columns = listOf("Day", "Time", "Subject", "Room / teacher", ""),
        rows = shown.map { p ->
            listOf(DAY_NAMES[p.day], "${clock(p.start)}-${clock(p.end)}", p.subject, p.place,
                when { p in clashSet -> "Clash"; p === current -> "Now"; p === next -> "Next"; else -> "" })
        },
        note = "Now and next are for today's classes. Times are on the 24-hour clock.",
    )
}
