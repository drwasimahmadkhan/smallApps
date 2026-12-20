package com.smallapps.lifegoalsboard

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.temporal.ChronoUnit

data class Goal(val title: String, val area: String, val target: LocalDate, val progress: Double, val start: LocalDate?)

/** Lines like "Perform Umrah with parents, Faith, 2027-03-31, 40%": goal, life area, target date, % done, and optionally the date you started. */
fun parseGoals(text: String?): List<Goal> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add a goal, like \"Perform Umrah, Faith, 2027-03-31, 40%\".")
    if (lines.size > 100) fail("Keep the board to 100 goals or fewer.")
    return lines.mapIndexed { i, line ->
        val n = i + 1
        val p = line.split(",").map { it.trim() }
        if (p.size !in 3..5 || p[0].isEmpty() || p[1].isEmpty()) fail("Line $n: write goal, area, target date, % done, like \"Run a 10K, Health, 2027-03-31, 20%\".")
        val target = Dates.parse(p[2], "the target date on line $n")
        val pct = p.getOrNull(3)?.takeIf { it.isNotEmpty() }?.let { Num.parse(it.removeSuffix("%"), "% done on line $n", min = 0.0, max = 100.0) } ?: 0.0
        val start = p.getOrNull(4)?.takeIf { it.isNotEmpty() }?.let { Dates.parse(it, "the start date on line $n") }
        if (start != null && !target.isAfter(start)) fail("Line $n: the target date must be after the start date.")
        Goal(p[0], p[1], target, pct, start)
    }
}

/** Share of the time from start to target that has passed by [today], 0 to 100. */
fun expected(start: LocalDate, target: LocalDate, today: LocalDate): Double {
    val total = ChronoUnit.DAYS.between(start, target).toDouble()
    val gone = ChronoUnit.DAYS.between(start, today).toDouble()
    return (gone / total * 100).coerceIn(0.0, 100.0)
}

/** A goal is behind when it is more than this many points under where the calendar says it should be. */
const val SLACK = 10.0

fun status(g: Goal, boardStart: LocalDate, today: LocalDate): String {
    val start = g.start ?: boardStart
    val left = ChronoUnit.DAYS.between(today, g.target)
    return when {
        g.progress >= 100 -> "Done"
        left < 0 -> "Overdue by ${if (left == -1L) "1 day" else "${-left} days"}"
        today.isBefore(start) -> "Not started yet"
        g.progress + SLACK < expected(start, g.target, today) -> "Behind: ${Num.fmt(expected(start, g.target, today), 0)}% expected"
        else -> "On track"
    }
}

private fun pct(x: Double) = Num.fmtSmart(Num.round(x, 1)) + "%"

fun buildSpec() = AppSpec(
    title = "Life Goals Board",
    tagline = "Vision board of goals",
    fields = listOf(
        Field("list", "Goals: goal, area, target date, % done, start date (optional)", FieldType.MULTILINE,
            "Perform Umrah with parents, Faith, 2027-03-31, 40%\nSave Rs 5 lakh emergency fund, Money, 2027-12-31, 45%\n" +
                "Run a 10K, Health, 2026-10-31, 80%\nFinish ACCA papers, Career, 2028-06-30, 30%, 2025-09-01\n" +
                "Read the Quran with translation, Faith, 2026-12-31, 100%\nLearn to drive, Learning, 2027-06-30, 10%",
            help = "Areas can be anything: Faith, Family, Health, Career, Money, Learning. Write amounts without commas inside a goal's name, or they split the line."),
        Field("start", "Board started on (used when a goal has no start date)", FieldType.DATE, "2026-01-01"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
        Field("order", "Order the table by", FieldType.SELECT, "Target date", listOf("Target date", "Area", "Progress")),
    ),
) { v ->
    val goals = parseGoals(v["list"])
    val boardStart = Dates.parse(v["start"], "Board start date")
    val today = Dates.parse(v["today"], "Today")
    goals.forEach { if (it.start == null && !it.target.isAfter(boardStart)) fail("\"${it.title}\" has a target date before the board's start date. Give it its own start date.") }
    val st = goals.associateWith { status(it, boardStart, today) }
    val open = goals.filter { it.progress < 100 }
    val areas = goals.map { it.area.lowercase() }.distinct()
    val next = open.filter { !it.target.isBefore(today) }.minByOrNull { it.target }
    val board = buildString {
        goals.groupBy { it.area.lowercase() }.values.forEach { g ->
            appendLine(g[0].area.uppercase())
            g.forEach { appendLine("  [${if (it.progress >= 100) "x" else " "}] ${it.title} - by ${it.target} - ${pct(it.progress)}") }
        }
    }.trimEnd()
    val sorted = when (v["order"]) {
        "Area" -> goals.sortedWith(compareBy({ it.area.lowercase() }, { it.target }))
        "Progress" -> goals.sortedByDescending { it.progress }
        else -> goals.sortedBy { it.target }
    }
    Output(
        items = listOf(
            "Goals" to "${goals.size} in ${areas.size} ${if (areas.size == 1) "area" else "areas"}, ${goals.size - open.size} done",
            "Average progress" to pct(goals.sumOf { it.progress } / goals.size),
            "Behind plan" to goals.filter { st.getValue(it).startsWith("Behind") }.joinToString(", ") { it.title }.ifEmpty { "None" },
            "Past the target date" to goals.filter { st.getValue(it).startsWith("Overdue") }.joinToString(", ") { "${it.title} (${st.getValue(it).lowercase()})" }.ifEmpty { "None" },
            "Next deadline" to (next?.let { "${it.title} on ${it.target} (in ${ChronoUnit.DAYS.between(today, it.target)} days)" } ?: "None ahead"),
        ),
        text = board,
        columns = listOf("Goal", "Area", "Target", "Done", "Status", "Needed per month"),
        rows = sorted.map { g ->
            val days = ChronoUnit.DAYS.between(today, g.target)
            val perMonth = when { g.progress >= 100 -> "—"; days <= 0 -> pct(100 - g.progress) + " now"; else -> pct((100 - g.progress) / (days / 30.4375)) }
            listOf(g.title, g.area, g.target.toString(), pct(g.progress), st.getValue(g), perMonth)
        },
        note = "Expected progress grows evenly from the start date to the target date; a goal is behind when it is more than ${SLACK.toInt()} points under that. Update the % as you go.",
    )
}
