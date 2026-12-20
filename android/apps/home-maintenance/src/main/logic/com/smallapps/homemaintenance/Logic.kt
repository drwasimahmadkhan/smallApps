package com.smallapps.homemaintenance

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.temporal.ChronoUnit

/** A repeat interval such as "6 months" or "2 weeks". */
data class Every(val n: Int, val unit: String) {
    fun after(d: LocalDate): LocalDate = when (unit) {
        "day" -> d.plusDays(n.toLong()); "week" -> d.plusWeeks(n.toLong()); "month" -> d.plusMonths(n.toLong()); else -> d.plusYears(n.toLong())
    }
    fun perYear(): Double = when (unit) { "day" -> 365.0 / n; "week" -> 52.0 / n; "month" -> 12.0 / n; else -> 1.0 / n }
    fun text() = "$n $unit" + if (n == 1) "" else "s"
}

fun parseEvery(s: String, label: String): Every {
    val m = Regex("""^(?:every\s+)?(\d{1,4})\s*(d|days?|w|weeks?|m|months?|y|years?)$""", RegexOption.IGNORE_CASE).matchEntire(s.trim())
        ?: fail("$label: write how often, like \"6 months\", \"2 weeks\" or \"1 year\".")
    val unit = when (m.groupValues[2].lowercase().first()) { 'd' -> "day"; 'w' -> "week"; 'm' -> "month"; else -> "year" }
    val n = m.groupValues[1].toInt()
    val max = mapOf("day" to 3650, "week" to 520, "month" to 120, "year" to 10).getValue(unit)
    if (n < 1 || n > max) fail("$label: the interval must be from 1 to $max ${unit}s.")
    return Every(n, unit)
}

data class Job(val name: String, val last: LocalDate, val every: Every, val cost: Double) { val due get() = every.after(last) }

/** Lines like "AC service, 2026-04-10, 6 months, 3500": job, last done, how often, cost in rupees (optional). */
fun parseJobs(text: String?, today: LocalDate): List<Job> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.fields(line, 3..4)
        if (p.size !in 3..4 || p[0].isEmpty()) fail("Line ${i + 1}: write job, date last done, how often, cost, like \"AC service, 2026-04-10, 6 months, 3500\".")
        val last = Dates.parse(p[1], "the date on line ${i + 1}")
        if (last.isAfter(today)) fail("Line ${i + 1}: the last done date is after today.")
        Job(p[0], last, parseEvery(p[2], "Line ${i + 1}"),
            p.getOrNull(3)?.takeIf { it.isNotEmpty() }?.let { Num.parse(it.removePrefix("Rs").trim(), "Cost on line ${i + 1}", min = 0.0, max = 1e8) } ?: 0.0)
    }
    if (out.isEmpty()) fail("Add at least one job, like \"AC service, 2026-04-10, 6 months, 3500\".")
    return out.sortedBy { it.due }
}

private fun days(n: Long) = "$n day" + if (n == 1L) "" else "s"

fun buildSpec() = AppSpec(
    title = "Home Maintenance",
    tagline = "Service reminders for appliances",
    fields = listOf(
        Field("jobs", "Jobs: name, last done, how often, cost (Rs)", FieldType.MULTILINE,
            "AC service, 2026-04-10, 6 months, 3500\nWater tank cleaning, 2026-07-01, 6 months, 4000\nUPS battery water check, 2026-11-20, 1 month, 0\n" +
                "Geyser service, 2025-11-15, 1 year, 2500\nWater filter cartridges, 2026-10-01, 3 months, 1800\nSolar panel cleaning, 2026-11-15, 1 month, 1000\n" +
                "Generator oil change, 2026-08-20, 6 months, 2200\nFire extinguisher refill, 2026-03-01, 1 year, 1500",
            help = "When a job is done, change its date to the day it was done. Write amounts without commas."),
        Field("ahead", "Show jobs due within (days)", default = "30"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val ahead = Num.parseInt(v["ahead"], "Days ahead", min = 1, max = 365)
    val jobs = parseJobs(v["jobs"], today)
    val late = jobs.filter { it.due.isBefore(today) }
    val soon = jobs.filter { ChronoUnit.DAYS.between(today, it.due) in 0..ahead.toLong() }
    val next = jobs.firstOrNull { !it.due.isBefore(today) }
    val yearly = jobs.sumOf { it.cost * it.every.perYear() }
    Output(
        items = listOf(
            "Overdue" to if (late.isEmpty()) "Nothing" else late.joinToString(", ") { "${it.name} (${days(ChronoUnit.DAYS.between(it.due, today))})" },
            "Due in the next $ahead days" to if (soon.isEmpty()) "Nothing" else soon.joinToString(", ") { "${it.name} (${it.due})" },
            "Money needed now" to "Rs ${Num.fmt((late + soon).sumOf { it.cost }, 0)} for ${(late + soon).size} job${if ((late + soon).size == 1) "" else "s"} overdue or due soon",
            "Next due" to (next?.let { "${it.name}, ${Dates.long(it.due)}" } ?: "Nothing ahead"),
            "Yearly upkeep" to "Rs ${Num.fmt(yearly, 0)} (about Rs ${Num.fmt(yearly / 12, 0)} a month)",
        ),
        columns = listOf("Job", "Last done", "Every", "Next due", "Status", "Cost"),
        rows = jobs.map { j ->
            val d = ChronoUnit.DAYS.between(today, j.due)
            listOf(j.name, j.last.toString(), j.every.text(), j.due.toString(), when { d < 0 -> "${days(-d)} late"; d == 0L -> "Due today"; else -> "in ${days(d)}" }, Num.fmt(j.cost, 0))
        },
        note = "Book AC servicing in March or April before the summer rush, and geysers in October before winter. " +
            "The app shows what is due as of the date above; it does not send alarms, so check it at the start of each month.",
    )
}
