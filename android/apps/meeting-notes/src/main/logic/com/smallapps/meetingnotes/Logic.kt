package com.smallapps.meetingnotes

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.temporal.ChronoUnit

data class Action(val owner: String?, val task: String, val due: LocalDate?, val done: Boolean)

data class Minutes(val notes: List<String>, val decisions: List<String>, val actions: List<Action>)

private val ACTION = Regex("""^\[\s*([xX]?)\s*]\s*(.*)$""")
private val DECISION = Regex("""^(?i)(decisions?|decided|d)\s*:\s*(.+)$""")
private val OWNER = Regex("""^([^:]{1,30}):\s+(.+)$""")
private val BULLET = Regex("""^[-•*]\s+""")
private val DUE = Regex("""^(.*?)\s+(?i:by|due)\s+(\S+)\s*$""")

/**
 * Notes, one point per line. "Decision: ..." records a decision. "[ ] Ali: send quotation by 2026-12-18" is an open action
 * (owner before the colon, optional due date at the end), "[x] ..." a finished one. Everything else is a note.
 */
fun parseNotes(text: String?): Minutes {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Write some notes. Start action items with [ ], like \"[ ] Ali: send quotation by 2026-12-18\".")
    if (lines.size > 500) fail("Keep the notes to 500 lines or fewer.")
    val notes = mutableListOf<String>(); val decisions = mutableListOf<String>(); val actions = mutableListOf<Action>()
    lines.forEachIndexed { i, line ->
        val a = ACTION.matchEntire(line)
        val d = DECISION.matchEntire(line)
        when {
            a != null -> {
                var body = a.groupValues[2].trim()
                if (body.isEmpty()) fail("Line ${i + 1}: the action item is empty.")
                var due: LocalDate? = null
                DUE.matchEntire(body)?.let { m ->
                    if (Regex("""\d{4}-\d{1,2}-\d{1,2}""").matches(m.groupValues[2])) {
                        due = Dates.parse(m.groupValues[2], "the due date on line ${i + 1}"); body = m.groupValues[1].trim()
                    }
                }
                val o = OWNER.matchEntire(body)?.takeIf { it.groupValues[1].trim().split(Regex("""\s+""")).size <= 3 }
                val task = (o?.groupValues?.get(2) ?: body).trim()
                if (task.isEmpty()) fail("Line ${i + 1}: write what needs doing after the name.")
                actions += Action(o?.groupValues?.get(1)?.trim(), task, due, a.groupValues[1].isNotEmpty())
            }
            d != null -> decisions += d.groupValues[2].trim()
            else -> notes += line.replace(BULLET, "").ifEmpty { line }
        }
    }
    return Minutes(notes, decisions, actions)
}

fun status(a: Action, today: LocalDate): String {
    if (a.done) return "Done"
    val due = a.due ?: return "No date"
    val d = ChronoUnit.DAYS.between(today, due)
    return when {
        d < 0 -> "Overdue ${if (d == -1L) "1 day" else "${-d} days"}"
        d == 0L -> "Due today"
        d == 1L -> "Due tomorrow"
        else -> "Due in $d days"
    }
}

private fun who(a: Action) = a.owner ?: "Unassigned"

fun buildSpec() = AppSpec(
    title = "Meeting Notes",
    tagline = "Notes with action items",
    fields = listOf(
        Field("title", "Meeting", FieldType.TEXT, "Weekly sales meeting"),
        Field("date", "Meeting date", FieldType.DATE, Dates.today()),
        Field("people", "Attendees (comma separated)", FieldType.TEXT, "Ali, Sana, Bilal, Hina"),
        Field("notes", "Notes, decisions and action items", FieldType.MULTILINE,
            "Sales in November were Rs 4.2 million, 8% up\nLahore distributor is late on payment\nDecision: Offer 2% discount for payment within 7 days\n" +
                "Decision: Next meeting on Monday 21 December\n[ ] Ali: Send quotation to Hashoo Foods by 2026-12-18\n[ ] Sana: Call Lahore distributor about payment by 2026-12-15\n" +
                "[x] Bilal: Update price list\n[ ] Hina: Prepare December sales report by 2026-12-31\n[ ] Order new visiting cards",
            help = "\"Decision: ...\" for decisions. \"[ ] Name: task by YYYY-MM-DD\" for an action; change [ ] to [x] when it is done."),
        Field("today", "Today", FieldType.DATE, Dates.today()),
        Field("openOnly", "Show only open actions in the table", FieldType.CHECK, "false"),
    ),
) { v ->
    val m = parseNotes(v["notes"])
    val title = v["title"].orEmpty().trim().ifEmpty { "Meeting" }
    val date = Dates.parse(v["date"], "Meeting date")
    val today = Dates.parse(v["today"], "Today")
    val people = v["people"].orEmpty().split(",").map { it.trim() }.filter { it.isNotEmpty() }
    val open = m.actions.filter { !it.done }
    val overdue = open.filter { it.due != null && it.due.isBefore(today) }.sortedBy { it.due }
    val soon = open.filter { it.due != null && !it.due.isBefore(today) && ChronoUnit.DAYS.between(today, it.due) <= 7 }.sortedBy { it.due }
    val byPerson = open.groupBy { who(it).lowercase() }.map { (_, a) -> who(a[0]) to a.size }.sortedWith(compareBy({ -it.second }, { it.first.lowercase() }))
    fun attended(name: String) = people.any { p -> p.equals(name, true) || p.split(" ")[0].equals(name.split(" ")[0], true) }
    val strangers = m.actions.mapNotNull { it.owner }.distinctBy { it.lowercase() }.filter { !attended(it) }
    val minutes = buildString {
        appendLine("$title, ${Dates.long(date)}")
        if (people.isNotEmpty()) appendLine("Attendees: ${people.joinToString(", ")}")
        if (m.notes.isNotEmpty()) { appendLine(); appendLine("Notes"); m.notes.forEach { appendLine("- $it") } }
        if (m.decisions.isNotEmpty()) { appendLine(); appendLine("Decisions"); m.decisions.forEach { appendLine("- $it") } }
        if (m.actions.isNotEmpty()) {
            appendLine(); appendLine("Action items")
            m.actions.forEach { a -> appendLine("[${if (a.done) "x" else " "}] ${who(a)}: ${a.task}" + (a.due?.let { " (due $it)" } ?: "")) }
        }
    }.trimEnd()
    Output(
        items = listOf(
            "Action items" to "${m.actions.size} (${open.size} open, ${m.actions.size - open.size} done)",
            "Overdue" to overdue.joinToString("; ") { "${who(it)}: ${it.task} (due ${it.due})" }.ifEmpty { "None" },
            "Due in the next 7 days" to soon.joinToString("; ") { "${who(it)}: ${it.task} (${it.due})" }.ifEmpty { "None" },
            "Open actions per person" to byPerson.joinToString(", ") { "${it.first} ${it.second}" }.ifEmpty { "None" },
            "Decisions" to "${m.decisions.size}",
            "Owner not at the meeting" to strangers.joinToString(", ").ifEmpty { "None" },
        ),
        text = minutes,
        columns = listOf("Owner", "Action", "Due", "Status"),
        rows = (if (v["openOnly"] == "true") open else m.actions).map { listOf(who(it), it.task, it.due?.toString() ?: "—", status(it, today)) },
        note = "Copy the result to send the minutes on WhatsApp or email. An action with no name before a colon is listed as Unassigned.",
    )
}
