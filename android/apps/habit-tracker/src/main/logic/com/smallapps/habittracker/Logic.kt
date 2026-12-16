package com.smallapps.habittracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.temporal.ChronoUnit

/** marks[k] is the day start + k: Y done, N missed, - rest day (does not break a streak). */
data class Habit(val name: String, val start: LocalDate, val marks: String)

fun parseHabits(text: String?, today: LocalDate): List<Habit> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add at least one habit, like \"Walk 30 minutes, 2026-12-01, YYNY\".")
    if (lines.size > 50) fail("Track 50 habits or fewer.")
    return lines.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        if (p.size !in 2..3 || p[0].isEmpty()) fail("Line ${i + 1}: write habit, start date, then one letter a day (Y done, N missed, - rest), like \"Walk, 2026-12-01, YYNY\".")
        val start = Dates.parse(p[1], "the start date on line ${i + 1}")
        if (start.isAfter(today)) fail("Line ${i + 1}: the start date is after today.")
        val marks = p.getOrElse(2) { "" }.replace(" ", "").uppercase()
        if (marks.any { it !in "YN-" }) fail("Line ${i + 1}: use only Y (done), N (missed) or - (rest day).")
        val allowed = ChronoUnit.DAYS.between(start, today) + 1
        if (marks.length > allowed) fail("Line ${i + 1}: ${marks.length} days marked, but only $allowed days from the start date to today.")
        Habit(p[0], start, marks)
    }
}

/** Days since the last marked day that were not marked, not counting today. */
fun unlogged(h: Habit, today: LocalDate): Long = maxOf(0L, ChronoUnit.DAYS.between(h.start.plusDays(h.marks.length.toLong()), today))

/** Current streak: done days counted back from the last mark; rest days are skipped; a gap before today ends it. */
fun currentStreak(h: Habit, today: LocalDate): Int {
    if (unlogged(h, today) > 0) return 0
    var n = 0
    for (c in h.marks.reversed()) { if (c == 'N') break; if (c == 'Y') n++ }
    return n
}

fun bestStreak(marks: String): Int {
    var best = 0; var run = 0
    for (c in marks) { when (c) { 'Y' -> { run++; best = maxOf(best, run) }; 'N' -> run = 0 } }
    return best
}

fun buildSpec() = AppSpec(
    title = "Habit Tracker",
    tagline = "Daily habits with streaks",
    fields = listOf(
        Field("habits", "Habits: name, start date, one letter a day", FieldType.MULTILINE,
            "Fajr on time, 2026-12-01, YYYNYYYYYYYYYYY\nWalk 30 minutes, 2026-12-05, YY-YNYYYYYY\nRead 10 pages, 2026-12-10, YYYYYYY\nNo sugar, 2026-12-01, YYYYYYNNYYYY",
            help = "Y done, N missed, - rest day. Add one letter at the end each day; the first letter is the start date."),
        Field("today", "Today", FieldType.DATE, Dates.today()),
        Field("goal", "Flag habits done less than (%)", default = "85"),
        Field("days", "Show the last N days", default = "7"),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val habits = parseHabits(v["habits"], today)
    val goal = Num.parse(v["goal"], "Target %", min = 0.0, max = 100.0)
    val days = Num.parseInt(v["days"], "Days to show", min = 1, max = 31)
    data class Row(val h: Habit, val streak: Int, val best: Int, val rate: Double?, val status: String)
    val rows = habits.map { h ->
        val y = h.marks.count { it == 'Y' }; val n = h.marks.count { it == 'N' }
        val gap = unlogged(h, today)
        val todayMarked = ChronoUnit.DAYS.between(h.start, today) < h.marks.length
        val status = when {
            gap > 0 -> "Not marked for ${if (gap == 1L) "1 day" else "$gap days"}"
            !todayMarked -> "Mark today"
            h.marks.last() == 'Y' -> "Done today"
            h.marks.last() == '-' -> "Rest day"
            else -> "Missed today"
        }
        Row(h, currentStreak(h, today), bestStreak(h.marks), if (y + n > 0) y * 100.0 / (y + n) else null, status)
    }
    fun strip(h: Habit) = (days - 1 downTo 0).map { back ->
        val k = ChronoUnit.DAYS.between(h.start, today.minusDays(back.toLong()))
        if (k < 0 || k >= h.marks.length) '·' else h.marks[k.toInt()]
    }.joinToString("")
    val top = rows.maxByOrNull { it.streak }!!
    val best = rows.maxByOrNull { it.best }!!
    val low = rows.filter { it.rate != null && it.rate < goal }
    Output(
        items = listOf(
            "Done today" to "${rows.count { it.status == "Done today" }} of ${rows.size}",
            "Still to mark today" to rows.filter { it.status == "Mark today" || it.status.startsWith("Not marked") }.joinToString(", ") { it.h.name }.ifEmpty { "Nothing" },
            "Longest current streak" to if (top.streak == 0) "No streak running" else "${top.h.name}, ${top.streak} days",
            "Best streak ever" to if (best.best == 0) "None yet" else "${best.h.name}, ${best.best} days",
            "Below ${Num.fmtSmart(goal)}%" to low.joinToString(", ") { it.h.name }.ifEmpty { "None" },
        ),
        columns = listOf("Habit", "Streak", "Best", "Done %", "Last $days days", "Today"),
        rows = rows.map { r -> listOf(r.h.name, "${r.streak}", "${r.best}", r.rate?.let { Num.pct(it, 0) } ?: "—", strip(r.h), r.status) },
        note = "Rest days (-) do not break a streak or count against you. Days you did not mark at all end the streak. · means not marked yet.",
    )
}
