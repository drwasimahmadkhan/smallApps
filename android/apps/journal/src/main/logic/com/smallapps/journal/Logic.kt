package com.smallapps.journal

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.MonthDay
import java.time.format.TextStyle
import java.util.Locale

/** mood is 1 (very low) to 5 (great), or null when the line says "-". */
data class Entry(val date: LocalDate, val mood: Int?, val text: String) {
    val words: Int get() = text.split(Regex("\\s+")).count { it.isNotBlank() }
}

val MOODS = listOf("very low", "low", "okay", "good", "great")
private val DATED = Regex("""^(\d{4}-\d{2}-\d{2})\s*,\s*(.*)$""")
private val MOODED = Regex("""^([^,]*?)\s*,\s*(.*)$""")

/** "2026-12-15, 4, text" starts an entry; a line without a date continues the entry above it. */
fun parseEntries(text: String?, today: LocalDate): List<Entry> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Write your first entry, like \"2026-12-15, 4, Went for a walk after Maghrib.\" (mood 1-5, or - to skip it).")
    if (lines.size > 5000) fail("This journal is very long. Copy older years somewhere safe and keep 5000 lines or fewer here.")
    val out = ArrayList<Entry>()
    lines.forEachIndexed { i, line ->
        val n = i + 1
        val m = DATED.matchEntire(line)
        if (m == null) {
            if (Regex("""^\d{4}-\d{1,2}-\d{1,2}\b.*""").matches(line)) fail("Line $n: write date, mood, text, like \"2026-12-15, 4, Went for a walk.\"")
            if (out.isEmpty()) fail("Line 1: start with a date, like \"2026-12-15, 4, Went for a walk.\"")
            val last = out.removeAt(out.size - 1)
            out.add(last.copy(text = last.text + "\n" + line))
            return@forEachIndexed
        }
        val date = Dates.parse(m.groupValues[1], "the date on line $n")
        if (date.isAfter(today)) fail("Line $n: $date is after today.")
        // "4, text" or "-, text" has a mood; "text" alone (or "text, more text") has none.
        val rest = m.groupValues[2]
        val mm = MOODED.matchEntire(rest)
        val moodText = mm?.groupValues?.get(1)?.trim().orEmpty()
        val (mood, body) = when {
            mm != null && moodText.matches(Regex("[1-5]")) -> moodText.toInt() to mm.groupValues[2]
            mm != null && (moodText == "-" || moodText.isEmpty()) -> null to mm.groupValues[2]
            mm != null && moodText.matches(Regex("-?\\d+(\\.\\d+)?")) -> fail("Line $n: the mood must be a whole number from 1 (very low) to 5 (great), or - to skip it. \"$moodText\" is not.")
            rest.trim().matches(Regex("[1-5-]")) -> fail("Line $n: the entry for $date has a mood but no text.")
            else -> null to rest
        }
        if (body.isBlank()) fail("Line $n: the entry for $date has no text.")
        out.add(Entry(date, mood, body.trim()))
    }
    return out
}

/** Days in a row with an entry, ending today, or yesterday if today is not written yet. */
fun currentStreak(days: Set<LocalDate>, today: LocalDate): Int {
    var d = if (today in days) today else today.minusDays(1)
    var n = 0
    while (d in days) { n++; d = d.minusDays(1) }
    return n
}

fun longestStreak(days: Set<LocalDate>): Int {
    var best = 0
    for (d in days) if (d.minusDays(1) !in days) {
        var n = 0; var x = d
        while (x in days) { n++; x = x.plusDays(1) }
        best = maxOf(best, n)
    }
    return best
}

fun days(n: Int) = if (n == 1) "1 day" else "$n days"

private fun avg(l: List<Entry>): Double? = l.mapNotNull { it.mood }.takeIf { it.isNotEmpty() }?.average()

