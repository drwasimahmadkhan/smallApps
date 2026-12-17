package com.smallapps.weightlossgoal

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.LocalDate
import java.time.temporal.ChronoUnit

data class Plan(val weeks: Double, val target: LocalDate, val dailyDeficit: Double)

/** About 7,700 kcal of deficit per kg of body fat. */
fun plan(now: Double, goal: Double, perWeek: Double, start: LocalDate): Plan {
    val weeks = Math.abs(now - goal) / perWeek
    return Plan(weeks, start.plusDays(Math.ceil(weeks * 7).toLong()), perWeek * 7700 / 7)
}

fun buildSpec() = AppSpec(
    title = "Weight Loss Goal",
    tagline = "Target date and weekly progress",
    fields = listOf(
        Field("now", "Current weight (kg)", default = "85"),
        Field("goal", "Goal weight (kg)", default = "75"),
        Field("rate", "Loss per week (kg)", FieldType.SELECT, "0.5", listOf("0.25", "0.5", "0.75", "1")),
        Field("start", "Start date", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val now = Num.parse(v["now"], "Current weight", min = 30.0, max = 350.0)
    val goal = Num.parse(v["goal"], "Goal weight", min = 30.0, max = 350.0)
    if (goal >= now) fail("Goal weight must be lower than your current weight.")
    val rate = Num.parse(v["rate"], "Loss per week", positive = true)
    val start = Dates.parse(v["start"], "Start date")
    val p = plan(now, goal, rate, start)
    val rows = (1..Math.ceil(p.weeks).toInt().coerceAtMost(104)).map { w ->
        listOf("Week $w", start.plusWeeks(w.toLong()).toString(), Num.fmt(Math.max(goal, now - rate * w), 1))
    }
    Output(
        items = listOf("Reach goal by" to Dates.long(p.target), "Time needed" to "${Num.fmt(p.weeks, 1)} weeks", "Daily calorie deficit" to "about ${Num.fmt(p.dailyDeficit, 0)} kcal", "To lose" to "${Num.fmt(now - goal, 1)} kg"),
        columns = listOf("Week", "Date", "Target kg"), rows = rows,
        note = "0.5 to 1 kg a week is the usual safe pace. The calorie figure uses the common rule of thumb of about 7,700 kcal per kg of fat; real loss slows over time, so treat the date as a rough target. " +
            if (ChronoUnit.DAYS.between(start, p.target) > 728) "Only the first two years are listed." else "",
    )
}
