package com.smallapps.mooddiary

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.util.Locale

val WORDS = listOf("awful", "bad", "okay", "good", "great")

fun word(mood: Double) = WORDS[(Math.round(mood).toInt() - 1).coerceIn(0, 4)]

data class Day(val date: LocalDate, val mood: Int, val note: String) {
    val tags get() = Regex("""#(\w+)""").findAll(note).map { "#" + it.groupValues[1].lowercase() }.toSet()
}

/** Lines like "2026-12-14, 4, met friends #family": date, mood 1 to 5 (or awful, bad, okay, good, great), note. */
fun parseDiary(text: String?, today: LocalDate): List<Day> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        if (p.size < 2) fail("Line ${i + 1}: write date, mood (1 to 5), note, like \"2026-12-14, 4, met friends\".")
        val date = Dates.parse(p[0], "the date on line ${i + 1}")
        if (date.isAfter(today)) fail("Line ${i + 1}: the date is after today.")
        val w = WORDS.indexOf(p[1].lowercase().let { if (it == "ok") "okay" else it })
        val mood = if (w >= 0) w + 1 else Num.parseInt(p[1], "Mood on line ${i + 1}", min = 1, max = 5)
        Day(date, mood, p.drop(2).joinToString(", "))
    }
    if (out.isEmpty()) fail("Add at least one day, like \"2026-12-14, 4, met friends\".")
    return out.sortedBy { it.date }
}

private val dayFmt = DateTimeFormatter.ofPattern("EEE d MMM", Locale.US)

fun buildSpec() = AppSpec(
    title = "Mood Diary",
    tagline = "Daily mood with notes",
    fields = listOf(
        Field("log", "Days: date, mood 1-5, note", FieldType.MULTILINE,
            "2026-12-08, 3, normal day at office #work\n2026-12-09, 2, argument with boss #work\n2026-12-10, 3, tired\n2026-12-11, 4, Juma prayer and lunch with family #family\n" +
                "2026-12-12, 5, cousin's mehndi #family #friends\n2026-12-13, 4, long walk in the park\n2026-12-14, 2, deadline stress #work\n2026-12-15, 3, headache but finished work #work\n2026-12-16, 4, good sleep #family",
            help = "Mood: 1 awful, 2 bad, 3 okay, 4 good, 5 great. Add #tags like #work or #family to see what lifts you."),
        Field("days", "Look at the last", FieldType.SELECT, "7 days", listOf("7 days", "14 days", "30 days")),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val n = Num.parseInt(v["days"]?.substringBefore(" "), "Period", min = 1, max = 365)
    val all = parseDiary(v["log"], today)
    // Two entries on one day count as that day's average.
    val byDay = all.groupBy { it.date }.mapValues { (_, l) -> l.sumOf { it.mood }.toDouble() / l.size }
    val from = today.minusDays(n - 1L); val before = from.minusDays(n.toLong())
    val now = byDay.filterKeys { !it.isBefore(from) }; val prev = byDay.filterKeys { !it.isBefore(before) && it.isBefore(from) }
    val avg = if (now.isEmpty()) null else now.values.average()
    val inPeriod = all.filter { !it.date.isBefore(from) }
    var streak = 0
    var d = if (byDay.containsKey(today)) today else today.minusDays(1)
    while (byDay.containsKey(d)) { streak++; d = d.minusDays(1) }
    val tags = inPeriod.flatMap { e -> e.tags.map { it to e.mood } }.groupBy({ it.first }, { it.second })
        .map { (t, l) -> Triple(t, l.average(), l.size) }.sortedWith(compareByDescending<Triple<String, Double, Int>> { it.second }.thenBy { it.first })
    fun line(e: Day) = "${e.date.format(dayFmt)} (${WORDS[e.mood - 1]})" + if (e.note.isBlank()) "" else ": ${e.note}"
    val low = avg != null && now.size >= 3 && avg <= 2.0
    Output(
        items = listOf(
            "Average mood, last $n days" to (avg?.let { "${Num.fmt(it, 1)} of 5 (${word(it)})" } ?: "No entries in this period"),
            "Compared with the $n days before" to if (avg == null || prev.isEmpty()) "Not enough entries to compare" else
                (avg - prev.values.average()).let { c -> (if (Num.round(c, 1) > 0) "+" else "") + Num.fmt(if (Num.round(c, 1) == 0.0) 0.0 else c, 1) + " (was ${Num.fmt(prev.values.average(), 1)})" },
            "Best day" to (inPeriod.maxByOrNull { it.mood }?.let { line(it) } ?: "—"),
            "Hardest day" to (inPeriod.minByOrNull { it.mood }?.let { line(it) } ?: "—"),
            "Days logged" to "${now.size} of $n",
            "Logging streak" to "$streak day${if (streak == 1) "" else "s"}",
            "Tags" to if (tags.isEmpty()) "None in this period" else tags.joinToString(", ") { "${it.first} ${Num.fmt(it.second, 1)} (${it.third} day${if (it.third == 1) "" else "s"})" },
        ),
        text = (0 until n).joinToString("\n") { k ->
            val day = from.plusDays(k.toLong()); val m = byDay[day]
            "${day.format(dayFmt)}  " + if (m == null) "-" else "${"#".repeat(Math.round(m).toInt()).padEnd(5)}  ${Num.fmtSmart(Num.round(m, 1))} ${word(m)}"
        },
        columns = listOf("Date", "Mood", "Note"),
        rows = all.reversed().map { listOf(it.date.toString(), "${it.mood} ${WORDS[it.mood - 1]}", it.note) },
        note = (if (low) "Your mood has been low for a while. Talking to someone you trust, or to a doctor, really can help. " else "") +
            "Android cloud backup is disabled for your diary. Tags show the average mood on days you used them, not what caused it.",
    )
}
