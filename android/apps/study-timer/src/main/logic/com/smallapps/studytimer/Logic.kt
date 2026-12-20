package com.smallapps.studytimer

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.temporal.ChronoUnit

data class Session(val date: LocalDate, val subject: String, val minutes: Int)

private val SPAN = Regex("""^(\d{1,2})[:.](\d{2})\s*-\s*(\d{1,2})[:.](\d{2})$""")

/** "16:00-17:30" -> 90 minutes (an end before the start means past midnight), or a plain number of minutes like "45". */
fun sessionMinutes(s: String, line: Int): Int {
    val m = SPAN.matchEntire(s)
    if (m == null) return Num.parseInt(s.removeSuffix("min").removeSuffix("m").trim(), "Minutes on line $line", min = 1, max = 960)
    val (h1, m1, h2, m2) = m.destructured.toList().map { it.toInt() }
    if (h1 > 23 || h2 > 24 || m1 > 59 || m2 > 59 || (h2 == 24 && m2 > 0)) fail("Line $line: $s is not a real time of day.")
    var d = (h2 * 60 + m2) - (h1 * 60 + m1)
    if (d <= 0) d += 24 * 60
    if (d > 960) fail("Line $line: a session longer than 16 hours is not likely; check the times.")
    return d
}

/** Lines like "2026-12-15, Maths, 16:30-18:00" or "2026-12-15, Physics, 40" (minutes). */
fun parseLog(text: String?, today: LocalDate): List<Session> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add a study session, like \"2026-12-15, Maths, 16:30-18:00\".")
    if (lines.size > 2000) fail("Keep the log to 2,000 sessions or fewer.")
    val out = lines.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        if (p.size != 3 || p[1].isEmpty()) fail("Line ${i + 1}: write date, subject, start-end or minutes, like \"2026-12-15, Maths, 16:30-18:00\".")
        val d = Dates.parse(p[0], "the date on line ${i + 1}")
        if (d.isAfter(today)) fail("Line ${i + 1}: the date is after today.")
        Session(d, p[1], sessionMinutes(p[2], i + 1))
    }
    out.groupBy { it.date }.forEach { (d, s) -> if (s.sumOf { it.minutes } > 24 * 60) fail("More than 24 hours logged on $d.") }
    return out
}

/** "Maths 6, Physics 4.5" -> hours a week per subject (lowercase name). */
fun parseTargets(text: String?): Map<String, Double> {
    val out = LinkedHashMap<String, Double>()
    text.orEmpty().split(",", "\n").map { it.trim() }.filter { it.isNotEmpty() }.forEach { t ->
        val k = t.lastIndexOf(' ')
        if (k <= 0) fail("Write each target as subject and hours, like \"Maths 6\".")
        val subject = t.substring(0, k).trim()
        if (subject.isEmpty()) fail("Write each target as subject and hours, like \"Maths 6\".")
        val key = subject.lowercase()
        if (out.containsKey(key)) fail("$subject is listed twice; write one target per subject.")
        out[key] = Num.parse(t.substring(k + 1).removeSuffix("h"), "Target hours for $subject", positive = true, max = 100.0)
    }
    return out
}

fun hm(m: Int): String = when { m >= 60 && m % 60 != 0 -> "${m / 60} h ${m % 60} min"; m >= 60 -> "${m / 60} h"; else -> "$m min" }

fun buildSpec() = AppSpec(
    title = "Study Timer",
    tagline = "Subject-wise study time",
    fields = listOf(
        Field("log", "Study log: date, subject, start-end or minutes", FieldType.MULTILINE,
            "2026-12-10, Maths, 16:00-17:30\n2026-12-11, Physics, 50\n2026-12-12, Maths, 45\n2026-12-13, Chemistry, 20:00-21:15\n2026-12-14, English, 30\n2026-12-15, Maths, 16:30-18:00\n2026-12-15, Physics, 40\n2026-12-16, Chemistry, 35",
            help = "Note the clock when you sit down and when you stop, then add one line."),
        Field("targets", "Weekly target hours per subject", FieldType.TEXT, "Maths 6, Physics 4, Chemistry 1.5, English 2"),
        Field("days", "Look back over (days)", default = "7"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val log = parseLog(v["log"], today)
    val targets = parseTargets(v["targets"])
    val days = Num.parseInt(v["days"], "Days", min = 1, max = 366)
    val from = today.minusDays(days - 1L)
    val period = log.filter { !it.date.isBefore(from) }
    val total = period.sumOf { it.minutes }
    val bySubject = period.groupBy { it.subject.lowercase() }
    val names = (period.map { it.subject } + targets.keys).distinctBy { it.lowercase() }.map { n -> period.firstOrNull { it.subject.equals(n, true) }?.subject ?: n.replaceFirstChar { it.uppercase() } }
    val studied = log.map { it.date }.toSet()
    var streak = 0
    var d = if (today in studied) today else today.minusDays(1)
    while (d in studied) { streak++; d = d.minusDays(1) }
    data class Row(val name: String, val mins: Int, val sessions: Int, val target: Int?)
    val rows = names.map { n ->
        val s = bySubject[n.lowercase()].orEmpty()
        Row(n, s.sumOf { it.minutes }, s.size, targets[n.lowercase()]?.let { Math.round(it * 60 * days / 7.0).toInt() })
    }.sortedWith(compareByDescending<Row> { it.mins }.thenBy { it.name.lowercase() })
    val short = rows.filter { it.target != null && it.mins < it.target }
    val top = rows.firstOrNull { it.mins > 0 }
    Output(
        items = listOf(
            "Studied in the last $days days" to hm(total),
            "Today" to hm(log.filter { it.date == today }.sumOf { it.minutes }),
            "Daily average" to hm(Math.round(total.toDouble() / days).toInt()),
            "Study streak" to if (streak == 1) "1 day" else "$streak days",
            "Most time on" to (top?.let { "${it.name} (${Num.pct(it.mins * 100.0 / total, 0)})" } ?: "Nothing yet"),
            "Still needed for targets" to if (short.isEmpty()) (if (targets.isEmpty()) "No targets set" else "All targets met") else hm(short.sumOf { it.target!! - it.mins }),
        ),
        columns = listOf("Subject", "Time", "Sessions", "Target", "Reached", "To go"),
        rows = rows.map { r ->
            listOf(r.name, hm(r.mins), "${r.sessions}", r.target?.let { hm(it) } ?: "—", r.target?.let { Num.pct(r.mins * 100.0 / it, 0) } ?: "—",
                when { r.target == null -> "—"; r.mins >= r.target -> "Met"; else -> hm(r.target - r.mins) })
        },
        note = "This app keeps a study log; it does not run a stopwatch. Weekly targets are scaled to the days you look back over. " +
            "The streak counts days in a row with any study, up to today (or yesterday if you have not studied yet today).",
    )
}