fun buildSpec() = AppSpec(
    title = "Journal",
    tagline = "Private daily journal with lock",
    fields = listOf(
        Field("entries", "Entries: date, mood 1-5 (or -), what happened", FieldType.MULTILINE,
            "2025-12-16, 3, First winter rain in Lahore. Chai with Ammi on the veranda.\n2026-12-10, 4, Finished the quarterly report. Walked in the park after Maghrib.\n" +
                "2026-12-11, 2, Headache all day. Slept early.\n2026-12-13, 4, Saba's mehndi. Danced more than I expected!\n2026-12-14, 5, Barat day. Whole family together, great food.\n" +
                "2026-12-15, -, Tired after the wedding.\nPaid the electricity bill.",
            help = "Start each day with its date. Lines without a date belong to the entry above. Mood: 1 very low, 2 low, 3 okay, 4 good, 5 great."),
        Field("today", "Today", FieldType.DATE, Dates.today()),
        Field("search", "Find entries with the word", FieldType.TEXT, ""),
        Field("days", "Show entries from the last N days", default = "7"),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val entries = parseEntries(v["entries"], today).withIndex().sortedWith(compareBy<IndexedValue<Entry>> { it.value.date }.thenBy { it.index }).map { it.value }
    val showDays = Num.parseInt(v["days"], "Days to show", min = 1, max = 3660)
    val query = v["search"].orEmpty().trim()
    val dates = entries.map { it.date }.toSet()
    val todays = entries.filter { it.date == today }
    val streak = currentStreak(dates, today)
    val monthDays = dates.count { it.year == today.year && it.month == today.month }
    val last7 = avg(entries.filter { !it.date.isBefore(today.minusDays(6)) })
    val prev7 = avg(entries.filter { !it.date.isBefore(today.minusDays(13)) && it.date.isBefore(today.minusDays(6)) })
    fun moodText(x: Double) = "${Num.fmt(x, 1)} (${MOODS[Math.round(x).toInt() - 1]})"
    val moodLine = when {
        last7 == null -> "No moods in the last 7 days"
        prev7 == null -> "${moodText(last7)}; no moods the week before"
        else -> "${moodText(last7)}, week before ${Num.fmt(prev7, 1)}"
    }
    val md = MonthDay.from(today)
    val earlier = entries.filter { MonthDay.from(it.date) == md && it.date.year < today.year }
    val shown = if (query.isEmpty()) entries.filter { !it.date.isBefore(today.minusDays(showDays - 1L)) }
    else entries.filter { it.text.contains(query, ignoreCase = true) }
    fun head(e: Entry) = "${e.date} ${e.date.dayOfWeek.getDisplayName(TextStyle.SHORT, Locale.US)}" + (e.mood?.let { " · mood $it (${MOODS[it - 1]})" } ?: "") + " · ${e.words} words"
    Output(
        items = listOf(
            "Today" to if (todays.isEmpty()) "Not written yet" else "Written: ${todays.sumOf { it.words }} words",
            "Current streak" to when {
                streak == 0 -> "0 days. Write today to start one"
                today !in dates -> "${days(streak)} (write today to keep it going)"
                else -> days(streak)
            },
            "Longest streak" to days(longestStreak(dates)),
            "Written this month" to "$monthDays of ${today.dayOfMonth} days",
            "Average mood, last 7 days" to moodLine,
            "On this day" to earlier.joinToString(" | ") { "${it.date.year}: ${it.text.lines().first()}" }.ifEmpty { "Nothing from earlier years yet" },
            "All entries" to "${entries.size} entries, ${entries.sumOf { it.words }} words, since ${entries.first().date}",
        ),
        text = when {
            shown.isEmpty() && query.isNotEmpty() -> "No entry has \"$query\"."
            shown.isEmpty() -> "No entries in the last ${days(showDays)}."
            else -> (if (query.isNotEmpty()) "${shown.size} entries with \"$query\":\n\n" else "") +
                shown.reversed().joinToString("\n\n") { head(it) + "\n" + it.text }
        },
        note = "Entries stay on this phone in this app's private storage; nothing is uploaded. This app has no lock or PIN of its own and cannot hide what you have typed, so keep your phone's screen lock on (or use your phone's own app lock if it has one).",
    )
}
