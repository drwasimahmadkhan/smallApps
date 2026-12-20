package com.smallapps.gascylindertracker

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

data class Refill(val date: LocalDate, val price: Double?)

fun days(n: Long) = if (n == 1L) "1 day" else "$n days"

/** Lines like "2026-08-20" or "2026-08-20, 3,200" (the price paid that time is optional). */
fun parseRefills(text: String?, today: LocalDate): List<Refill> {
    val list = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.fields(line, 1..2)
        if (p.size > 2) fail("Line ${i + 1}: write the date and, if you like, the price, like \"2026-08-20, 3200\".")
        val d = Dates.parse(p[0], "the date on line ${i + 1}")
        if (d.isAfter(today)) fail("Line ${i + 1}: ${p[0]} is after today.")
        Refill(d, p.getOrNull(1)?.takeIf { it.isNotEmpty() }?.let { Num.parse(it, "Price on line ${i + 1}", min = 0.0, max = 1e7) })
    }.sortedBy { it.date }
    list.zipWithNext().firstOrNull { (a, b) -> a.date == b.date }?.let { fail("${it.first.date} is listed twice. Write each refill once.") }
    if (list.size < 2) fail("Add at least two refill dates.")
    return list
}

fun buildSpec() = AppSpec(
    title = "Gas Cylinder Tracker",
    tagline = "Refill dates and usage",
    fields = listOf(
        Field("dates", "Refill dates, one per line (add \", price\" if you like)", FieldType.MULTILINE, "2026-08-20\n2026-09-24\n2026-10-27\n2026-12-02"),
        Field("kg", "Gas per refill (kg)", default = "11.8", help = "A domestic LPG cylinder in Pakistan holds 11.8 kg."),
        Field("price", "Usual price per refill (optional)", default = "3200", help = "Used for refills with no price of their own. Example price; enter what you pay."),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val ds = parseRefills(v["dates"], today)
    val gaps = ds.zipWithNext().map { (a, b) -> ChronoUnit.DAYS.between(a.date, b.date) }
    val span = ChronoUnit.DAYS.between(ds.first().date, ds.last().date).toDouble()
    val avg = span / gaps.size
    val kg = Num.parse(v["kg"], "Gas per refill", positive = true, max = 1000.0)
    val usual = v["price"]?.takeIf { it.isNotBlank() }?.let { Num.parse(it, "Price per refill", min = 0.0, max = 1e7) }
    val next: LocalDate = ds.last().date.plusDays(Math.round(avg))
    val left = ChronoUnit.DAYS.between(today, next)
    // Each refill except the last was used up over the gap after it, so spending per day is (their prices) / (days they lasted).
    val used = ds.dropLast(1).map { it.price ?: usual }
    val cost = if (used.any { it == null }) null else used.sumOf { it!! } / span
    val lastPrice = ds.last().price ?: usual
    Output(
        items = listOf("Next refill around" to Dates.long(next), "Days left" to when { left > 0 -> "$left"; left == 0L -> "Due today"; else -> "Due ${days(-left)} ago" },
            "A cylinder lasts" to "${Num.fmt(avg, 1)} days", "Gas per day" to "${Num.fmt(kg / avg, 2)} kg",
            "Shortest and longest" to "${gaps.min()} and ${gaps.max()} days", "Refills a year at this rate" to Num.fmt(365 / avg, 1)) +
            (if (cost != null && cost > 0) listOf("Cost per month" to Num.fmt(cost * 30, 0), "Cost per year" to Num.fmt(cost * 365, 0)) else emptyList()) +
            (if (lastPrice != null && lastPrice > 0) listOf("Next refill budget" to Num.fmt(lastPrice, 0)) else emptyList()),
        columns = listOf("From", "To", "Days", "Price"),
        rows = ds.zipWithNext().map { (a, b) -> listOf(a.date.toString(), b.date.toString(), "${ChronoUnit.DAYS.between(a.date, b.date)}", (a.price ?: usual)?.let { Num.fmt(it, 0) } ?: "—") },
        note = (if (cost == null && used.any { it != null }) "Add a usual price, or a price on every line, to see the monthly cost. " else "") +
            "A gap is from one refill to the next. Check the cylinder, regulator and pipe for leaks with soapy water, never with a flame.",
    )
}
