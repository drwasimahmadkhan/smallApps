package com.smallapps.pushupcounter

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.temporal.ChronoUnit

/**
 * Whether a proximity reading means "something close". Many sensors report only 0 (near) or their
 * maximum range (far); others report centimetres. Near is under half the range, at most 3 cm.
 */
fun isNear(distance: Double, maxRange: Double): Boolean = distance < minOf(maxRange * 0.5, 3.0)

/**
 * Counts push-ups from near/far changes of the proximity sensor (chest or chin over the phone at the bottom).
 * A rep counts when you come back up (near then far). A near spell under [minNearMs] is a glitch, and a rep
 * less than [minGapMs] after the last one is a bounce, so neither counts.
 */
class RepCounter(private val minGapMs: Long = 500, private val minNearMs: Long = 100) {
    var count = 0
        private set
    private var nearSince: Long? = null
    private var lastRep = Long.MIN_VALUE / 2

    /** Feeds one reading at time [tMs]; true when it completed a rep. */
    fun feed(tMs: Long, near: Boolean): Boolean {
        if (near) {
            if (nearSince == null) nearSince = tMs
            return false
        }
        val since = nearSince ?: return false
        nearSince = null
        if (tMs - since < minNearMs || tMs - lastRep < minGapMs) return false
        lastRep = tMs
        count++
        return true
    }

    fun set(n: Int) { count = n.coerceAtLeast(0) }
}

data class Day(val date: LocalDate, val sets: List<Int>) { val total get() = sets.sum() }

/** Reads "date, reps reps reps" lines; two lines for the same day are added together. */
fun parseLog(text: String?, today: LocalDate): List<Day> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.size > 1000) fail("Keep the log to 1,000 days or fewer.")
    val byDate = sortedMapOf<LocalDate, MutableList<Int>>()
    lines.forEachIndexed { i, line ->
        val comma = line.indexOf(',')
        if (comma < 0) fail("Line ${i + 1}: write the date, a comma, then the reps of each set, like \"2026-12-17, 20 15 12\".")
        val date = Dates.parse(line.substring(0, comma), "the date on line ${i + 1}")
        if (date.isAfter(today)) fail("Line ${i + 1}: ${date} is after today.")
        val parts = line.substring(comma + 1).trim().split(Regex("""[\s+,]+""")).filter { it.isNotEmpty() }
        if (parts.isEmpty()) fail("Line ${i + 1}: add the reps of each set after the date.")
        val sets = byDate.getOrPut(date) { ArrayList() }
        parts.forEach { sets += Num.parseInt(it, "a set on line ${i + 1}", 1, 1000) }
        if (sets.size > 100) fail("Line ${i + 1}: more than 100 sets in a day.")
    }
    return byDate.map { (d, s) -> Day(d, s) }
}

/** Days in a row with push-ups, ending today, or yesterday when today is not done yet. */
fun streak(days: List<Day>, today: LocalDate): Int {
    val done = days.map { it.date }.toSet()
    var d = if (today in done) today else today.minusDays(1)
    var n = 0
    while (d in done) { n++; d = d.minusDays(1) }
    return n
}

/** The log with a set of [reps] added to [date]'s line (a new line at the end when that day has none). */
fun addSet(log: String?, date: LocalDate, reps: Int): String {
    val lines = log.orEmpty().trimEnd().lines().toMutableList()
    if (lines.size == 1 && lines[0].isBlank()) lines.clear()
    val key = date.toString()
    val i = lines.indexOfLast { it.trim().startsWith("$key,") }
    if (i >= 0) lines[i] = lines[i].trimEnd() + " $reps" else lines += "$key, $reps"
    return lines.joinToString("\n")
}

fun buildSpec() = AppSpec(
    title = "Push-up Counter",
    tagline = "Count push-ups using proximity sensor",
    fields = listOf(
        Field("log", "Workout log: date, reps in each set", FieldType.MULTILINE,
            "2026-12-10, 15 12 10\n2026-12-12, 18 15 12\n2026-12-14, 20 15 15\n2026-12-15, 20 18 15\n2026-12-16, 22 20 16\n2026-12-17, 25 20",
            help = "\"Save set\" above adds the counted set to today's line."),
        Field("today", "Today", FieldType.DATE, Dates.today()),
        Field("goal", "Daily goal (push-ups)", default = "60"),
    ),
) { v ->
    val today = Dates.parse(v["today"], "today's date")
    val goal = Num.parseInt(v["goal"], "the daily goal", 1, 10_000)
    val days = parseLog(v["log"], today)
    val todays = days.firstOrNull { it.date == today }
    val done = todays?.total ?: 0
    val best = days.flatMap { d -> d.sets.map { it to d.date } }.maxByOrNull { it.first }
    val bestDay = days.maxByOrNull { it.total }
    val week = days.filter { ChronoUnit.DAYS.between(it.date, today) in 0..6 }.sumOf { it.total }
    val s = streak(days, today)
    Output(
        items = listOf(
            "Today" to if (todays == null) "None yet" else "$done in ${todays.sets.size} ${if (todays.sets.size == 1) "set" else "sets"}",
            "Daily goal" to if (done >= goal) "Done ($done of $goal)" else "$done of $goal, ${goal - done} to go (${Num.pct(done * 100.0 / goal, 0)})",
            "Last 7 days" to "$week push-ups",
            "Streak" to when {
                s == 0 -> "No streak running"
                todays == null -> "$s ${if (s == 1) "day" else "days"} (do today's to keep it)"
                else -> "$s ${if (s == 1) "day" else "days"}"
            },
            "Best set" to (best?.let { "${it.first} on ${it.second}" } ?: "—"),
            "Best day" to (bestDay?.let { "${it.total} on ${it.date}" } ?: "—"),
            "Average per workout day" to if (days.isEmpty()) "—" else Num.fmt(days.sumOf { it.total }.toDouble() / days.size, 1),
        ),
        columns = listOf("Date", "Sets", "Total", "Best set"),
        rows = days.reversed().take(60).map { listOf(it.date.toString(), it.sets.joinToString(" "), "${it.total}", "${it.sets.max()}") },
        note = "Counting: put the phone on the floor under your chest or chin, screen up. Each time you go down close to it and " +
            "come back up counts one. Not every phone has a proximity sensor that reaches far enough; tap +1 to count by hand.",
    )
}
