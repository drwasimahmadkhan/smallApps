package com.smallapps.todoandtasks

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.temporal.ChronoUnit

/** priority: 1 high, 2 normal, 3 low. */
data class Task(val name: String, val due: LocalDate?, val priority: Int, val done: Boolean)

private val PRIORITY = mapOf("high" to 1, "urgent" to 1, "normal" to 2, "medium" to 2, "low" to 3)
private val DONE = setOf("done", "x", "✓", "finished")
private val ISO = Regex("""^\d{4}-\d{1,2}-\d{1,2}$""")

/** Lines like "Pay electricity bill, 2026-12-18, high". Due date and priority are optional; add ", done" when finished. */
fun parseTasks(text: String?): List<Task> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add at least one task, like \"Pay electricity bill, 2026-12-18, high\".")
    if (lines.size > 500) fail("Keep the list to 500 tasks or fewer.")
    return lines.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }.toMutableList()
        var done = false
        if (p.size > 1 && p.last().lowercase() in DONE) { done = true; p.removeAt(p.size - 1) }
        if (p[0].isEmpty()) fail("Line ${i + 1}: the task name is missing.")
        var due: LocalDate? = null
        var pr = 2
        for (part in p.drop(1)) {
            val low = part.lowercase()
            when {
                part.isEmpty() -> {}
                low in PRIORITY -> pr = PRIORITY.getValue(low)
                ISO.matches(part) -> {
                    if (due != null) fail("Line ${i + 1}: give only one due date.")
                    due = Dates.parse(part.split("-").let { "${it[0]}-${it[1].padStart(2, '0')}-${it[2].padStart(2, '0')}" }, "the due date on line ${i + 1}")
                }
                else -> fail("Line ${i + 1}: \"$part\" is not a date (YYYY-MM-DD), a priority (high, normal, low) or \"done\".")
            }
        }
        Task(p[0], due, pr, done)
    }
}

private fun days(n: Long) = if (n == 1L) "1 day" else "$n days"

/** 0 overdue, 1 due today, 2 within the reminder window, 3 later, 4 no date, 5 done. */
fun group(t: Task, today: LocalDate, remind: Int): Int {
    if (t.done) return 5
    val d = t.due ?: return 4
    val left = ChronoUnit.DAYS.between(today, d)
    return when { left < 0 -> 0; left == 0L -> 1; left <= remind -> 2; else -> 3 }
}

fun buildSpec() = AppSpec(
    title = "To-Do & Tasks",
    tagline = "Tasks with due dates and reminders",
    fields = listOf(
        Field("tasks", "Tasks: name, due date, priority (add \", done\" when finished)", FieldType.MULTILINE,
            "Pay electricity bill, 2026-12-15, high\nRenew car token tax, 2026-12-31\nBuy school shoes for Ali, 2026-12-17\nCall plumber about leaking tap, 2026-12-16, high\nBook bus tickets to Lahore, 2026-12-18, low\nClean the fridge\nReturn library book, 2026-12-10, done",
            help = "Date and priority are optional. Priority: high, normal or low."),
        Field("remind", "Remind me this many days before the due date", default = "2"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
        Field("showDone", "Show finished tasks in the list", FieldType.CHECK, "false"),
    ),
) { v ->
    val tasks = parseTasks(v["tasks"])
    val remind = Num.parseInt(v["remind"], "Reminder days", min = 0, max = 60)
    val today = Dates.parse(v["today"], "Today")
    val showDone = v["showDone"] == "true"
    val sorted = tasks.withIndex().sortedWith(compareBy({ group(it.value, today, remind) }, { it.value.due ?: LocalDate.MAX }, { it.value.priority }, { it.index })).map { it.value }
    fun names(g: Int) = sorted.filter { group(it, today, remind) == g }.joinToString(", ") { it.name }.ifEmpty { "None" }
    val open = tasks.filter { !it.done }
    val rows = sorted.filter { showDone || !it.done }.map { t ->
        val left = t.due?.let { ChronoUnit.DAYS.between(today, it) }
        val status = when (group(t, today, remind)) {
            5 -> "Done"
            4 -> "No date"
            0 -> "Overdue ${days(-left!!)}"
            1 -> "Due today"
            2 -> "Remind: due in ${days(left!!)}"
            else -> "Due in ${days(left!!)}"
        }
        listOf(t.name, t.due?.toString() ?: "—", listOf("High", "Normal", "Low")[t.priority - 1], status)
    }
    Output(
        items = listOf(
            "Overdue" to names(0),
            "Due today" to names(1),
            (if (remind == 0) "Reminders" else "Coming up in the next ${days(remind.toLong())}") to (if (remind == 0) "Off" else names(2)),
            "Open tasks" to "${open.size} (${open.count { it.priority == 1 }} high priority)",
            "Finished" to "${tasks.count { it.done }} of ${tasks.size}",
        ),
        columns = listOf("Task", "Due", "Priority", "Status"), rows = rows,
        note = "This app does not ring or send notifications. Open it each morning to see what is overdue, due today and coming up. When a task is finished, add \", done\" to the end of its line.",
    )
}
