package com.smallapps.digitaldetoxtimer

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
import java.util.Locale

data class Session(val date: LocalDate, val minutes: Int, val what: String)

/** "45m", "1h 20m", "2h", or a plain number of minutes. */
fun parseMinutes(s: String, label: String): Int {
    val t = s.trim().lowercase().replace(" ", "")
    // A plain number of minutes, grouped or not ("90", "1,200"); Num.parseInt refuses a bad grouping such as "12,00".
    if (Regex("""^[\d,]+$""").matches(t)) return Num.parseInt(t, "the minutes on ${label.replaceFirstChar { it.lowercase() }}", min = 1, max = 1440)
    val m = Regex("""^(?:(\d{1,2})h)?(?:(\d{1,4})m(?:in)?)?$""").matchEntire(t)
    if (m == null || t.isEmpty()) fail("$label: write the time like 45m, 1h 20m, or 21:00-22:30.")
    val total = m.groupValues[1].ifEmpty { "0" }.toInt() * 60 + m.groupValues[2].ifEmpty { "0" }.toInt()
    if (total <= 0) fail("$label: the time must be more than 0 minutes.")
    if (total > 1440) fail("$label: the time is more than a whole day.")
    return total
}

private fun clock(s: String, label: String): Int {
    val m = Regex("""^(\d{1,2}):(\d{2})$""").matchEntire(s.trim()) ?: fail("$label: write times as 24-hour HH:MM, like 21:00-22:30.")
    val h = m.groupValues[1].toInt(); val mi = m.groupValues[2].toInt()
    if (h > 23 || mi > 59) fail("$label: ${s.trim()} is not a real time.")
    return h * 60 + mi
}

/** "21:00-22:30" -> 90; "23:00-01:00" crosses midnight -> 120 (counted on the start date). */
fun spanMinutes(s: String, label: String): Int {
    val p = s.split("-")
    if (p.size != 2) fail("$label: write a time span like 21:00-22:30.")
    val a = clock(p[0], label); val b = clock(p[1], label)
    if (a == b) fail("$label: the start and end time are the same.")
    return if (b > a) b - a else b + 1440 - a
}

fun parseSessions(text: String?, today: LocalDate): List<Session> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.size > 3000) fail("Keep 3000 lines or fewer.")
    val out = lines.mapIndexed { i, line ->
        // Rows keeps "1,200" (minutes) in one field and the note's own commas as typed.
        val p = Rows.fields(line, 2..3, limit = 3)
        if (p.size < 2) fail("Line ${i + 1}: write date, time away, what you did, like \"2026-12-15, 45m, walk\".")
        val date = Dates.parse(p[0], "the date on line ${i + 1}")
        if (date.isAfter(today)) fail("Line ${i + 1}: $date is after today.")
        val label = "Line ${i + 1}"
        val mins = if (p[1].contains(":")) spanMinutes(p[1], label) else parseMinutes(p[1], label)
        Session(date, mins, p.getOrNull(2).orEmpty().ifEmpty { "Time away" })
    }
    out.groupBy { it.date }.forEach { (d, l) -> if (l.sumOf { it.minutes } > 1440) fail("$d adds up to more than 24 hours. Check for sessions entered twice.") }
    return out
}

fun parseScreen(text: String?, today: LocalDate): Map<LocalDate, Int> {
    val map = LinkedHashMap<LocalDate, Int>()
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.forEachIndexed { i, line ->
        val p = Rows.fields(line, 2)
        if (p.size != 2) fail("Screen time line ${i + 1}: write date, time, like \"2026-12-15, 4h 10m\".")
        val d = Dates.parse(p[0], "the date on screen time line ${i + 1}")
        if (d.isAfter(today)) fail("Screen time line ${i + 1}: $d is after today.")
        if (d in map) fail("Screen time for $d is written twice.")
        map[d] = parseMinutes(p[1], "Screen time line ${i + 1}")
    }
    return map
}

fun hm(m: Int): String = when {
    m == 0 -> "0m"
    m < 60 -> "${m}m"
    m % 60 == 0 -> "${m / 60}h"
    else -> "${m / 60}h ${m % 60}m"
}

