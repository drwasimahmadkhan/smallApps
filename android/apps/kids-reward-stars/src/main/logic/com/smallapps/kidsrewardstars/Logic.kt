package com.smallapps.kidsrewardstars

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate

/** "Homework, 2" lines; [allowNegative] lets a task take stars away (like fighting). */
fun parseValues(text: String?, what: String, allowNegative: Boolean): Map<String, Pair<String, Int>> {
    val out = LinkedHashMap<String, Pair<String, Int>>()
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.forEachIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        if (p.size != 2 || p[0].isEmpty()) fail("$what line ${i + 1}: write name, stars, like \"Homework, 2\".")
        val n = Num.parseInt(p[1], "Stars on $what line ${i + 1}".lowercase().replaceFirstChar { it.uppercase() }, min = if (allowNegative) -10 else 1, max = if (allowNegative) 10 else 1000)
        if (n == 0) fail("$what line ${i + 1}: a task worth 0 stars does nothing.")
        if (out.put(p[0].lowercase(), p[0] to n) != null) fail("$what line ${i + 1}: ${p[0]} is listed twice.")
    }
    if (out.isEmpty()) fail("Add at least one ${what.lowercase()}.")
    return out
}

data class Act(val date: LocalDate, val child: String, val task: String, val times: Int, val stars: Int, val claim: Boolean)

/** Lines like "2026-12-15, Ali, Brush teeth, Namaz x3" or "2026-12-14, Ali, claimed Ice cream". */
fun parseLog(text: String?, tasks: Map<String, Pair<String, Int>>, rewards: Map<String, Pair<String, Int>>, today: LocalDate): List<Act> {
    val acts = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.flatMapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }.filter { it.isNotEmpty() }
        if (p.size < 3) fail("Log line ${i + 1}: write date, child, what they did, like \"2026-12-15, Ali, Homework\".")
        val date = Dates.parse(p[0], "the date on log line ${i + 1}")
        if (date.isAfter(today)) fail("Log line ${i + 1}: the date is after today.")
        val child = p[1].replaceFirstChar { it.uppercase() }
        p.drop(2).map { w ->
            val claim = Regex("""^(?:claimed|claim|redeemed)\s+(.+)$""", RegexOption.IGNORE_CASE).matchEntire(w)
            if (claim != null) {
                val r = rewards[claim.groupValues[1].trim().lowercase()] ?: fail("Log line ${i + 1}: \"${claim.groupValues[1]}\" is not in the rewards list.")
                Act(date, child, r.first, 1, -r.second, true)
            } else {
                val m = Regex("""^(.*?)\s+[x×]\s*(\d{1,3})$""").matchEntire(w)
                val name = m?.groupValues?.get(1) ?: w
                val times = m?.groupValues?.get(2)?.toInt() ?: 1
                if (times !in 1..20) fail("Log line ${i + 1}: write x1 to x20 after a task.")
                val t = tasks[name.lowercase()] ?: fail("Log line ${i + 1}: \"$name\" is not in the task list.")
                Act(date, child, t.first, times, t.second * times, false)
            }
        }
    }.sortedBy { it.date }
    // A reward can only be claimed with stars already earned.
    val bal = HashMap<String, Int>()
    acts.forEach { a ->
        val now = bal.getOrDefault(a.child.lowercase(), 0)
        if (a.claim && now + a.stars < 0) fail("${a.child} had only $now stars on ${a.date}, not enough for ${a.task} (${-a.stars}).")
        bal[a.child.lowercase()] = now + a.stars
    }
    return acts
}

data class Kid(val name: String, val week: Int, val earned: Int, val claimed: Int) { val balance get() = earned - claimed }

