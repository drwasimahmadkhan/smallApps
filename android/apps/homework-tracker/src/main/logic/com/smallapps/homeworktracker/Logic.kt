package com.smallapps.homeworktracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.temporal.ChronoUnit

data class Work(val subject: String, val task: String, val due: LocalDate, val hours: Double, val pct: Double, val submitted: Boolean, val line: Int) {
    val left: Double get() = if (submitted) 0.0 else hours * (100 - pct) / 100
}

/** Lines like "Maths, Exercise 5.3, 2026-12-18, 2, 50%": subject, task, due date, hours it needs, share done; "submitted" once handed in. */
fun parseWork(text: String?): List<Work> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add an assignment, like \"Maths, Exercise 5.3, 2026-12-18, 2\".")
    if (lines.size > 300) fail("Keep the list to 300 assignments or fewer.")
    return lines.mapIndexed { i, line ->
        val n = i + 1
        val p = line.split(",").map { it.trim() }
        if (p.size < 3 || p[0].isEmpty() || p[1].isEmpty()) fail("Line $n: write subject, task, due date (and hours, % done), like \"Maths, Exercise 5.3, 2026-12-18, 2\".")
        val due = Dates.parse(p[2], "the due date on line $n")
        var hours: Double? = null; var pct: Double? = null; var submitted = false
        for (x in p.drop(3).filter { it.isNotEmpty() }) {
            val low = x.lowercase()
            when {
                low in setOf("submitted", "done", "handed in") -> submitted = true
                x.endsWith("%") -> { if (pct != null) fail("Line $n: give the % done only once."); pct = Num.parse(x.dropLast(1), "% done on line $n", min = 0.0, max = 100.0) }
                else -> { if (hours != null) fail("Line $n: \"$x\" is extra. Write hours once, then % done, like \"2, 50%\"."); hours = Num.parse(low.removeSuffix("hours").removeSuffix("h").trim(), "Hours on line $n", positive = true, max = 200.0) }
            }
        }
        val share = pct ?: 0.0
        Work(p[0], p[1], due, hours ?: 1.0, share, submitted || share >= 100.0, i)
    }
}

/**
 * The hours a day you need so every assignment is finished the day before it is due (homework is handed in in class).
 * For each due date, all work due by then is divided by the days left before it; overdue and due-today work must be done today.
 * Returns the busiest rate and the due date that sets it.
 */
fun pace(work: List<Work>, today: LocalDate): Pair<Double, LocalDate>? {
    var sum = 0.0; var best: Pair<Double, LocalDate>? = null
    for (w in work.filter { !it.submitted }.sortedBy { it.due }) {
        sum += w.left
        val rate = sum / maxOf(1L, ChronoUnit.DAYS.between(today, w.due))
        if (best == null || rate > best.first + 1e-9) best = rate to w.due
    }
    return best
}

private fun h(x: Double) = "${Num.fmtSmart(Num.round(x, 1))} h"

fun buildSpec() = AppSpec(
    title = "Homework Tracker",
    tagline = "Assignments and due dates",
    fields = listOf(
        Field("list", "Assignments: subject, task, due date, hours needed, % done", FieldType.MULTILINE,
            "Maths, Exercise 5.3 all questions, 2026-12-18, 2, 50%\nEnglish, Essay on My Hometown, 2026-12-21, 3\nPhysics, Numericals chapter 4, 2026-12-17, 1.5\n" +
                "Urdu, Mazmoon on Allama Iqbal, 2026-12-15, 2\nChemistry, Lab journal, 2026-12-14, 1, submitted\nComputer, Project on spreadsheets, 2027-01-05, 6, 25%",
            help = "Hours and % done are optional. Write \"submitted\" once you hand it in."),
        Field("today", "Today", FieldType.DATE, Dates.today()),
        Field("perDay", "Hours I can give homework each day", default = "2"),
        Field("showSubmitted", "Show submitted work in the list", FieldType.CHECK, "false"),
    ),
) { v ->
    val all = parseWork(v["list"])
    val today = Dates.parse(v["today"], "Today")
    val perDay = Num.parse(v["perDay"], "Hours per day", positive = true, max = 16.0)
    val open = all.filter { !it.submitted }.sortedWith(compareBy({ it.due }, { it.line }))
    val late = open.filter { it.due.isBefore(today) }
    val soon = open.filter { ChronoUnit.DAYS.between(today, it.due) in 0..3 }
    val need = pace(all, today)
    Output(
        items = listOf(
            "Pending" to "${open.size} ${if (open.size == 1) "assignment" else "assignments"}, ${h(open.sumOf { it.left })} of work left",
            "Overdue" to late.joinToString(", ") { "${it.subject}: ${it.task}" }.ifEmpty { "None" },
            "Due in the next 3 days" to soon.joinToString(", ") { "${it.subject} (${h(it.left)})" }.ifEmpty { "None" },
            "Hours needed per day" to (need?.let { "${h(it.first)} until ${it.second}" } ?: "Nothing pending"),
            "With ${h(perDay)} a day" to when {
                need == null -> "All done"
                need.first <= perDay + 1e-9 -> "Enough to finish everything on time"
                else -> "Not enough: ${h(need.first - perDay)} a day short; start with ${open.first().subject}"
            },
            "Submitted" to "${all.count { it.submitted }}",
        ),
        columns = listOf("Subject", "Task", "Due", "Hours left", "Status"),
        rows = (open + if (v["showSubmitted"] == "true") all.filter { it.submitted } else emptyList()).map { w ->
            val d = ChronoUnit.DAYS.between(today, w.due)
            listOf(w.subject, w.task, w.due.toString(), if (w.submitted) "0" else Num.fmtSmart(Num.round(w.left, 1)),
                when { w.submitted -> "Submitted"; d < 0 -> "Overdue ${if (d == -1L) "1 day" else "${-d} days"}"; d == 0L -> "Due today"; d == 1L -> "Due tomorrow"; else -> "Due in $d days" })
        },
        note = "Hours needed per day assumes each piece is finished the day before it is due, working on whatever is due first. Work that is overdue or due today counts as today's.",
    )
}
