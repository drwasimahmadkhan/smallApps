package com.smallapps.squatchallenge

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.temporal.ChronoUnit

/** Day n (1-based) of the plan: rest every [restEvery] days, otherwise the target grows by [step] on each training day. */
fun plan(start: Int, step: Int, restEvery: Int, days: Int): List<Int?> {
    var reps = start; var trained = 0
    return (1..days).map { d ->
        if (restEvery > 0 && d % restEvery == 0) null else { val r = reps + trained * step; trained++; r }
    }
}

/** Day numbers you finished, like "1-4, 6 7". Each must be a training day of the plan and not after [upTo]. */
fun parseDone(text: String?, p: List<Int?>, upTo: Int): Set<Int> {
    val out = sortedSetOf<Int>()
    for (tok in text.orEmpty().split(Regex("""[\s,;]+""")).filter { it.isNotEmpty() }) {
        val m = Regex("""^(\d{1,3})(?:-(\d{1,3}))?$""").matchEntire(tok) ?: fail("Days completed: write day numbers like 1-4, 6 (\"$tok\" is not one).")
        val a = m.groupValues[1].toInt(); val b = m.groupValues[2].ifEmpty { m.groupValues[1] }.toInt()
        if (b < a) fail("Days completed: \"$tok\" goes backwards.")
        for (d in a..b) {
            if (d !in 1..p.size) fail("Days completed: day $d is not in a ${p.size}-day challenge.")
            if (d > upTo) fail("Days completed: day $d is after today (day ${maxOf(upTo, 0)}).")
            if (p[d - 1] == null) fail("Days completed: day $d is a rest day in this plan.")
            out += d
        }
    }
    return out
}

private fun days(n: Int) = if (n == 1) "1 day" else "$n days"

fun buildSpec() = AppSpec(
    title = "Squat Challenge",
    tagline = "30-day challenge tracker",
    fields = listOf(
        Field("start", "Squats on day 1", default = "20"),
        Field("step", "Add each training day", default = "5"),
        Field("rest", "Rest day every (0 for none)", default = "4"),
        Field("days", "Challenge length (days)", default = "30"),
        Field("begin", "Start date", FieldType.DATE, Dates.today()),
        Field("today", "Today", FieldType.DATE, Dates.today()),
        Field("done", "Days completed (like 1-3, 5)", FieldType.TEXT, "", help = "Add each day's number once you finish its squats."),
    ),
) { v ->
    val days = Num.parseInt(v["days"], "Challenge length", min = 1, max = 366)
    val p = plan(Num.parseInt(v["start"], "Day 1 squats", min = 1, max = 1000), Num.parseInt(v["step"], "Daily increase", min = 0, max = 100),
        Num.parseInt(v["rest"], "Rest day", min = 0, max = 30).also { if (it == 1) fail("A rest day every day leaves no training days. Use 0 for no rest days, or 2 or more.") }, days)
    val begin = Dates.parse(v["begin"], "Start date")
    val dayL = ChronoUnit.DAYS.between(begin, Dates.parse(v["today"], "Today")) + 1
    val day = dayL.coerceIn(-100000L, 100000L).toInt()
    val done = parseDone(v["done"], p, day)
    val todayText = when { day < 1 -> "Starts in ${days(1 - day)}"; day > days -> "Finished"; else -> p[day - 1]?.let { "$it squats" + if (day in done) " (done)" else "" } ?: "Rest day" }
    val past = (1 until day.coerceIn(1, days + 1)).filter { p[it - 1] != null }
    val missed = past.filter { it !in done }
    // Streak: completed training days in a row, counting back from today (today only counts once it is done).
    val upTo = (1..day.coerceIn(0, days)).filter { p[it - 1] != null }.reversed().let { if (day in 1..days && p[day - 1] != null && day !in done) it.drop(1) else it }
    val streak = upTo.takeWhile { it in done }.size
    Output(
        items = listOf(
            "Today" to (if (day in 1..days) "Day $day: " else "") + todayText,
            "Completed" to "${days(done.size)}, ${Num.fmtSmart(done.sumOf { p[it - 1] ?: 0 }.toDouble())} squats",
            "Missed training days" to if (missed.isEmpty()) "None" else "${missed.size}: day ${missed.joinToString(", ")}",
            "Current streak" to "${days(streak)} in a row",
            "Planned before today" to Num.fmtSmart(p.take((day - 1).coerceIn(0, days)).sumOf { it ?: 0 }.toDouble()),
            "Whole challenge" to "${Num.fmtSmart(p.sumOf { it ?: 0 }.toDouble())} squats, final target ${p.lastOrNull { it != null } ?: 0}",
        ),
        columns = listOf("Day", "Date", "Target", "Done"),
        rows = p.mapIndexed { i, r ->
            val d = i + 1
            listOf("$d", begin.plusDays(i.toLong()).toString(), r?.toString() ?: "Rest",
                when { r == null -> ""; d in done -> "Yes"; d < day -> "Missed"; d == day -> "Today"; else -> "" })
        },
        note = "Keep your heels down and knees in line with your toes. Stop if you feel joint pain. A missed day keeps its target; you can repeat it before moving on.",
    )
}