fun buildSpec() = AppSpec(
    title = "Kids Reward Stars",
    tagline = "Reward chart for kids",
    fields = listOf(
        Field("tasks", "Tasks: name, stars", FieldType.MULTILINE, "Brush teeth, 1\nHomework, 2\nNamaz, 1\nTidy room, 1\nHelp in kitchen, 2\nFighting, -2",
            help = "Use a minus for behaviour that loses stars."),
        Field("rewards", "Rewards: name, stars needed", FieldType.MULTILINE, "Ice cream, 10\nExtra cartoon hour, 15\nPark trip, 30\nNew toy, 60"),
        Field("log", "Log: date, child, tasks done", FieldType.MULTILINE,
            "2026-12-06, Ali, Homework, Tidy room\n2026-12-10, Ali, Brush teeth, Homework, Namaz x3\n2026-12-10, Sara, Brush teeth, Tidy room\n" +
                "2026-12-11, Ali, Brush teeth, Fighting\n2026-12-11, Sara, Brush teeth, Homework, Help in kitchen\n2026-12-12, Ali, Homework, Namaz x2, Tidy room\n" +
                "2026-12-13, Sara, Brush teeth, Homework, Namaz x5\n2026-12-14, Ali, claimed Ice cream\n2026-12-15, Ali, Brush teeth, Homework, Help in kitchen\n" +
                "2026-12-15, Sara, Brush teeth, Homework\n2026-12-16, Sara, Tidy room, Help in kitchen",
            help = "Write \"Namaz x3\" for a task done three times, and \"claimed Ice cream\" when a reward is given."),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val tasks = parseValues(v["tasks"], "Task", allowNegative = true)
    val rewards = parseValues(v["rewards"], "Reward", allowNegative = false).values.sortedBy { it.second }
    val log = parseLog(v["log"], tasks, rewards.associateBy { it.first.lowercase() }, today)
    if (log.isEmpty()) fail("Add a log line, like \"${today}, Ali, Homework\".")
    val weekFrom = today.minusDays(6)
    val week = log.filter { !it.date.isBefore(weekFrom) && !it.claim }
    val kids = log.map { it.child }.distinctBy { it.lowercase() }.map { c ->
        val mine = log.filter { it.child.equals(c, true) }
        val earned = mine.filter { !it.claim }.sumOf { it.stars }; val claimed = -mine.filter { it.claim }.sumOf { it.stars }
        Kid(c, week.filter { it.child.equals(c, true) }.sumOf { it.stars }, earned, claimed)
    }
    fun next(bal: Int) = rewards.firstOrNull { it.second > bal }?.let { "${it.first}: ${it.second - bal} more" } ?: "Can claim any reward"
    val star = kids.maxBy { it.week }
    val canClaim = kids.mapNotNull { k -> rewards.filter { it.second <= k.balance }.takeIf { it.isNotEmpty() }?.let { "${k.name}: ${it.joinToString(", ") { r -> r.first }}" } }
    val top = week.filter { it.stars > 0 }.groupBy { it.task }.mapValues { (_, l) -> l.sumOf { it.times } }.entries.maxByOrNull { it.value }
    val lost = -week.filter { it.stars < 0 }.sumOf { it.stars }
    Output(
        items = listOf(
            "Star of the week" to if (star.week <= 0) "No stars this week yet" else "${star.name}, ${star.week} stars",
            "Stars this week" to "${week.sumOf { it.stars }} for ${kids.size} ${if (kids.size == 1) "child" else "children"}",
            "Can claim now" to canClaim.joinToString("; ").ifEmpty { "Nothing yet" },
            "Most done task this week" to (top?.let { "${it.key} (${it.value} times)" } ?: "—"),
            "Stars lost this week" to "$lost",
        ),
        text = kids.joinToString("\n") { k -> "${k.name.padEnd(10)} ${"*".repeat(k.week.coerceIn(0, 50))} ${k.week}" },
        columns = listOf("Child", "This week", "Earned", "Claimed", "Balance", "Next reward"),
        rows = kids.map { k -> listOf(k.name, "${k.week}", "${k.earned}", "${k.claimed}", "${k.balance}", next(k.balance)) },
        note = "\"This week\" is the 7 days up to today. Praise effort, not only results, and keep rewards small and quick for young children.",
    )
}
