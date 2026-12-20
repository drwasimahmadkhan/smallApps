package com.smallapps.partyplanner

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.temporal.ChronoUnit
import kotlin.math.ceil

enum class Reply(val word: String) { YES("Coming"), MAYBE("Maybe"), NONE("No reply"), NO("Not coming") }

data class Guest(val name: String, val adults: Int, val kids: Int, val reply: Reply) { val people get() = adults + kids }

data class Task(val what: String, val who: String, val due: LocalDate, val done: Boolean)

/** Lines like "Khalid family, 2, 3, yes": invite, adults, children, reply (yes, no, maybe or empty for no reply yet). */
fun parseGuests(text: String?): List<Guest> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add at least one guest, like \"Khalid family, 2, 3, yes\".")
    if (lines.size > 500) fail("Add 500 invites or fewer.")
    return lines.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        if (p.size !in 3..4 || p[0].isEmpty()) fail("Guest line ${i + 1}: write name, adults, children, reply, like \"Khalid family, 2, 3, yes\".")
        val a = Num.parseInt(p[1], "Adults on guest line ${i + 1}", min = 0, max = 500)
        val k = Num.parseInt(p[2], "Children on guest line ${i + 1}", min = 0, max = 500)
        if (a + k == 0) fail("Guest line ${i + 1}: ${p[0]} has no adults or children.")
        val r = when (p.getOrElse(3) { "" }.lowercase()) {
            "yes", "y", "coming" -> Reply.YES
            "no", "n", "not coming" -> Reply.NO
            "maybe", "m" -> Reply.MAYBE
            "" -> Reply.NONE
            else -> fail("Guest line ${i + 1}: the reply should be yes, no, maybe, or left empty.")
        }
        Guest(p[0], a, k, r)
    }
}

/** Lines like "Order cake, Sara, 2026-12-18" with ", done" at the end once finished. */
fun parseTasks(text: String?): List<Task> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.size > 200) fail("Add 200 tasks or fewer.")
    return lines.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }.toMutableList()
        val done = p.size == 4 && p[3].lowercase() in setOf("done", "x", "yes")
        if (p.size == 4 && !done) fail("Task line ${i + 1}: the last part should be \"done\".")
        if (p.size !in 3..4 || p[0].isEmpty()) fail("Task line ${i + 1}: write task, who, due date, like \"Order cake, Sara, 2026-12-18\".")
        Task(p[0], p[1].ifEmpty { "Anyone" }, Dates.parse(p[2], "the due date on task line ${i + 1}"), done)
    }
}

private fun days(n: Long) = if (n == 1L) "1 day" else "$n days"
private fun people(n: Int) = if (n == 1) "1 person" else "$n people"
private fun ages(a: Int, k: Int) = "$a ${if (a == 1) "adult" else "adults"}, $k ${if (k == 1) "child" else "children"}"

fun status(t: Task, today: LocalDate, party: LocalDate): String {
    if (t.done) return "Done"
    if (t.due.isAfter(party)) return "Due after the party"
    val d = ChronoUnit.DAYS.between(today, t.due)
    return when { d < 0 -> "Overdue by ${days(-d)}"; d == 0L -> "Due today"; else -> "Due in ${days(d)}" }
}

