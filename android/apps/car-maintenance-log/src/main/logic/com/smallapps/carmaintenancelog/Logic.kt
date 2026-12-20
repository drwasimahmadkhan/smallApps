package com.smallapps.carmaintenancelog

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.LocalDate
import java.time.temporal.ChronoUnit

data class Service(val name: String, val lastKm: Double, val everyKm: Double?, val lastDate: LocalDate, val everyMonths: Int?)

/** Lines like "Engine oil, 48200, 5000, 2026-09-10, 6": service, km when last done, every km, date last done, every months. Use - to skip a limit. */
fun parseServices(text: String?): List<Service> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.fields(line, 5)
        if (p.size != 5 || p[0].isEmpty()) fail("Line ${i + 1}: write service, last km, every km, last date, every months, like \"Engine oil, 48200, 5000, 2026-09-10, 6\".")
        val ek = if (p[2] == "-" || p[2].isEmpty()) null else Num.parse(p[2], "Every km on line ${i + 1}", positive = true, max = 1e6)
        val em = if (p[4] == "-" || p[4].isEmpty()) null else Num.parseInt(p[4], "Every months on line ${i + 1}", min = 1, max = 240)
        if (ek == null && em == null) fail("Line ${i + 1}: give a km interval, a months interval or both.")
        Service(p[0], Num.parse(p[1], "Last km on line ${i + 1}", min = 0.0, max = 5e6), ek, Dates.parse(p[3], "the date on line ${i + 1}"), em)
    }
    if (out.isEmpty()) fail("Add at least one service.")
    return out
}

fun buildSpec() = AppSpec(
    title = "Car Maintenance Log",
    tagline = "Services and reminders",
    fields = listOf(
        Field("km", "Odometer now (km)", default = "52900"),
        Field("perMonth", "You drive about (km a month)", default = "1500"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
        Field("list", "Services: name, last km, every km, last date, every months", FieldType.MULTILINE,
            "Engine oil, 48200, 5000, 2026-09-10, 6\nAir filter, 40000, 10000, 2026-02-15, 12\nBrake pads, 30000, 25000, 2025-06-01, -\nBattery, 0, -, 2024-11-20, 24\nTuning, 45000, 15000, 2026-04-05, 12\nToken tax, 0, -, 2026-07-01, 12"),
        Field("soon", "Remind when within (km)", default = "500"),
    ),
) { v ->
    val km = Num.parse(v["km"], "Odometer", min = 0.0, max = 5e6); val per = Num.parse(v["perMonth"], "Km a month", min = 10.0, max = 50_000.0)
    val today = Dates.parse(v["today"], "today"); val soonKm = Num.parse(v["soon"], "Remind distance", min = 0.0, max = 100_000.0)
    val rows = parseServices(v["list"]).map { s ->
        if (s.lastKm > km) fail("${s.name}: last done at ${Num.fmt(s.lastKm, 0)} km, more than the odometer now.")
        if (s.lastDate.isAfter(today)) fail("${s.name}: the date last done, ${s.lastDate}, is after today.")
        val kmLeft = s.everyKm?.let { s.lastKm + it - km }
        val byDate = s.everyMonths?.let { s.lastDate.plusMonths(it.toLong()) }
        val byKmDate = kmLeft?.let { today.plusDays(Math.round(it / per * 30.4375)) }
        val due = listOfNotNull(byDate, byKmDate).min()
        val daysLeft = ChronoUnit.DAYS.between(today, due)
        val status = when { (kmLeft != null && kmLeft <= 0) || daysLeft < 0 -> "Overdue"; (kmLeft != null && kmLeft <= soonKm) || daysLeft <= 30 -> "Due soon"; else -> "OK" }
        listOf(s.name, kmLeft?.let { if (it >= 0) "${Num.fmt(it, 0)} km left" else "${Num.fmt(-it, 0)} km over" } ?: "—", due.toString(), status)
    }.sortedBy { it[2] }
    Output(
        items = listOf("Overdue" to rows.filter { it[3] == "Overdue" }.joinToString(", ") { it[0] }.ifEmpty { "None" },
            "Due soon" to rows.filter { it[3] == "Due soon" }.joinToString(", ") { it[0] }.ifEmpty { "None" },
            "Next up" to (rows.firstOrNull { it[3] == "OK" }?.let { "${it[0]} by ${it[2]}" } ?: "—")),
        columns = listOf("Service", "Distance", "Due by", "Status"), rows = rows,
        note = "The due date is whichever comes first: the time limit or when you'll reach the km limit at your usual driving. " +
            "Due soon means within your reminder distance or 30 days. Check your car's manual for intervals.",
    )
}