fun buildSpec() = AppSpec(
    title = "Digital Detox Timer",
    tagline = "Time away from phone",
    fields = listOf(
        Field("log", "Time away from the phone: date, how long, what you did", FieldType.MULTILINE,
            "2026-12-10, 45m, Morning walk\n2026-12-11, 21:00-22:30, Family dinner, no phones\n2026-12-12, 30m, Reading\n2026-12-13, 1h, Cricket with the kids\n" +
                "2026-12-14, 20m, Reading\n2026-12-15, 22:30-23:45, Reading before sleep\n2026-12-16, 50m, Fajr walk",
            help = "How long: 45m, 1h 20m, or clock times like 21:00-22:30 (after midnight is fine)."),
        Field("screen", "Screen time from Digital Wellbeing (optional): date, time", FieldType.MULTILINE,
            "2026-12-10, 5h 20m\n2026-12-11, 4h 45m\n2026-12-12, 4h 10m\n2026-12-13, 3h 30m\n2026-12-14, 4h\n2026-12-15, 3h 15m",
            help = "Settings > Digital Wellbeing shows each day's screen time. Copy yesterday's in the morning."),
        Field("goal", "Daily goal away from the phone (minutes)", default = "60"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val goal = Num.parseInt(v["goal"], "Daily goal", min = 5, max = 1440)
    val sessions = parseSessions(v["log"], today)
    val screen = parseScreen(v["screen"], today)
    if (sessions.isEmpty() && screen.isEmpty()) fail("Add your first time away, like \"2026-12-15, 45m, walk after Maghrib\".")
    val perDay = sessions.groupBy { it.date }.mapValues { (_, l) -> l.sumOf { it.minutes } }
    fun met(d: LocalDate) = (perDay[d] ?: 0) >= goal
    var streak = 0
    var d = if (met(today)) today else today.minusDays(1)
    while (met(d)) { streak++; d = d.minusDays(1) }
    val week = (6 downTo 0).map { today.minusDays(it.toLong()) }
    val weekMin = week.sumOf { perDay[it] ?: 0 }
    val best = perDay.entries.maxWithOrNull(compareBy<Map.Entry<LocalDate, Int>> { it.value }.thenBy { it.key })
    val byWhat = sessions.filter { !it.date.isBefore(today.minusDays(29)) }.groupBy { it.what.lowercase() }.mapValues { (_, l) -> l.sumOf { it.minutes } to l.first().what }
    val top = byWhat.values.maxByOrNull { it.first }
    fun screenAvg(days: List<LocalDate>) = days.mapNotNull { screen[it] }.let { if (it.isEmpty()) null else it.average() to it.size }
    val s1 = screenAvg(week); val s0 = screenAvg((13 downTo 7).map { today.minusDays(it.toLong()) })
    val tm = perDay[today] ?: 0
    val fmt = DateTimeFormatter.ofPattern("EEE d MMM", Locale.US)
    Output(
        items = listOf(
            "Today away from the phone" to "${hm(tm)} of ${hm(goal)}" + if (tm >= goal) ", goal met" else ", ${hm(goal - tm)} to go",
            "Goal streak" to when {
                streak == 0 -> "0 days"
                !met(today) -> "$streak day${if (streak == 1) "" else "s"} (reach today's goal to keep it)"
                else -> "$streak day${if (streak == 1) "" else "s"}"
            },
            "Last 7 days" to "${hm(weekMin)} in total, ${hm(Math.round(weekMin / 7.0).toInt())} a day, goal met ${week.count { met(it) }} of 7 days",
            "Best day" to (best?.let { "${it.key.format(fmt)}, ${hm(it.value)}" } ?: "—"),
            "Most time on (30 days)" to (top?.let { "${it.second}, ${hm(it.first)}" } ?: "—"),
            "Screen time, last 7 days" to when {
                s1 == null -> "Not logged"
                s0 == null -> "${hm(Math.round(s1.first).toInt())} a day (${s1.second} days logged)"
                else -> "${hm(Math.round(s1.first).toInt())} a day, " + Math.round(s1.first - s0.first).toInt().let { c -> if (c < 0) "down ${hm(-c)} from the week before" else if (c > 0) "up ${hm(c)} from the week before" else "same as the week before" }
            },
        ),
        columns = listOf("Day", "Away", "Goal", "Screen time", "What you did"),
        rows = week.reversed().map { day ->
            listOf(day.format(fmt), hm(perDay[day] ?: 0), if (met(day)) "Met" else "—", screen[day]?.let { hm(it) } ?: "", sessions.filter { it.date == day }.joinToString("; ") { it.what })
        },
        note = "Android does not let this app see your phone use or run a timer, so you note the time yourself. Clock spans that pass midnight count on the day they started.",
    )
}
