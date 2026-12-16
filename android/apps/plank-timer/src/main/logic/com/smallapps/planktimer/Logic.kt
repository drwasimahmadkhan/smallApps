package com.smallapps.planktimer

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.time.temporal.ChronoUnit
import java.util.Locale

/** "45", "45s" or "1:05" to seconds. */
fun parseSecs(s: String, label: String): Int {
    val t = s.trim().lowercase().removeSuffix("s").trim()
    val m = Regex("""^(?:(\d{1,2}):)?(\d{1,4})$""").matchEntire(t) ?: fail("$label: write seconds like 45, or minutes and seconds like 1:05.")
    if (m.groupValues[1].isNotEmpty() && m.groupValues[2].length != 2) fail("$label: write minutes and seconds like 1:05.")
    val secs = m.groupValues[1].ifEmpty { "0" }.toInt() * 60 + m.groupValues[2].toInt()
    if (m.groupValues[1].isNotEmpty() && m.groupValues[2].toInt() > 59) fail("$label: seconds after the colon must be 00 to 59.")
    if (secs < 1 || secs > 3600) fail("$label: a hold must be from 1 second to 60 minutes.")
    return secs
}

fun mss(s: Int) = "${s / 60}:${String.format(Locale.US, "%02d", s % 60)}"

data class Session(val date: LocalDate, val holds: List<Int>) { val best get() = holds.max() }

/** Lines like "2026-12-14, 1:05, 55, 45": date, then each hold in that session. */
fun parseLog(text: String?, today: LocalDate): List<Session> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }.filter { it.isNotEmpty() }
        if (p.size < 2) fail("Line ${i + 1}: write date, then each hold, like \"2026-12-14, 1:05, 55, 45\".")
        if (p.size > 21) fail("Line ${i + 1}: more than 20 holds in one session.")
        val d = Dates.parse(p[0], "the date on line ${i + 1}")
        if (d.isAfter(today)) fail("Line ${i + 1}: the date is after today.")
        Session(d, p.drop(1).map { parseSecs(it, "Line ${i + 1}") })
    }
    if (out.isEmpty()) fail("Add at least one session, like \"2026-12-14, 45\".")
    // Two lines on one date are one session.
    return out.groupBy { it.date }.map { (d, l) -> Session(d, l.flatMap { it.holds }) }.sortedBy { it.date }
}

/** Next target: best plus about 10%, rounded to 5 s, at least 5 s more; not past the goal until it is reached. */
fun nextTarget(best: Int, goal: Int): Int {
    val t = best + Math.max(5, Math.round(best * 0.1 / 5).toInt() * 5)
    return if (best < goal) Math.min(t, goal) else t
}

private fun time(s: Int) = if (s < 60) "$s s" else if (s < 3600) "${s / 60} min${if (s % 60 > 0) " ${s % 60} s" else ""}" else "${s / 3600} h ${(s % 3600) / 60} min"
private val dayFmt = DateTimeFormatter.ofPattern("EEE d MMM", Locale.US)

fun buildSpec() = AppSpec(
    title = "Plank Timer",
    tagline = "Plank holds with progress",
    fields = listOf(
        Field("log", "Sessions: date, holds (seconds or m:ss)", FieldType.MULTILINE,
            "2026-11-23, 30, 25, 20\n2026-11-26, 35, 30, 25\n2026-11-30, 40, 32, 30\n2026-12-03, 45, 40, 35\n2026-12-07, 50, 45, 40\n2026-12-10, 55, 45, 40\n2026-12-14, 1:05, 55, 45",
            help = "Time each hold with your phone's stopwatch, then add the session here."),
        Field("goal", "Goal hold (m:ss)", FieldType.TEXT, "2:00"),
        Field("sets", "Holds per session", FieldType.SELECT, "3", listOf("1", "2", "3", "4", "5")),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val goal = parseSecs(v["goal"].orEmpty(), "Goal")
    val sets = Num.parseInt(v["sets"], "Holds per session", min = 1, max = 5)
    val log = parseLog(v["log"], today)
    val pb = log.maxBy { it.best }
    val first = log.first(); val last = log.last()
    val target = nextTarget(pb.best, goal)
    val easy = Math.max(5, Math.round(target * 0.8 / 5).toInt() * 5)
    val span = ChronoUnit.DAYS.between(first.date, last.date)
    val gain = last.best - first.best
    val perDay = if (span > 0 && log.size > 1) gain.toDouble() / span else null
    val reached = pb.best >= goal
    val recent = log.filter { !it.date.isBefore(today.minusDays(6)) }.size
    val since = ChronoUnit.DAYS.between(last.date, today)
    Output(
        items = listOf(
            "Personal best" to "${mss(pb.best)} (${pb.date})",
            "Next session" to mss(target) + if (sets > 1) ", then ${sets - 1} x ${mss(easy)}, with 60 s rest between" else "",
            "Progress to goal" to if (reached) "Goal of ${mss(goal)} reached; set a new goal or try a harder plank" else "${Num.fmt(pb.best * 100.0 / goal, 0)}% of ${mss(goal)}",
            "Improvement" to if (perDay == null) "Log another session on a later day to see progress" else
                "${if (gain >= 0) "+" else "-"}${Math.abs(gain)} s since ${first.date} (about ${Num.fmtSmart(Num.round(perDay * 7, 0))} s a week)",
            "Goal estimate" to when {
                reached -> "Done"
                perDay == null || perDay <= 0 -> "Not at the current pace"
                else -> "About ${Dates.long(last.date.plusDays(Math.ceil((goal - last.best) / perDay).toLong().coerceAtMost(3650)))} at this pace"
            },
            "Sessions in the last 7 days" to "$recent; last one ${if (since == 0L) "today" else "$since day${if (since == 1L) "" else "s"} ago"}",
            "Total time held" to "${time(log.sumOf { it.holds.sum() })} over ${log.size} session${if (log.size == 1) "" else "s"}",
        ),
        text = log.takeLast(30).joinToString("\n") { "${it.date.format(dayFmt)}  ${"#".repeat((it.best / 5).coerceAtMost(40)).padEnd(Math.min(40, Math.max(goal, pb.best) / 5))}  ${mss(it.best)}" },
        columns = listOf("Date", "Best", "Holds", "Total"),
        rows = log.reversed().map { listOf(it.date.toString(), mss(it.best), it.holds.joinToString(", ") { h -> mss(h) }, time(it.holds.sum())) },
        note = "Keep a straight line from head to heels and stop if your lower back hurts. Two or three sessions a week with a rest day between is plenty. " +
            "Past about 2 minutes, a harder plank (one leg up, side plank) helps more than holding longer.",
    )
}
