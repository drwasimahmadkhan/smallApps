package com.smallapps.namaztracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate

val PRAYERS = listOf("Fajr", "Zuhr", "Asr", "Maghrib", "Isha")

/** Lines like "2026-12-14: J P P J Q", one mark per prayer from Fajr to Isha:
 *  J with jamaat, P prayed on time, Q prayed late (qaza), M missed. */
fun parseLog(text: String?, today: LocalDate): Map<LocalDate, String> {
    val out = sortedMapOf<LocalDate, String>()
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.forEachIndexed { i, line ->
        val k = line.indexOf(':')
        if (k <= 0) fail("Line ${i + 1}: write the date, a colon, then 5 marks, like \"2026-12-14: J P P J J\".")
        val d = Dates.parse(line.substring(0, k), "the date on line ${i + 1}")
        val marks = line.substring(k + 1).filter { !it.isWhitespace() && it != ',' }.uppercase()
        if (marks.length != 5) fail("Line ${i + 1}: give exactly 5 marks, Fajr to Isha (found ${marks.length}).")
        if (marks.any { it !in "JPQM" }) fail("Line ${i + 1}: use only J (jamaat), P (prayed), Q (qaza) or M (missed).")
        if (d.isAfter(today)) fail("Line ${i + 1}: $d is after today.")
        if (d in out) fail("Line ${i + 1}: $d is written twice.")
        out[d] = marks
    }
    if (out.isEmpty()) fail("Add at least one day.")
    return out
}

/** Days in a row, ending today (or yesterday if today is not filled in yet), with all five prayed on time. */
fun streak(log: Map<LocalDate, String>, today: LocalDate): Int {
    var d = if (today in log) today else today.minusDays(1)
    var n = 0
    while (log[d]?.all { it == 'J' || it == 'P' } == true) { n++; d = d.minusDays(1) }
    return n
}

fun buildSpec() = AppSpec(
    title = "Namaz Tracker",
    tagline = "Daily prayers log",
    fields = listOf(
        Field("log", "Each day: date: Fajr Zuhr Asr Maghrib Isha", FieldType.MULTILINE,
            "2026-12-10: J P P J J\n2026-12-11: M P P J J\n2026-12-12: J J P J J\n2026-12-13: Q P J J P\n2026-12-14: J P P J J\n2026-12-15: J P P J P\n2026-12-16: J P P J J",
            help = "J with jamaat, P prayed on time, Q prayed late (qaza), M missed."),
        Field("period", "Show", FieldType.SELECT, "Last 7 days", listOf("Last 7 days", "Last 30 days", "All days logged")),
        Field("madeUp", "Missed prayers you have since made up", default = "0"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val log = parseLog(v["log"], today)
    val madeUp = Num.parseInt(v["madeUp"], "Made up", min = 0, max = 100000)
    val days = when (v["period"]) { "Last 30 days" -> 30L; "All days logged" -> null; else -> 7L }
    val from = days?.let { today.minusDays(it - 1) } ?: log.keys.first()
    val inPeriod = log.filterKeys { !it.isBefore(from) }
    val spanDays = java.time.temporal.ChronoUnit.DAYS.between(from, today) + 1
    val all = inPeriod.values.joinToString("")
    val total = all.length
    fun c(s: String, ch: Char) = s.count { it == ch }
    val per = PRAYERS.indices.map { p -> inPeriod.values.map { it[p] }.joinToString("") }
    val missedAll = log.values.sumOf { c(it, 'M') }
    Output(
        items = listOf(
            "Prayed" to if (total == 0) "Nothing logged in this period" else "${total - c(all, 'M')} of $total (${Num.pct((total - c(all, 'M')) * 100.0 / total, 1)})",
            "On time" to if (total == 0) "—" else "${c(all, 'J') + c(all, 'P')} (${Num.pct((c(all, 'J') + c(all, 'P')) * 100.0 / total, 1)})",
            "With jamaat" to "${c(all, 'J')}",
            "Missed" to "${c(all, 'M')}, prayed late ${c(all, 'Q')}",
            "Days with all 5 on time" to "${inPeriod.values.count { d -> d.all { it == 'J' || it == 'P' } }} of ${inPeriod.size} logged ($spanDays days in period)",
            "Current streak" to "${streak(log, today)} days",
            "Needs most care" to (PRAYERS.indices.filter { p -> per[p].count { it == 'M' || it == 'Q' } > 0 }
                .maxByOrNull { p -> per[p].count { it == 'M' } * 2 + per[p].count { it == 'Q' } }?.let { PRAYERS[it] } ?: "None, well done"),
            "Missed prayers still to make up" to "${(missedAll - madeUp).coerceAtLeast(0)}"),
        columns = listOf("Prayer", "On time", "Jamaat", "Qaza", "Missed", "On-time rate"),
        rows = PRAYERS.indices.map { p ->
            val s = per[p]
            listOf(PRAYERS[p], "${c(s, 'J') + c(s, 'P')}", "${c(s, 'J')}", "${c(s, 'Q')}", "${c(s, 'M')}", if (s.isEmpty()) "—" else Num.pct((c(s, 'J') + c(s, 'P')) * 100.0 / s.length, 0))
        },
        note = "Days you did not log are left out, not counted as missed. The make-up count uses every missed prayer in your log.",
    )
}
