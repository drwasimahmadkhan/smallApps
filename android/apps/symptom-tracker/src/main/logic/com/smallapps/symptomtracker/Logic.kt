package com.smallapps.symptomtracker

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
import kotlin.math.roundToInt

data class Entry(val date: LocalDate, val symptom: String, val severity: Double, val note: String)

private val FIELD_COMMA = Regex(""",\s+""")

private fun normalizeNumber(raw: String, label: String): String {
    val t = raw.trim()
    if (t.isEmpty()) fail("Enter a valid number for $label.")
    val m = Regex("""^([+-]?)(\d[\d,]*(?:\.\d+)?)$""").matchEntire(t) ?: return t
    val sign = m.groupValues[1]; val body = m.groupValues[2]
    if (!body.contains(',')) return t
    fun groupsOk(gs: List<String>): Boolean {
        if (gs.any { it.isEmpty() || !it.all { c -> c.isDigit() } }) return false
        if (gs.size == 1) return true
        val western = gs.first().length in 1..3 && gs.drop(1).all { it.length == 3 }
        val southAsian = gs.first().length in 1..3 && gs.subList(1, gs.size - 1).all { it.length == 2 } && gs.last().length == 3
        return western || southAsian
    }
    if (body.contains('.')) {
        val dot = body.indexOf('.')
        val whole = body.substring(0, dot); val frac = body.substring(dot + 1)
        val gs = whole.split(',')
        if (!groupsOk(gs)) fail("Enter a valid number for $label.")
        return sign + gs.joinToString("") + "." + frac
    }
    val gs = body.split(',')
    if (gs.any { it.isEmpty() || !it.all { c -> c.isDigit() } }) fail("Enter a valid number for $label.")
    if (gs.size == 2 && gs[1].length != 3) return sign + gs[0] + "." + gs[1]
    if (!groupsOk(gs)) fail("Enter a valid number for $label.")
    return sign + gs.joinToString("")
}

private fun splitFields(line: String): List<String> =
    (if (FIELD_COMMA.containsMatchIn(line)) line.split(FIELD_COMMA) else line.split(",")).map { it.trim() }

/** Lines like "2026-12-07, Headache, 8, missed lunch": date, symptom, severity 0 to 10, optional note. */
fun parseLog(text: String?, today: LocalDate): List<Entry> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = splitFields(line)
        if (p.size < 3 || p[1].isEmpty()) fail("Line ${i + 1}: write date, symptom, severity 0-10, like \"2026-12-07, Headache, 6\".")
        val date = Dates.parse(p[0], "the date on line ${i + 1}")
        if (date.isAfter(today)) fail("Line ${i + 1}: the date is after today.")
        val severityLabel = "Severity on line ${i + 1}"
        val severity = Num.parse(normalizeNumber(p[2], severityLabel), severityLabel, min = 0.0, max = 10.0)
        Entry(date, p[1].replaceFirstChar { it.uppercase() }, severity, p.drop(3).joinToString(", ").trim())
    }
    if (out.isEmpty()) fail("Add at least one entry, like \"2026-12-07, Headache, 6\".")
    return out.sortedBy { it.date }
}

/** Compares the average in the first and second half of the period; a change under 1 point counts as the same. */
fun trend(first: List<Number>, second: List<Number>): String {
    if (first.isEmpty() || second.isEmpty()) return "Too few entries"
    val d = second.map { it.toDouble() }.average() - first.map { it.toDouble() }.average()
    return when { d <= -1 -> "Better"; d >= 1 -> "Worse"; else -> "Same" }
}

private val dayFmt = DateTimeFormatter.ofPattern("EEE d MMM", Locale.US)

