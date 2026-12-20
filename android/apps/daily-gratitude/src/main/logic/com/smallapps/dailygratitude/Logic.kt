package com.smallapps.dailygratitude

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.temporal.ChronoUnit

val PROMPTS = listOf(
    "Someone who helped you today", "A small thing that made you smile", "Something you ate and enjoyed",
    "A prayer or quiet moment", "Something that went better than expected", "A person you are glad is in your life",
    "Something in nature you noticed", "A strength you used today", "A comfort at home you often forget",
    "Something you are looking forward to",
)

private val STOP = ("a an the and or but of to in on at for from with by my me i we our us you your he she they them his her it its is was " +
    "are were be been am this that these those so very just too up out about after before into over then than some all").split(" ").toSet()

/** Lines like "2026-12-15: Chai with Ammi; Finished the report; Rain in the evening". The same date twice is merged. */
fun parseJournal(text: String?, today: LocalDate): Map<LocalDate, List<String>> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.size > 3000) fail("Keep the journal to 3,000 lines or fewer.")
    val out = sortedMapOf<LocalDate, List<String>>()
    lines.forEachIndexed { i, line ->
        val m = Regex("""^(\S{8,10})\s*[:,\-–]?\s*(.*)$""").matchEntire(line) ?: fail("Line ${i + 1}: start with the date, like \"2026-12-15: Chai with Ammi; Rain in the evening\".")
        val d = Dates.parse(m.groupValues[1], "the date on line ${i + 1}")
        if (d.isAfter(today)) fail("Line ${i + 1}: the date is after today.")
        val things = m.groupValues[2].split(";").map { it.trim() }.filter { it.isNotEmpty() }
        if (things.isEmpty()) fail("Line ${i + 1}: write at least one good thing after the date, separated by ;")
        out[d] = out[d].orEmpty() + things
    }
    return out
}

/** Days in a row with at least [goal] good things, counted back from today, or from yesterday while today is still open. */
fun streak(j: Map<LocalDate, List<String>>, today: LocalDate, goal: Int): Int {
    var d = if ((j[today]?.size ?: 0) >= goal) today else today.minusDays(1)
    var n = 0
    while ((j[d]?.size ?: 0) >= goal) { n++; d = d.minusDays(1) }
    return n
}

fun bestStreak(j: Map<LocalDate, List<String>>, goal: Int): Int {
    var best = 0; var run = 0; var prev: LocalDate? = null
    j.toSortedMap().forEach { (d, t) ->
        run = if (t.size >= goal) (if (prev != null && prev!!.plusDays(1) == d && run > 0) run + 1 else 1) else 0
        best = maxOf(best, run); prev = d
    }
    return best
}

/** Words that come back on two or more days, with the number of days. */
fun themes(j: Map<LocalDate, List<String>>): List<Pair<String, Int>> =
    j.values.flatMap { things ->
        things.joinToString(" ").lowercase().replace("'s", "").replace("’s", "").split(Regex("""[^\p{L}]+"""))
            .filter { it.length > 2 && it !in STOP }.distinct()
    }.groupingBy { it }.eachCount().filter { it.value >= 2 }.toList()
        .sortedWith(compareByDescending<Pair<String, Int>> { it.second }.thenBy { it.first }).take(5)

private fun days(n: Long) = if (n == 1L) "1 day" else "$n days"

fun buildSpec() = AppSpec(
    title = "Daily Gratitude",
    tagline = "Three good things",
    fields = listOf(
        Field("journal", "Journal: date, then good things separated by ;", FieldType.MULTILINE,
            "2026-12-10: Fresh paratha from Ammi; Finished my assignment; Called Nani\n2026-12-11: Sunny winter morning; Ammi's chai\n2026-12-12: Friday prayer with Abbu; Helped a neighbour; Good chai at the office\n2026-12-13: Long call with Sara; Warm blanket; Ammi made biryani\n2026-12-14: Nani is feeling better; Quiet walk in the park; Finished a book\n2026-12-15: Team liked my idea; Rain in the evening; Chai with Ammi\n2026-12-16: Woke up early for Fajr; Kids laughing at breakfast",
            help = "One line a day, newest at the bottom. Add today's line each evening."),
        Field("today", "Today", FieldType.DATE, Dates.today()),
        Field("goal", "Good things a day", default = "3"),
        Field("days", "Show the last N days", default = "7"),
    ),
) { v ->
    val today = Dates.parse(v["today"], "today")
    val goal = Num.parseInt(v["goal"], "Good things a day", min = 1, max = 10)
    val window = Num.parseInt(v["days"], "Days to show", min = 1, max = 60)
    val j = parseJournal(v["journal"], today)
    val now = j[today]?.size ?: 0
    val recent = (0 until window).map { today.minusDays(it.toLong()) }
    val back = j.keys.filter { ChronoUnit.DAYS.between(it, today) >= 7 }.maxOrNull() ?: j.keys.firstOrNull { it != today }
    Output(
        items = listOf(
            "Today" to when {
                now == 0 -> "Nothing yet. Write $goal good ${if (goal == 1) "thing" else "things"}"
                now < goal -> "$now of $goal written. ${goal - now} more to go"
                else -> "$now of $goal written. Well done"
            },
            "Streak" to streak(j, today, goal).let { s -> days(s.toLong()) + if (s > 0 && now < goal) " (finish today to keep it going)" else "" },
            "Best streak" to days(bestStreak(j, goal).toLong()),
            "Last $window days" to "${recent.count { it in j }} of $window days written, ${recent.sumOf { j[it]?.size ?: 0 }} good things",
            "All time" to "${j.values.sumOf { it.size }} good things on ${days(j.size.toLong())}",
            "Often grateful for" to themes(j).joinToString(", ") { "${it.first.replaceFirstChar { c -> c.uppercase() }} (${days(it.second.toLong())})" }.ifEmpty { "Keep writing; themes show up after a few days" },
            "Idea for today" to PROMPTS[today.dayOfYear % PROMPTS.size],
            "Look back" to if (back == null) "In a week you can look back here" else "$back (${days(ChronoUnit.DAYS.between(back, today))} ago): ${j[back]!!.joinToString("; ")}",
        ),
        columns = listOf("Date", "Count", "Good things"),
        rows = recent.map { d -> listOf("$d", "${j[d]?.size ?: 0}", j[d]?.joinToString("; ") ?: "—") },
        note = "A streak counts days with at least $goal good things. Today does not break it until the day is over.",
    )
}
