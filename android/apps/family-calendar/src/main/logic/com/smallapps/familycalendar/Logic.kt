package com.smallapps.familycalendar

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.time.temporal.ChronoUnit
import java.util.Locale

enum class Repeat { NONE, WEEKLY, MONTHLY, YEARLY }

/** [start] and [end] are minutes after midnight; null start means all day. [who] empty means the whole family. */
data class Event(val date: LocalDate, val start: Int?, val end: Int?, val who: List<String>, val what: String, val repeat: Repeat, val line: Int) {
    val everyone get() = who.isEmpty()
    fun has(person: String) = everyone || who.any { it.equals(person, true) }
    /** Every date this event falls on from [from] to [to]. Monthly on the 31st falls on the last day of shorter months. */
    fun dates(from: LocalDate, to: LocalDate): List<LocalDate> {
        if (repeat == Repeat.NONE) return if (date in from..to) listOf(date) else emptyList()
        val out = ArrayList<LocalDate>()
        val unit = when (repeat) { Repeat.WEEKLY -> ChronoUnit.WEEKS; Repeat.MONTHLY -> ChronoUnit.MONTHS; else -> ChronoUnit.YEARS }
        var k = maxOf(0L, unit.between(date, from) - 1)
        while (true) {
            val d = when (repeat) { Repeat.WEEKLY -> date.plusWeeks(k); Repeat.MONTHLY -> date.plusMonths(k); else -> date.plusYears(k) }
            if (d.isAfter(to)) break
            if (!d.isBefore(from)) out += d
            k++
        }
        return out
    }
}

private val TIME = Regex("""^(\d{1,2}):(\d{2})$""")

fun minutes(s: String, n: Int): Int {
    val m = TIME.matchEntire(s.trim()) ?: fail("Line $n: write times like 18:00 or 18:00-19:30 (24-hour), or \"all day\".")
    val h = m.groupValues[1].toInt(); val mi = m.groupValues[2].toInt()
    if (h > 23 || mi > 59) fail("Line $n: \"$s\" is not a real time.")
    return h * 60 + mi
}

/** Lines like "2026-12-18 | 09:00-10:00 | Ammi, Ahmed | Parent-teacher meeting | weekly": date | time | who | what | repeat. */
fun parseEvents(text: String?): List<Event> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add an event, like \"2026-12-18 | 09:00 | Ammi | Dentist\".")
    if (lines.size > 2000) fail("Keep to 2,000 events or fewer.")
    return lines.mapIndexed { i, line ->
        val n = i + 1
        val p = line.split("|").map { it.trim() }
        if (p.size !in 4..5 || p[3].isEmpty()) fail("Line $n: write date | time | who | what, like \"2026-12-18 | 09:00 | Ammi | Dentist\" (and weekly, monthly or yearly to repeat).")
        val date = Dates.parse(p[0], "the date on line $n")
        val t = p[1].lowercase()
        var start: Int? = null; var end: Int? = null
        if (t.isNotEmpty() && t != "all day") {
            val parts = t.split("-", "–", " to ").map { it.trim() }
            if (parts.size > 2) fail("Line $n: write one time or a range like 18:00-19:30.")
            start = minutes(parts[0], n)
            end = parts.getOrNull(1)?.let { minutes(it, n) }
            if (end != null && end <= start) fail("Line $n: the end time is not after the start. For something past midnight, split it into two days.")
        }
        val who = p[2].split(",", "+", "&").map { it.trim() }.filter { it.isNotEmpty() }
        val all = who.isEmpty() || who.any { it.lowercase() in setOf("all", "everyone", "family", "sab") }
        val repeat = when (p.getOrNull(4)?.lowercase() ?: "") {
            "" -> Repeat.NONE; "weekly", "every week" -> Repeat.WEEKLY; "monthly", "every month" -> Repeat.MONTHLY; "yearly", "every year" -> Repeat.YEARLY
            else -> fail("Line $n: to repeat, write weekly, monthly or yearly.")
        }
        Event(date, start, end, if (all) emptyList() else who, p[3], repeat, i)
    }
}

fun hm(m: Int) = String.format(Locale.US, "%02d:%02d", m / 60, m % 60)
fun Event.time() = if (start == null) "All day" else hm(start) + (end?.let { "-" + hm(it) } ?: "")
fun Event.people() = if (everyone) "Everyone" else who.joinToString(", ")
/** An event with no end time is taken to last an hour when looking for clashes. */
private fun Event.until() = end ?: (start!! + 60)

private val dayFmt = DateTimeFormatter.ofPattern("EEE d MMM", Locale.US)

