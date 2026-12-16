package com.smallapps.goaltracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.temporal.ChronoUnit

data class Milestone(val name: String, val due: LocalDate?, val done: Boolean)
data class Goal(val name: String, val start: LocalDate, val target: LocalDate, val milestones: MutableList<Milestone> = mutableListOf())

/** "# Goal, start date, target date" starts a goal; the lines under it are milestones: "name, due date, done". */
fun parseGoals(text: String?): List<Goal> {
    val goals = mutableListOf<Goal>()
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.size > 400) fail("Keep the plan to 400 lines or fewer.")
    lines.forEachIndexed { i, line ->
        val n = i + 1
        if (line.startsWith("#")) {
            val p = line.trimStart('#').split(",").map { it.trim() }
            if (p.size != 3 || p[0].isEmpty()) fail("Line $n: write a goal as \"# Goal, start date, target date\".")
            val s = Dates.parse(p[1], "the start date on line $n"); val t = Dates.parse(p[2], "the target date on line $n")
            if (!t.isAfter(s)) fail("Line $n: the target date must be after the start date.")
            goals += Goal(p[0], s, t)
        } else {
            val g = goals.lastOrNull() ?: fail("Line $n: start with a goal line like \"# Save for Umrah, 2026-07-01, 2027-06-30\".")
            val p = line.split(",").map { it.trim() }.toMutableList()
            val done = p.size > 1 && p.last().lowercase() in setOf("done", "x", "✓")
            if (done) p.removeAt(p.size - 1)
            if (p.size > 2 || p[0].isEmpty()) fail("Line $n: write a milestone as \"name, due date\" (and \", done\" when reached).")
            g.milestones += Milestone(p[0], p.getOrNull(1)?.takeIf { it.isNotEmpty() }?.let { Dates.parse(it, "the due date on line $n") }, done)
        }
    }
    if (goals.isEmpty()) fail("Add a goal line like \"# Save for Umrah, 2026-07-01, 2027-06-30\".")
    goals.forEach { if (it.milestones.isEmpty()) fail("\"${it.name}\" needs at least one milestone under it.") }
    return goals
}

/** Share of the goal's time already used, 0 to 100. */
fun timeUsed(g: Goal, today: LocalDate): Double =
    (ChronoUnit.DAYS.between(g.start, today).toDouble() / ChronoUnit.DAYS.between(g.start, g.target) * 100).coerceIn(0.0, 100.0)

fun buildSpec() = AppSpec(
    title = "Goal Tracker",
    tagline = "Goals with milestones",
    fields = listOf(
        Field("goals", "Goals and milestones", FieldType.MULTILINE,
            "# Save for Umrah, 2026-07-01, 2027-06-30\nOpen a separate savings account, 2026-07-15, done\nSave Rs 1 lakh, 2026-10-31, done\nSave Rs 2.5 lakh, 2027-01-31\nSave Rs 4 lakh, 2027-04-30\nBook the package, 2027-05-31\n# Pass IELTS with band 7, 2026-10-01, 2027-02-28\nFinish grammar course, 2026-11-15, done\n10 practice tests, 2026-12-31\nBook the exam date, 2027-01-15",
            help = "# Goal, start date, target date. Under it, one milestone per line: name, due date (optional), and \", done\" when reached."),
        Field("today", "Today", FieldType.DATE, Dates.today()),
        Field("margin", "Call a goal behind when progress trails time used by more than (%)", default = "15"),
    ),
) { v ->
    val goals = parseGoals(v["goals"])
    val today = Dates.parse(v["today"], "Today")
    val margin = Num.parse(v["margin"], "Margin", min = 0.0, max = 100.0)
    data class Line(val g: Goal, val progress: Double, val used: Double, val next: Milestone?, val late: List<Milestone>, val status: String)
    val lines = goals.map { g ->
        val done = g.milestones.count { it.done }
        val progress = done * 100.0 / g.milestones.size
        val used = timeUsed(g, today)
        val open = g.milestones.filter { !it.done }
        val late = open.filter { it.due != null && it.due.isBefore(today) }
        val status = when {
            open.isEmpty() -> "Achieved"
            today.isAfter(g.target) -> "Past target date"
            today.isBefore(g.start) -> "Not started"
            late.isNotEmpty() -> "Behind: milestone overdue"
            used - progress > margin -> "Behind"
            else -> "On track"
        }
        Line(g, progress, used, open.sortedBy { it.due ?: LocalDate.MAX }.firstOrNull(), late, status)
    }
    val all = goals.flatMap { g -> g.milestones.map { g to it } }
    val nextAll = all.filter { !it.second.done && it.second.due != null && !it.second.due!!.isBefore(today) }.minByOrNull { it.second.due!! }
    val late = lines.flatMap { l -> l.late.map { "${it.name} (${l.g.name})" } }
    Output(
        items = listOf(
            "Goals on track or achieved" to "${lines.count { it.status == "On track" || it.status == "Achieved" }} of ${goals.size}",
            "Milestones reached" to "${all.count { it.second.done }} of ${all.size}",
            "Overdue milestones" to late.joinToString(", ").ifEmpty { "None" },
            "Next milestone" to (nextAll?.let { (g, m) -> "${m.name} (${g.name}), due ${m.due}" } ?: "No dated milestone ahead"),
        ),
        columns = listOf("Goal", "Milestones", "Time used", "Days left", "Next", "Status"),
        rows = lines.map { l ->
            listOf(l.g.name, "${l.g.milestones.count { it.done }} of ${l.g.milestones.size} (${Num.pct(l.progress, 0)})", Num.pct(l.used, 0),
                "${maxOf(0L, ChronoUnit.DAYS.between(today, l.g.target))}", l.next?.name ?: "—", l.status)
        },
        note = "Progress is the share of milestones reached. A goal is behind when that share trails the share of its time already used by more than ${Num.fmtSmart(margin)} points, or when a milestone is past its due date.",
    )
}
