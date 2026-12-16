package com.smallapps.gascylindertracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.LocalDate
import java.time.temporal.ChronoUnit

fun buildSpec() = AppSpec(
    title = "Gas Cylinder Tracker",
    tagline = "Refill dates and usage",
    fields = listOf(
        Field("dates", "Refill dates, one per line", FieldType.MULTILINE, "2026-08-20\n2026-09-24\n2026-10-27\n2026-12-02"),
        Field("kg", "Gas per refill (kg)", default = "11.8"),
        Field("price", "Price per refill (optional)", default = "3200"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val ds = v["dates"].orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, s -> Dates.parse(s, "the date on line ${i + 1}") }.sorted().distinct()
    if (ds.size < 2) fail("Add at least two refill dates.")
    val gaps = ds.zipWithNext().map { (a, b) -> ChronoUnit.DAYS.between(a, b) }
    val avg = gaps.average()
    val kg = Num.parse(v["kg"], "Gas per refill", positive = true, max = 1000.0)
    val price = v["price"]?.takeIf { it.isNotBlank() }?.let { Num.parse(it, "Price per refill", min = 0.0, max = 1e9) }
    val next: LocalDate = ds.last().plusDays(Math.round(avg))
    val today = Dates.parse(v["today"], "Today")
    val left = ChronoUnit.DAYS.between(today, next)
    Output(
        items = listOf("Next refill around" to Dates.long(next), "Days left" to if (left >= 0) "$left" else "Due ${-left} days ago",
            "A cylinder lasts" to "${Num.fmt(avg, 1)} days", "Gas per day" to "${Num.fmt(kg / avg, 2)} kg",
            "Shortest and longest" to "${gaps.minOrNull()} and ${gaps.maxOrNull()} days", "Refills a year at this rate" to Num.fmt(365 / avg, 1)) +
            (if (price != null && price > 0) listOf("Cost per month" to Num.fmt(price * 30 / avg), "Cost per year" to Num.fmt(price * 365 / avg, 0)) else emptyList()),
        columns = listOf("From", "To", "Days"), rows = ds.zipWithNext().map { (a, b) -> listOf(a.toString(), b.toString(), "${ChronoUnit.DAYS.between(a, b)}") },
        note = "Check the cylinder, regulator and pipe for leaks with soapy water, never with a flame.",
    )
}
