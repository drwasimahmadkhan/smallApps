package com.smallapps.simplecalendarnotes

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.DateTimeException
import java.time.LocalDate
import java.time.MonthDay
import java.time.YearMonth
import java.time.format.DateTimeFormatter
import java.util.Locale

/** A note on one date, or (when [date] is null) on the same day every year. */
data class DayNote(val date: LocalDate?, val yearly: MonthDay?, val text: String, val line: Int) {
    fun on(d: LocalDate) = if (date != null) date == d else yearly!!.atYear(d.year) == d
    /** The next day on or after [from] that this note falls on, or null for a past one-off note. */
    fun nextFrom(from: LocalDate): LocalDate? = date?.takeIf { !it.isBefore(from) }
        ?: yearly?.let { y -> y.atYear(from.year).let { if (it.isBefore(from)) y.atYear(from.year + 1) else it } }
}

private val LINE = Regex("""^(\d{4}-\d{1,2}-\d{1,2}|\d{1,2}-\d{1,2})(?:\s*[:|]\s*|\s+|$)(.*)$""")

/** Lines like "2026-12-18: Ali's parent-teacher meeting", or "03-14: Sara's birthday" for every year. */
fun parseNotes(text: String?): List<DayNote> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.size > 5000) fail("Keep to 5,000 notes or fewer.")
    return lines.mapIndexed { i, line ->
        val n = i + 1
        val m = LINE.matchEntire(line) ?: fail("Line $n: start with the date, like \"2026-12-18: PTM at school\" (or \"03-14: Sara's birthday\" for every year).")
        val text2 = m.groupValues[2].trim()
        if (text2.isEmpty()) fail("Line $n has a date but no note.")
        val d = m.groupValues[1]
        if (d.length > 5) DayNote(Dates.parse(d, "the date on line $n"), null, text2, i)
        else {
            val (mm, dd) = d.split("-").map { it.toInt() }
            val md = try { MonthDay.of(mm, dd) } catch (e: DateTimeException) { fail("Line $n: $d is not a real day of the year (write month-day, like 03-14).") }
            DayNote(null, md, text2, i)
        }
    }
}

fun parseMonth(s: String?, today: LocalDate): YearMonth {
    val t = s.orEmpty().trim()
    if (t.isEmpty()) return YearMonth.from(today)
    val m = Regex("""^(\d{4})-(\d{1,2})$""").matchEntire(t) ?: fail("Write the month as YYYY-MM, like 2026-12.")
    val mo = m.groupValues[2].toInt()
    if (mo !in 1..12) fail("The month must be 01 to 12.")
    val y = m.groupValues[1].toInt()
    if (y !in 1900..2200) fail("The year must be from 1900 to 2200.")
    return YearMonth.of(y, mo)
}

/** A month grid, Monday first: [16] is today and 2* a day with notes. */
fun grid(month: YearMonth, today: LocalDate, has: (LocalDate) -> Boolean): String {
    val sb = StringBuilder(month.atDay(1).format(DateTimeFormatter.ofPattern("MMMM yyyy", Locale.US))).append("\n Mo  Tu  We  Th  Fr  Sa  Su\n")
    val row = StringBuilder("    ".repeat(month.atDay(1).dayOfWeek.value - 1))
    for (day in 1..month.lengthOfMonth()) {
        val d = month.atDay(day)
        val num = String.format(Locale.US, "%2d", day)
        row.append(if (d == today) "[$num]" else " $num" + if (has(d)) "*" else " ")
        if (d.dayOfWeek.value == 7 || day == month.lengthOfMonth()) { sb.append(row.toString().trimEnd()).append('\n'); row.clear() }
    }
    return sb.append("* has notes, [ ] today").toString()
}

private val dayFmt = DateTimeFormatter.ofPattern("EEE d MMM", Locale.US)

fun buildSpec() = AppSpec(
    title = "Simple Calendar Notes",
    tagline = "Notes per calendar day",
    fields = listOf(
        Field("notes", "Notes: date: note", FieldType.MULTILINE,
            "2026-12-02: Electricity bill paid, Rs 8,450\n2026-12-10: Dentist 5 pm, Dr. Hina\n2026-12-16: Pay school fee (last date)\n" +
                "2026-12-16: Call the plumber about the geyser\n2026-12-18: Ali's parent-teacher meeting 9 am\n12-25: Quaid-e-Azam Day, holiday\n" +
                "2026-12-31: Car token tax due\n2027-01-03: Mama's flight lands 11:40 pm\n03-14: Sara's birthday",
            help = "Write month-day without a year (like 03-14) for something on the same day every year."),
        Field("month", "Month to show (YYYY-MM)", FieldType.TEXT, "", help = "Leave empty for this month."),
        Field("search", "Search all notes", FieldType.TEXT, ""),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val notes = parseNotes(v["notes"])
    val month = parseMonth(v["month"], today)
    val q = v["search"].orEmpty().trim().lowercase()
    fun on(d: LocalDate) = notes.filter { it.on(d) }
    val days = (1..month.lengthOfMonth()).map { month.atDay(it) }
    val inMonth = days.flatMap { d -> on(d).map { d to it } }
    val soon = (1L..7L).map { today.plusDays(it) }.flatMap { d -> on(d).map { d to it } }
    val busiest = days.maxByOrNull { on(it).size }?.takeIf { on(it).size > 1 }
    val listed = if (q.isEmpty()) inMonth else notes.filter { q.split(Regex("""\s+""")).all { w -> w in it.text.lowercase() } }
        .map { (it.nextFrom(today) ?: it.date!!) to it }.sortedWith(compareBy({ it.first }, { it.second.line }))
    val label = month.atDay(1).format(DateTimeFormatter.ofPattern("MMMM yyyy", Locale.US))
    Output(
        items = listOf(
            "Today, ${today.format(dayFmt)}" to on(today).joinToString("; ") { it.text }.ifEmpty { "Nothing noted" },
            "Next 7 days" to if (soon.isEmpty()) "Nothing noted" else "${soon.size}: " + soon.joinToString("; ") { "${it.first.format(dayFmt)}, ${it.second.text}" },
            "In $label" to inMonth.map { it.first }.distinct().size.let { n -> "${inMonth.size} ${if (inMonth.size == 1) "note" else "notes"} on $n ${if (n == 1) "day" else "days"}" },
            "Busiest day" to (busiest?.let { "${it.format(dayFmt)} (${on(it).size} notes)" } ?: "—"),
            "Search" to if (q.isEmpty()) "Type a word to search every month" else if (listed.isEmpty()) "No note has \"$q\"" else "${listed.size} found",
        ),
        text = grid(month, today) { on(it).isNotEmpty() },
        columns = listOf("Date", "Day", "Note"),
        rows = listed.map { (d, n) -> listOf(d.toString(), d.format(DateTimeFormatter.ofPattern("EEE", Locale.US)), n.text + if (n.yearly != null) " (every year)" else "") },
        note = if (q.isEmpty()) "The list shows $label. A yearly note on 29 February shows on 28 February in other years."
            else "Search covers every month; a yearly note is listed on its next date.",
    )
}
