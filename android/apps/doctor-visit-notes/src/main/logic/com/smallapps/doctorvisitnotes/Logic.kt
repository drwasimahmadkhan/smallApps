package com.smallapps.doctorvisitnotes

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.temporal.ChronoUnit

private val GROUPED = Regex("""^\d{1,3}((,\d{3})+|(,\d{2})*,\d{3})(\.\d+)?$""")

/** Rupees, with or without thousands commas (3,500 or 1,00,000); "35,00" is refused rather than read as 3500. */
fun rupees(s: String, label: String): Double {
    val t = s.trim().replace(Regex("""^(?i)rs\.?"""), "").trim()
    if (t.contains(",") && !GROUPED.matches(t)) fail("$label: \"$s\" is not an amount. Write it like 3500 or 3,500.")
    return Num.parse(t, label, min = 0.0, max = 10_000_000.0)
}

data class Visit(val date: LocalDate, val doctor: String, val place: String, val fee: Double, val notes: String, val next: LocalDate?, val line: Int)

data class Medicine(val start: LocalDate, val name: String, val perDay: Int, val days: Int?, val how: String) {
    /** Last day of the course; null for a medicine taken with no end date. */
    val end: LocalDate? get() = days?.let { start.plusDays(it - 1L) }
}

/** Lines like "2026-11-20 | Dr. Ayesha Khan | Cardiologist | 3500 | BP 150/95, cut salt | next 2026-12-20". */
fun parseVisits(text: String?, today: LocalDate): List<Visit> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add a visit, like \"2026-11-20 | Dr. Ayesha Khan | Cardiologist | 3500 | BP 150/95\".")
    if (lines.size > 1000) fail("Keep the list to 1,000 visits or fewer.")
    return lines.mapIndexed { i, line ->
        val n = i + 1
        val p = line.split("|").map { it.trim() }
        if (p.size !in 4..6 || p[1].isEmpty()) fail("Visit $n: write date | doctor | for or where | fee | notes | next date, like \"2026-11-20 | Dr. Ayesha Khan | Cardiologist | 3500 | BP 150/95 | next 2026-12-20\".")
        val date = Dates.parse(p[0], "the date of visit $n")
        if (date.isAfter(today)) fail("Visit $n is dated after today. Write a booked appointment as \"next\" on the last visit.")
        val fee = if (p[3].isEmpty()) 0.0 else rupees(p[3], "The fee of visit $n")
        var notes = p.getOrNull(4) ?: ""
        var nextText = p.getOrNull(5)
        // "next ..." may also sit in the notes place when a visit has no notes.
        if (nextText == null && notes.lowercase().startsWith("next ")) { nextText = notes; notes = "" }
        val next = nextText?.takeIf { it.isNotEmpty() }?.let {
            if (!it.lowercase().startsWith("next")) fail("Visit $n: write the follow-up as \"next 2026-12-20\".")
            Dates.parse(it.substring(4).trim(), "the next-visit date of visit $n")
        }
        if (next != null && !next.isAfter(date)) fail("Visit $n: the next visit must be after the visit itself.")
        Visit(date, p[1], p[2], fee, notes, next, i)
    }
}

/** Lines like "2026-12-10 | Augmentin 625mg | 2 | 7 days | after food": start, medicine, times a day, how many days (or "ongoing"), how to take. */
fun parseMedicines(text: String?): List<Medicine> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.size > 1000) fail("Keep the list to 1,000 medicines or fewer.")
    return lines.mapIndexed { i, line ->
        val n = i + 1
        val p = line.split("|").map { it.trim() }
        if (p.size !in 4..5 || p[1].isEmpty()) fail("Medicine $n: write start date | medicine | times a day | days | how, like \"2026-12-10 | Augmentin 625mg | 2 | 7 days | after food\".")
        val start = Dates.parse(p[0], "the start date of medicine $n")
        val perDay = Num.parseInt(p[2].lowercase().replace(Regex("""\s*(x|times)?\s*(a|per)?\s*day$|\s*x$"""), "").trim(), "Times a day for ${p[1]}", min = 1, max = 24)
        val d = p[3].lowercase()
        val days = if (d in setOf("ongoing", "continue", "long term", "long-term")) null
            else Num.parseInt(d.removeSuffix("days").removeSuffix("day").trim(), "Days for ${p[1]} (or write ongoing)", min = 1, max = 3650)
        Medicine(start, p[1], perDay, days, p.getOrNull(4) ?: "")
    }
}

private fun inDays(n: Long) = when (n) { 0L -> "today"; 1L -> "tomorrow"; -1L -> "yesterday"; else -> if (n > 0) "in $n days" else "${-n} days ago" }
private fun rs(x: Double) = "Rs " + Num.fmt(x, 0)

/** Every word of the search must appear somewhere in the text (any case). */
fun matches(query: String, vararg text: String): Boolean {
    val hay = text.joinToString(" ").lowercase()
    return query.lowercase().split(Regex("""\s+""")).filter { it.isNotEmpty() }.all { it in hay }
}