fun buildSpec() = AppSpec(
    title = "Family Calendar",
    tagline = "Shared events",
    fields = listOf(
        Field("events", "Events: date | time | who | what | repeat", FieldType.MULTILINE,
            "2026-12-16 | 18:00-19:00 | Ahmed | Football practice | weekly\n2026-12-18 | 09:00-10:00 | Ammi, Ahmed | Parent-teacher meeting\n" +
                "2026-12-18 | 09:30-11:00 | Ammi | Dentist, Dr. Hina\n2026-12-20 | all day | All | Cousin's mehndi, Faisalabad\n" +
                "2026-12-21 | 17:00 | Sara | Quran class | weekly\n2026-12-25 | all day | All | Quaid-e-Azam Day holiday | yearly\n" +
                "2026-12-26 | 20:00-22:00 | Abbu | Office dinner\n2026-03-14 | all day | Sara | Sara's birthday | yearly\n2026-12-01 | 19:00 | Abbu | Pay electricity bill | monthly",
            help = "Who: names with commas, or All. Time: 18:00, 18:00-19:30 or all day. Add weekly, monthly or yearly to repeat."),
        Field("today", "Today", FieldType.DATE, Dates.today()),
        Field("days", "Show the next (days)", default = "14"),
        Field("person", "Only for (name, empty for everyone)", FieldType.TEXT, ""),
    ),
) { v ->
    val events = parseEvents(v["events"])
    val today = Dates.parse(v["today"], "Today")
    val days = Num.parseInt(v["days"], "Days to show", min = 1, max = 366)
    val last = today.plusDays(days - 1L)
    val members = events.flatMap { it.who }.distinctBy { it.lowercase() }
    val person = v["person"].orEmpty().trim()
    if (person.isNotEmpty() && members.none { it.equals(person, true) }) fail("No event has \"$person\". Names in the calendar: ${members.joinToString(", ")}.")
    val occ = events.flatMap { e -> e.dates(today, last).map { it to e } }
        .filter { person.isEmpty() || it.second.has(person) }
        .sortedWith(compareBy({ it.first }, { it.second.start ?: -1 }, { it.second.line }))
    val clashes = ArrayList<String>()
    occ.groupBy { it.first }.forEach { (d, l) ->
        val timed = l.map { it.second }.filter { it.start != null }
        for (i in timed.indices) for (j in i + 1 until timed.size) {
            val a = timed[i]; val b = timed[j]
            if (a.start!! < b.until() && b.start!! < a.until()) {
                val both = when { a.everyone && b.everyone -> "Everyone"; a.everyone -> b.people(); b.everyone -> a.people()
                    else -> a.who.filter { x -> b.who.any { it.equals(x, true) } }.joinToString(", ") }
                if (both.isNotEmpty()) clashes += "${d.format(dayFmt)}: $both ${if (both.contains(",")) "have" else "has"} ${a.what} ${a.time()} and ${b.what} ${b.time()}"
            }
        }
    }
    fun on(d: LocalDate) = occ.filter { it.first == d }.joinToString("; ") { (_, e) -> (if (e.start == null) "" else e.time() + " ") + e.what + " (${e.people()})" }.ifEmpty { "Nothing planned" }
    val counts = (if (person.isEmpty()) members else listOf(members.first { it.equals(person, true) })).associateWith { m -> occ.count { it.second.has(m) } }
    val busiest = counts.entries.maxByOrNull { it.value }?.takeIf { it.value > 0 }
    Output(
        items = listOf(
            "Today, ${today.format(dayFmt)}" to on(today),
            "Tomorrow" to on(today.plusDays(1)),
            "Next $days ${if (days == 1) "day" else "days"}" to "${occ.size} ${if (occ.size == 1) "event" else "events"} on ${occ.map { it.first }.distinct().size} days",
            "Clashes" to if (clashes.isEmpty()) "None" else clashes.joinToString("; "),
            "Busiest" to (busiest?.let { "${it.key} (${it.value} events)" } ?: "—"),
        ),
        text = if (occ.isEmpty()) null else "Family plan, ${today.format(dayFmt)} to ${last.format(dayFmt)}" + occ.groupBy { it.first }.entries.joinToString("") { (d, l) ->
            "\n\n${d.format(dayFmt)}" + l.joinToString("") { (_, e) -> "\n  ${e.time()} ${e.people()}: ${e.what}" }
        },
        columns = listOf("Date", "Day", "Time", "Who", "What"),
        rows = occ.map { (d, e) -> listOf(d.toString(), d.format(DateTimeFormatter.ofPattern("EEE", Locale.US)), e.time(), e.people(),
            e.what + when (e.repeat) { Repeat.WEEKLY -> " (weekly)"; Repeat.MONTHLY -> " (monthly)"; Repeat.YEARLY -> " (yearly)"; else -> "" }) },
        note = "To share, tap Copy result and paste the plan into your family group. Everyone keeps their own copy: this app has no online sync. " +
            "A time with no end counts as one hour when checking clashes.",
    )
}
