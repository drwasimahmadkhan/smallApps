package com.smallapps.savingsgoals

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.LocalDate
import java.time.temporal.ChronoUnit

data class Goal(val name: String, val target: Double, val saved: Double, val by: LocalDate)

/** Lines like "Laptop, 150000, 40000, 2027-06-01" (name, target, saved so far, target date). */
fun parseGoals(text: String?): List<Goal> {
    val out = text.orEmpty().lines().withIndex().filter { it.value.isNotBlank() }.map { (i, line) ->
        val p = Rows.fields(line.trim(), 4)
        if (p.size != 4) fail("Line ${i + 1}: write name, target, saved so far, YYYY-MM-DD.")
        Goal(p[0].ifEmpty { "Goal ${i + 1}" }, Num.parse(p[1], "Target on line ${i + 1}", positive = true, max = 1e12), Num.parse(p[2], "Saved on line ${i + 1}", min = 0.0, max = 1e12),
            Dates.parse(p[3], "the date on line ${i + 1}"))
    }
    if (out.isEmpty()) fail("Add at least one goal.")
    return out
}

fun buildSpec() = AppSpec(
    title = "Savings Goals",
    tagline = "Multiple goals with progress",
    fields = listOf(
        Field("goals", "Goals: name, target, saved, by date", FieldType.MULTILINE, "Laptop, 150000, 40000, 2027-06-01\nEmergency fund, 300000, 120000, 2027-12-31\nUmrah, 450000, 50000, 2028-02-01"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val gs = parseGoals(v["goals"])
    // A goal due today still counts (save the rest now); only a date before today has passed.
    fun daysLeft(g: Goal) = ChronoUnit.DAYS.between(today, g.by)
    fun perMonth(g: Goal): Double? {
        val left = (g.target - g.saved).coerceAtLeast(0.0)
        if (left == 0.0 || daysLeft(g) < 0) return null
        return left / maxOf(daysLeft(g) / 30.4375, 1.0)
    }
    val rows = gs.map { g ->
        val left = (g.target - g.saved).coerceAtLeast(0.0)
        val months = daysLeft(g) / 30.4375
        // An unfinished goal never shows 100% (99.6% would round up).
        val done = if (left > 0) minOf(99.0, g.saved / g.target * 100) else 100.0
        listOf(g.name, Num.pct(done, 0), Num.fmt(left, 0), if (months > 0) Num.fmt(months, 1) else "0",
            when { left == 0.0 -> "Done"; daysLeft(g) < 0 -> "Date passed"; else -> Num.fmt(perMonth(g)!!, 0) })
    }
    val monthly = gs.sumOf { perMonth(it) ?: 0.0 }
    val passed = gs.filter { it.target > it.saved && daysLeft(it) < 0 }.map { it.name }
    Output(
        items = listOf("Saved in all" to Num.fmt(gs.sumOf { it.saved }, 0), "Still needed" to Num.fmt(gs.sumOf { (it.target - it.saved).coerceAtLeast(0.0) }, 0),
            "Save per month for all" to Num.fmt(monthly, 0)),
        columns = listOf("Goal", "Done", "Left", "Months left", "Per month"), rows = rows,
        note = (if (passed.isEmpty()) "" else "Not in the monthly total because the date has passed: ${passed.joinToString(", ")}. Set a new date for them. ") +
            "Per month spreads what is left evenly up to each date (a month is 30.4 days); a goal due within a month needs all of it now.",
    )
}
