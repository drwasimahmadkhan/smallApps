package com.smallapps.fieldvisitlog

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.time.temporal.ChronoUnit
import java.util.Locale

data class Visit(val date: LocalDate, val client: String, val area: String, val km: Double, val order: Double, val next: LocalDate?, val note: String)

private val isoDate = Regex("""^\d{4}-\d{2}-\d{2}$""")

/**
 * Lines like "2026-12-03, Al-Shifa Clinic, Gulshan, 18, 0, 2026-12-17, doctor on leave":
 * date, client, area, km travelled, order booked (0 if none), then optionally the next visit date, then a note.
 */
fun parseVisits(text: String?, today: LocalDate): List<Visit> {
    val raw = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.fields(line)
        val n = i + 1
        if (p.size < 5 || p[1].isEmpty()) fail("Line $n: write date, client, area, km, order (0 if none), next visit, note, like \"2026-12-03, Al-Shifa Clinic, Gulshan, 18, 0, 2026-12-17, call back\".")
        val date = Dates.parse(p[0], "the date on line $n")
        if (date.isAfter(today)) fail("Line $n: the visit date is after today.")
        val rest = p.drop(5)
        val next = rest.firstOrNull()?.takeIf { isoDate.matches(it) }?.let { Dates.parse(it, "the next visit date on line $n") }
        if (next != null && !next.isAfter(date)) fail("Line $n: the next visit must be after the visit date.")
        val note = (if (rest.firstOrNull()?.let { it.isEmpty() || isoDate.matches(it) } == true) rest.drop(1) else rest).joinToString(", ").trim()
        Visit(date, p[1], p[2], Num.parse(p[3], "Km on line $n", min = 0.0, max = 2000.0), Num.parse(p[4], "Order on line $n", min = 0.0, max = 1e11), next, note)
    }
    // One spelling per client: the first one typed.
    val names = raw.groupBy { it.client.lowercase() }.mapValues { it.value[0].client }
    return raw.map { it.copy(client = names[it.client.lowercase()]!!) }
}

private val short = DateTimeFormatter.ofPattern("d MMM yyyy", Locale.US)

fun buildSpec() = AppSpec(
    title = "Field Visit Log",
    tagline = "Client visits with notes",
    fields = listOf(
        Field("visits", "Visits: date, client, area, km, order, next visit, note", FieldType.MULTILINE,
            "2026-10-20, Hamza Chemist, Malir, 35, 8000, , slow payer\n2026-11-10, Fazal Medical, Korangi, 30, 22000\n2026-12-01, Medicare Pharmacy, Saddar, 12, 45000, , monthly order\n" +
                "2026-12-03, Al-Shifa Clinic, Gulshan, 18, 0, 2026-12-17, doctor on leave, come back\n2026-12-08, City Hospital store, Clifton, 25, 120000, , quarterly stock\n" +
                "2026-12-15, Medicare Pharmacy, Saddar, 12, 0, 2026-12-22, wants the new price list",
            help = "Order is the amount booked on that visit (0 if none). Leave next visit empty if none is planned."),
        Field("from", "Report from", FieldType.DATE, Dates.today().take(8) + "01"),
        Field("to", "Report to", FieldType.DATE, Dates.today()),
        Field("rate", "Travel allowance per km (example rate)", default = "15", help = "Use your company's rate."),
        Field("stale", "Flag clients not visited for (days)", default = "30"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val all = parseVisits(v["visits"], today)
    if (all.isEmpty()) fail("Add at least one visit.")
    val from = Dates.parse(v["from"], "the report start")
    val to = Dates.parse(v["to"], "the report end")
    if (to.isBefore(from)) fail("The report end is before its start.")
    if (ChronoUnit.DAYS.between(from, to) > 3660) fail("Pick a report period of 10 years or less.")
    val rate = Num.parse(v["rate"], "Allowance per km", min = 0.0, max = 10000.0)
    val stale = Num.parseInt(v["stale"], "Days before flagging", min = 1, max = 3650)
    val period = all.filter { !it.date.isBefore(from) && !it.date.isAfter(to) }
    val km = period.sumOf { it.km }
    val withOrder = period.filter { it.order > 0 }
    val latest = all.groupBy { it.client }.mapValues { e -> e.value.maxWith(compareBy<Visit> { it.date }.thenBy { all.indexOf(it) }) }
    fun since(c: String) = ChronoUnit.DAYS.between(latest[c]!!.date, today)
    val cold = latest.keys.filter { since(it) >= stale }.sortedByDescending { since(it) }
    val planned = latest.values.mapNotNull { l -> l.next?.let { l.client to it } }.sortedBy { it.second }
    Output(
        items = listOf(
            "Visits from ${from.format(short)} to ${to.format(short)}" to "${period.size} visits to ${period.map { it.client }.distinct().size} clients",
            "Orders booked" to Num.fmt(withOrder.sumOf { it.order }, 0) + if (period.isEmpty()) "" else " from ${withOrder.size} of ${period.size} visits (${Num.pct(withOrder.size * 100.0 / period.size, 0)})",
            "Distance travelled" to "${Num.fmtSmart(Num.round(km, 1))} km",
            "Travel claim at ${Num.fmtSmart(rate)} per km" to Num.fmt(km * rate, 0),
            "Not visited for $stale+ days" to cold.joinToString(", ") { "$it (${since(it)} days)" }.ifEmpty { "None" },
            "Next visits planned" to planned.joinToString(", ") { (c, dt) -> "$c " + if (dt.isBefore(today)) "(missed, was $dt)" else dt.toString() }.ifEmpty { "None" },
        ),
        columns = listOf("Client", "Area", "Last visit", "Days ago", "Visits", "Orders", "Last note"),
        rows = latest.keys.sortedByDescending { since(it) }.map { c ->
            val mine = period.filter { it.client == c }
            listOf(c, latest[c]!!.area.ifEmpty { "—" }, latest[c]!!.date.toString(), "${since(c)}", "${mine.size}", Num.fmt(mine.sumOf { it.order }, 0), latest[c]!!.note.ifEmpty { "—" })
        },
        note = "Visits and orders in the table count only the report period; last visit and days ago use the whole log. " +
            "The next visit comes from each client's latest visit.",
    )
}