fun buildSpec() = AppSpec(
    title = "Doctor Visit Notes",
    tagline = "Notes and prescriptions per visit",
    fields = listOf(
        Field("visits", "Visits: date | doctor | for or where | fee | notes | next date", FieldType.MULTILINE,
            "2026-09-12 | Dr. Bilal Ahmed | GP, Al-Shifa Clinic | 1500 | Fever and cough, chest clear\n" +
                "2026-10-05 | Dr. Sana Malik | Skin specialist | 3000 | Eczema on both hands | next 2026-11-05\n" +
                "2026-11-08 | Dr. Sana Malik | Skin specialist | 3000 | Much better, continue cream for 2 weeks\n" +
                "2026-11-20 | Dr. Ayesha Khan | Cardiologist | 3,500 | BP 150/95, ECG normal, cut salt, walk 30 min daily | next 2026-12-20\n" +
                "2026-12-10 | Dr. Bilal Ahmed | GP, Al-Shifa Clinic | 1500 | Throat infection, rest 3 days | next 2026-12-14"),
        Field("meds", "Prescriptions: start date | medicine | times a day | days | how", FieldType.MULTILINE,
            "2026-10-05 | Hydrocortisone cream 1% | 2 | 30 days | thin layer\n2026-11-20 | Amlodipine 5mg | 1 | ongoing | morning\n" +
                "2026-12-10 | Augmentin 625mg | 3 | 7 days | after food\n2026-12-10 | Panadol 500mg | 3 | 3 days | only if fever",
            help = "Copy each line from your own prescription; the lines here are only examples. Write \"ongoing\" for a medicine with no end date. A medicine started on the same day as a visit is shown with that doctor."),
        Field("search", "Search (doctor, illness, medicine)", FieldType.TEXT, ""),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val visits = parseVisits(v["visits"], today)
    val meds = parseMedicines(v["meds"])
    val q = v["search"].orEmpty().trim()
    fun medsOn(d: LocalDate) = meds.filter { it.start == d }
    fun doctorOn(d: LocalDate) = visits.filter { it.date == d }.joinToString(" / ") { it.doctor }
    val shown = visits.filter { vi -> matches(q, vi.date.toString(), vi.doctor, vi.place, vi.notes, medsOn(vi.date).joinToString(" ") { it.name }) }
        .sortedWith(compareByDescending<Visit> { it.date }.thenByDescending { it.line })
    val shownMeds = meds.filter { m -> matches(q, m.name, m.how, doctorOn(m.start)) }
    // A follow-up is kept once the same doctor is seen again after the visit that asked for it.
    val pending = visits.filter { vi -> vi.next != null && visits.none { it.doctor.equals(vi.doctor, true) && it.date.isAfter(vi.date) } }
        .filter { vi -> matches(q, vi.doctor, vi.place, vi.notes) }
    val upcoming = pending.filter { !it.next!!.isBefore(today) }.minByOrNull { it.next!! }
    val missed = pending.filter { it.next!!.isBefore(today) }.sortedBy { it.next }
    val now = shownMeds.filter { !it.start.isAfter(today) && (it.end == null || !it.end!!.isBefore(today)) }
    val later = shownMeds.filter { it.start.isAfter(today) }
    val doctors = shown.map { it.doctor.lowercase() }.distinct().size
    val year = shown.filter { it.date.year == today.year }.sumOf { it.fee }
    fun medLine(m: Medicine): String {
        val who = doctorOn(m.start).ifEmpty { "no visit that day" }
        val left = m.end?.let { e ->
            val d = ChronoUnit.DAYS.between(today, e) + 1
            if (d == 1L) "last day today, ${m.perDay} ${if (m.perDay == 1) "dose" else "doses"} left" else "$d days left (to ${e}), ${d * m.perDay} doses incl. today"
        } ?: "ongoing since ${m.start}"
        return "${m.name}: ${m.perDay} a day" + (if (m.how.isNotEmpty()) ", ${m.how}" else "") + ", $left ($who)"
    }
    Output(
        items = listOf(
            "Visits" to if (shown.isEmpty()) "No visit matches \"$q\"" else "${shown.size} ${if (shown.size == 1) "visit" else "visits"} to $doctors ${if (doctors == 1) "doctor" else "doctors"}",
            "Fees paid" to "${rs(shown.sumOf { it.fee })} (${rs(year)} in ${today.year})",
            "Next follow-up" to (upcoming?.let { "${it.doctor} on ${it.next} (${inDays(ChronoUnit.DAYS.between(today, it.next))})" } ?: "None booked"),
            "Missed follow-up" to if (missed.isEmpty()) "None" else missed.joinToString("; ") { "${it.doctor}, was due ${it.next} (${inDays(ChronoUnit.DAYS.between(today, it.next))})" },
            "Medicines now" to if (now.isEmpty()) "None" else "${now.size}: " + now.joinToString(", ") { it.name },
            "Courses finished" to "${shownMeds.count { it.end?.isBefore(today) == true }}",
        ),
        text = if (now.isEmpty() && later.isEmpty()) null else
            (if (now.isEmpty()) "" else "Taking now:\n" + now.joinToString("\n") { medLine(it) }) +
                (if (later.isEmpty()) "" else (if (now.isEmpty()) "" else "\n") + "Starting later:\n" + later.joinToString("\n") { "${it.name}: from ${it.start}, ${it.perDay} a day" }),
        columns = listOf("Date", "Doctor", "For / where", "Fee", "Notes", "Medicines given"),
        rows = shown.map { vi ->
            listOf(vi.date.toString(), vi.doctor, vi.place, rs(vi.fee), vi.notes + (vi.next?.let { " (next $it)" } ?: ""), medsOn(vi.date).joinToString(", ") { it.name }.ifEmpty { "—" })
        },
        note = "Doses left count today's doses as still to take. This is a notebook, not medical advice: follow your doctor's instructions on the prescription.",
    )
}