fun buildSpec() = AppSpec(
    title = "Party Planner",
    tagline = "Guests and tasks",
    fields = listOf(
        Field("guests", "Guests: invite, adults, children, reply (yes / no / maybe / empty)", FieldType.MULTILINE,
            "Khalid family, 2, 3, yes\nAunty Rubina, 1, 0, yes\nFaraz & Hina, 2, 1, maybe\nSaima, 1, 2, no\nUncle Javed, 2, 0\nNeighbours (Butt sahib), 4, 2, yes\nAsad, 1, 0, maybe"),
        Field("tasks", "Tasks: task, who, due date (add \", done\" when finished)", FieldType.MULTILINE,
            "Book caterer, Abbu, 2026-12-10, done\nOrder cake, Sara, 2026-12-18\nSend invites, Ammi, 2026-12-12, done\nBuy decorations, Bilal, 2026-12-15\nArrange chairs, Bilal, 2026-12-19\nCall guests who have not replied, Ammi, 2026-12-16"),
        Field("party", "Party date", FieldType.DATE, "2026-12-20"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
        Field("maybe", "Count maybes and no-replies as (%)", default = "50", help = "50 plans food for half of them."),
        Field("cost", "Food cost per adult (Rs)", default = "1500"),
        Field("child", "A child eats this much of an adult portion (%)", default = "50"),
    ),
) { v ->
    val guests = parseGuests(v["guests"])
    val tasks = parseTasks(v["tasks"])
    val party = Dates.parse(v["party"], "the party date")
    val today = Dates.parse(v["today"], "today")
    val maybePct = Num.parse(v["maybe"], "Maybes counted", min = 0.0, max = 100.0) / 100
    val cost = Num.parse(v["cost"], "Food cost per adult", min = 0.0, max = 1e6)
    val childPct = Num.parse(v["child"], "Child portion", min = 0.0, max = 100.0) / 100
    fun of(r: Reply) = guests.filter { it.reply == r }
    val yes = of(Reply.YES); val unsure = of(Reply.MAYBE) + of(Reply.NONE)
    // Round up so there is food for every whole person who may come.
    val adults = ceil(yes.sumOf { it.adults } + unsure.sumOf { it.adults } * maybePct - 1e-9).toInt()
    val kids = ceil(yes.sumOf { it.kids } + unsure.sumOf { it.kids } * maybePct - 1e-9).toInt()
    val portions = adults + kids * childPct
    val toGo = ChronoUnit.DAYS.between(today, party)
    val open = tasks.filter { !it.done }
    val late = open.count { it.due.isBefore(today) }
    val load = open.groupBy { it.who.lowercase() }.values.map { it[0].who to it.size }
        .sortedWith(compareByDescending<Pair<String, Int>> { it.second }.thenBy { it.first.lowercase() })
    Output(
        items = listOf(
            "Party" to when {
                toGo > 0 -> "In ${days(toGo)}, ${Dates.long(party)}"
                toGo == 0L -> "Today!"
                else -> "Was ${days(-toGo)} ago"
            },
            "Coming" to "${people(yes.sumOf { it.people })} (${ages(yes.sumOf { it.adults }, yes.sumOf { it.kids })}) from ${yes.size} ${if (yes.size == 1) "invite" else "invites"}",
            "Not sure yet" to "${people(of(Reply.MAYBE).sumOf { it.people })} maybe, ${people(of(Reply.NONE).sumOf { it.people })} with no reply",
            "Plan food for" to "${people(adults + kids)} (${ages(adults, kids)})",
            "Food estimate" to "Rs ${Num.fmt(portions * cost, 0)} for ${Num.fmtSmart(portions, 1)} adult portions",
            "Seats if all unsure guests come" to people(yes.sumOf { it.people } + unsure.sumOf { it.people }),
            "Tasks" to if (tasks.isEmpty()) "No tasks yet" else "${tasks.size - open.size} of ${tasks.size} done" + if (late > 0) ", $late overdue" else "",
            "Still to do by person" to load.joinToString(", ") { "${it.first} ${it.second}" }.ifEmpty { "Nothing left" },
            "Chase a reply from" to (of(Reply.NONE).map { "${it.name} (no reply)" } + of(Reply.MAYBE).map { "${it.name} (maybe)" }).joinToString(", ").ifEmpty { "Nobody" },
        ),
        text = Reply.values().mapNotNull { r ->
            val g = of(r); if (g.isEmpty()) null else "${r.word}: " + g.joinToString(", ") { "${it.name} (${it.people})" }
        }.joinToString("\n"),
        columns = listOf("Task", "Who", "Due", "Status"),
        rows = (open.sortedBy { it.due } + tasks.filter { it.done }.sortedBy { it.due })
            .map { listOf(it.what, it.who, it.due.toString(), status(it, today, party)) },
        note = "Food is a rough guide: count of people times the cost per adult, with children at the portion you set.",
    )
}
