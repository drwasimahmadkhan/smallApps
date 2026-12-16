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
    ),
) { v ->
    val days = Num.parseInt(v["days"], "Challenge length", min = 1, max = 366)
    val p = plan(Num.parseInt(v["start"], "Day 1 squats", min = 1, max = 1000), Num.parseInt(v["step"], "Daily increase", min = 0, max = 100),
        Num.parseInt(v["rest"], "Rest day", min = 0, max = 30).also { if (it == 1) fail("A rest day every day leaves no training days. Use 0 for no rest days, or 2 or more.") }, days)
    val begin = Dates.parse(v["begin"], "Start date")
    val day = ChronoUnit.DAYS.between(begin, Dates.parse(v["today"], "Today")).toInt() + 1
    val todayText = when { day < 1 -> "Starts in ${1 - day} days"; day > days -> "Finished"; else -> p[day - 1]?.let { "$it squats" } ?: "Rest day" }
    val doneSoFar = p.take((day - 1).coerceIn(0, days)).sumOf { it ?: 0 }
    Output(
        items = listOf("Today" to (if (day in 1..days) "Day $day: " else "") + todayText, "Total squats" to Num.fmtSmart(p.sumOf { it ?: 0 }.toDouble()),
            "Done before today" to Num.fmtSmart(doneSoFar.toDouble()), "Last day" to "${p.lastOrNull { it != null } ?: 0} squats"),
        columns = listOf("Day", "Date", "Target"), rows = p.mapIndexed { i, r -> listOf("${i + 1}", begin.plusDays(i.toLong()).toString(), r?.toString() ?: "Rest") },
        note = "Keep your heels down and knees in line with your toes. Stop if you feel joint pain.",
    )
}