fun buildSpec() = AppSpec(
    title = "Symptom Tracker",
    tagline = "Symptoms with severity over time",
    fields = listOf(
        Field("log", "Entries: date, symptom, severity 0-10, note", FieldType.MULTILINE,
            "2026-12-03, Headache, 7, after long screen time\n2026-12-04, Headache, 6\n2026-12-05, Acidity, 4, after biryani\n2026-12-07, Headache, 8, missed lunch\n" +
                "2026-12-08, Back pain, 3\n2026-12-09, Acidity, 5, late dinner\n2026-12-11, Headache, 4\n2026-12-12, Back pain, 5, lifted gas cylinder\n" +
                "2026-12-13, Headache, 3\n2026-12-15, Headache, 2, slept well\n2026-12-16, Acidity, 3",
            help = "Severity: 0 none, 1-3 mild, 4-6 moderate, 7-10 severe."),
        Field("focus", "Symptom to look at (blank for the most frequent)", FieldType.TEXT, ""),
        Field("days", "Period", FieldType.SELECT, "14 days", listOf("14 days", "30 days", "90 days")),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val n = Num.parseInt(v["days"]?.substringBefore(" "), "Period", min = 2, max = 365)
    val from = today.minusDays(n - 1L); val mid = from.plusDays(n / 2L)
    val list = parseLog(v["log"], today).filter { !it.date.isBefore(from) }
    val groups = list.groupBy { it.symptom.lowercase() }.values
        .sortedWith(compareByDescending<List<Entry>> { g -> g.map { it.date }.distinct().size }.thenByDescending { g -> g.map { it.severity }.average() }.thenBy { it[0].symptom })
    fun days(g: List<Entry>) = g.map { it.date }.distinct().size
    fun half(g: List<Entry>) = trend(g.filter { it.date.isBefore(mid) }.map { it.severity }, g.filter { !it.date.isBefore(mid) }.map { it.severity })
    val want = v["focus"].orEmpty().trim()
    val focus = if (want.isEmpty()) groups.firstOrNull() else groups.firstOrNull { it[0].symptom.equals(want, true) }
    val focusName = focus?.get(0)?.symptom ?: want.ifEmpty { "Symptom" }.replaceFirstChar { it.uppercase() }
    val worst = list.maxByOrNull { it.severity }
    val firstHalf = (n / 2); val secondHalf = n - firstHalf
    Output(
        items = listOf(
            "Most frequent" to (groups.firstOrNull()?.let { "${it[0].symptom}, ${days(it)} of $n days" } ?: "No entries in the last $n days"),
            "Worst" to (worst?.let { "${it.symptom} ${Num.fmtSmart(it.severity, 2)}/10 on ${it.date.format(dayFmt)}" } ?: "—"),
            "Symptom-free days" to "${n - list.map { it.date }.distinct().size} of $n",
            "Severe days (7 or more)" to "${list.filter { it.severity >= 7.0 }.map { it.date }.distinct().size}",
            "$focusName trend" to if (focus == null) "No entries in this period" else when (half(focus)) {
                "Better" -> "Getting better"; "Worse" -> "Getting worse"; "Same" -> "About the same"; else -> "Too few entries to compare"
            }.let { t ->
                val a = focus.filter { it.date.isBefore(mid) }; val b = focus.filter { !it.date.isBefore(mid) }
                if (a.isEmpty() || b.isEmpty()) t else "$t: average ${Num.fmt(a.map { it.severity }.average(), 1)} in the first $firstHalf days, ${Num.fmt(b.map { it.severity }.average(), 1)} in the last $secondHalf"
            },
            "$focusName average" to (focus?.let { "${Num.fmt(it.map { e -> e.severity }.average(), 1)} over ${days(it)} days" } ?: "—"),
        ),
        text = focus?.joinToString("\n") { e -> "${e.date.format(dayFmt)}  ${"#".repeat(e.severity.roundToInt().coerceIn(0, 10)).padEnd(10)}  ${Num.fmtSmart(e.severity, 2)}" + if (e.note.isBlank()) "" else "  ${e.note}" },
        columns = listOf("Symptom", "Days", "Average", "Worst", "Latest", "Trend"),
        rows = groups.map { g -> listOf(g[0].symptom, "${days(g)}", Num.fmt(g.map { it.severity }.average(), 1), Num.fmtSmart(g.maxOf { it.severity }, 2), "${Num.fmtSmart(g.last().severity, 2)} on ${g.last().date.format(dayFmt)}", half(g)) },
        note = "A log to show your doctor, not a diagnosis. See a doctor if a symptom is severe, new or getting worse. " +
            "Get urgent help for chest pain, trouble breathing, sudden weakness or a very bad headache that came on suddenly.",
    )
}
