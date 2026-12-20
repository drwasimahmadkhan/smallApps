package com.smallapps.habitbreaker

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.temporal.ChronoUnit

fun buildSpec() = AppSpec(
    title = "Habit Breaker",
    tagline = "Days without a bad habit",
    fields = listOf(
        Field("habit", "Habit you are quitting", FieldType.TEXT, "Smoking"),
        Field("since", "Last time (date)", FieldType.DATE, "2026-10-01"),
        Field("cost", "Money it cost per day (Rs)", default = "450"),
        Field("time", "Minutes it took per day", default = "40"),
        Field("best", "Your longest streak before (days)", default = "21"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val since = Dates.parse(v["since"], "Last time"); val today = Dates.parse(v["today"], "Today")
    if (today.isBefore(since)) fail("The last time is after today.")
    val habit = v["habit"].orEmpty().trim().ifEmpty { "Habit" }
    if (habit.length > 40) fail("Keep the habit's name to 40 characters.")
    val days = ChronoUnit.DAYS.between(since, today)
    val cost = Num.parse(v["cost"], "Money per day", min = 0.0, max = 1e7); val time = Num.parse(v["time"], "Minutes per day", min = 0.0, max = 1440.0)
    val best = Num.parseInt(v["best"], "Longest streak", min = 0, max = 100000)
    // Milestones: set day counts, then each calendar anniversary (1 year, 2 years, ...) of the last time.
    val marks = listOf(1L, 3L, 7L, 14L, 30L, 60L, 90L, 180L, 1000L).map { it to "${dayWord(it)}" } +
        (1..100).map { y -> ChronoUnit.DAYS.between(since, since.plusYears(y.toLong())) to (if (y == 1) "1 year" else "$y years") }
    val next = marks.filter { it.first > days }.minByOrNull { it.first }
    Output(
        items = listOf("$habit-free" to dayWord(days), "Money saved" to Num.fmt(days * cost, 0),
            "Time won back" to "${Num.fmt(days * time / 60, 1)} hours",
            "Next milestone" to (next?.let { (n, name) -> "$name on ${Dates.long(since.plusDays(n))} (${dayWord(n - days)} to go)" } ?: "Past 100 years"),
            "Versus your best" to when { days > best -> "New record"; days == best.toLong() -> "Equal to your best; one more day beats it"; else -> "${dayWord(best - days + 1)} to beat it" },
            "Saving per year if you keep going" to Num.fmt(365 * cost, 0)),
        note = "Slip-ups happen. If one does, set the date again and keep going; the days you already did still count.",
    )
}

fun dayWord(n: Long) = if (n == 1L) "1 day" else "${Num.fmtSmart(n.toDouble())} days"
