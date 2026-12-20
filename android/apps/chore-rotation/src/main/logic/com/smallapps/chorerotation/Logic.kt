package com.smallapps.chorerotation

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.temporal.ChronoUnit

fun parsePeople(text: String?): List<String> {
    val p = text.orEmpty().split(",", "\n").map { it.trim() }.filter { it.isNotEmpty() }
    p.firstOrNull { it.length > 40 }?.let { fail("Keep each name under 40 letters: \"${it.take(20)}…\" is too long.") }
    if (p.isEmpty()) fail("Add the family members, separated by commas, like \"Ali, Sara, Hamza\".")
    if (p.size > 20) fail("Rotate between 20 people or fewer.")
    p.groupBy { it.lowercase() }.values.firstOrNull { it.size > 1 }?.let { fail("${it[0]} is listed twice. Use different names, like ${it[0]} 1 and ${it[0]} 2.") }
    return p
}

fun parseChores(text: String?): List<String> {
    val c = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (c.isEmpty()) fail("Add at least one chore.")
    if (c.size > 50) fail("Keep the list to 50 chores or fewer.")
    return c
}

/** In turn k (0 = the first turn), chore i goes to person (i + k) mod n, so each turn every chore passes to the next person. */
fun assign(chore: Int, turn: Long, people: Int): Int = ((chore + turn) % people).toInt()

fun buildSpec() = AppSpec(
    title = "Chore Rotation",
    tagline = "Rotate chores in a family",
    fields = listOf(
        Field("people", "Family members (comma-separated)", FieldType.TEXT, "Ali, Sara, Hamza"),
        Field("chores", "Chores, one per line", FieldType.MULTILINE, "Wash dishes\nSweep and mop\nTake out rubbish\nWater the plants"),
        Field("every", "Rotate every", FieldType.SELECT, "Week", options = listOf("Week", "Day")),
        Field("start", "Rotation started on", FieldType.DATE, "2026-12-07", help = "The first person on the list took the first chore on this date."),
        Field("today", "Today", FieldType.DATE, Dates.today()),
        Field("ahead", "Turns to show", default = "3"),
    ),
) { v ->
    val people = parsePeople(v["people"]); val chores = parseChores(v["chores"])
    val start = Dates.parse(v["start"], "Start date"); val today = Dates.parse(v["today"], "Today")
    if (today.isBefore(start)) fail("The rotation starts on $start, after today. Change the start date to today or earlier.")
    val ahead = Num.parseInt(v["ahead"], "Turns to show", min = 1, max = 8)
    val len = if (v["every"] == "Day") 1L else 7L
    val word = if (len == 1L) "day" else "week"
    val thisTurn = if (len == 1L) "today" else "this week"
    val turn = ChronoUnit.DAYS.between(start, today) / len
    val from = start.plusDays(turn * len); val next = from.plusDays(len)
    val load = people.indices.map { p -> chores.indices.count { assign(it, turn, people.size) == p } }
    Output(
        items = listOf(
            thisTurn.replaceFirstChar { it.uppercase() } to if (len == 1L) from.toString() else "$from to ${next.minusDays(1)}",
            "Next change" to Dates.long(next),
            "Chores per person $thisTurn" to people.indices.joinToString(", ") { "${people[it]} ${load[it]}" },
            "Free $thisTurn" to people.indices.filter { load[it] == 0 }.joinToString(", ") { people[it] }.ifEmpty { "Nobody" },
            "Full cycle" to if (people.size == 1) "1 $word" else "${people.size} ${word}s",
        ),
        columns = listOf("Chore") + (0 until ahead).map { if (it == 0) thisTurn.replaceFirstChar { c -> c.uppercase() } else from.plusDays(it * len).toString() },
        rows = chores.indices.map { c -> listOf(chores[c]) + (0 until ahead).map { people[assign(c, turn + it, people.size)] } },
        note = "Each ${word}, every chore passes to the next person on the list (the last person's chores go to the first). Over a full cycle (${if (people.size == 1) "1 $word" else "${people.size} ${word}s"}) each person does every chore exactly once, so the work evens out" +
            (if (chores.size % people.size == 0) "." else "; ${if (len == 1L) "on a single day" else "within a single week"} some people have one chore more than others."),
    )
}
