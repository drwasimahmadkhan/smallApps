package com.smallapps.utilitymeterreadings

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

data class Reading(val date: LocalDate, val value: Double)

/** Lines like "2026-11-01 12345". */
fun parseReadings(text: String?): List<Reading> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.words(line, 2)
        if (p.size != 2) fail("Line ${i + 1}: write the date and the meter reading, like \"2026-11-01 12345\".")
        Reading(Dates.parse(p[0], "the date on line ${i + 1}"), Num.parse(p[1], "Reading on line ${i + 1}", min = 0.0, max = 1e12))
    }.sortedBy { it.date }
    if (out.size < 2) fail("Add at least two readings.")
    out.zipWithNext().forEach { (a, b) ->
        if (a.date == b.date) fail("Two readings share the date ${a.date}.")
        if (b.value < a.value) fail("The reading on ${b.date} is lower than the one before. Was the meter changed?")
    }
    return out
}

fun buildSpec() = AppSpec(
    title = "Utility Meter Readings",
    tagline = "Electricity and gas readings",
    fields = listOf(
        Field("kind", "Meter", FieldType.SELECT, "Electricity (units)", listOf("Electricity (units)", "Gas (cubic metres)", "Gas (hm³)", "Water (gallons)")),
        Field("r", "Readings: date, reading", FieldType.MULTILINE, "2026-09-01 10230\n2026-10-01 10598\n2026-11-01 10861\n2026-11-20 11004"),
        Field("price", "Average price per unit (optional)", default = ""),
    ),
) { v ->
    val rs = parseReadings(v["r"])
    val price = v["price"]?.takeIf { it.isNotBlank() }?.let { Num.parse(it, "Price per unit", min = 0.0, max = 1e6) }
    val unit = v["kind"].orEmpty().substringAfter("(").substringBefore(")")
    val periods = rs.zipWithNext().map { (a, b) -> Triple(a, b, ChronoUnit.DAYS.between(a.date, b.date)) }
    val lastRate = periods.last().let { (it.second.value - it.first.value) / it.third }
    val avgRate = (rs.last().value - rs.first().value) / ChronoUnit.DAYS.between(rs.first().date, rs.last().date)
    Output(
        items = listOf("Used since last reading" to "${Num.fmtSmart(rs.last().value - rs[rs.size - 2].value, 2)} $unit",
            "Per day lately" to "${Num.fmt(lastRate, 1)} $unit", "Per day overall" to "${Num.fmt(avgRate, 1)} $unit", "30-day estimate" to "${Num.fmt(lastRate * 30, 0)} $unit",
            "Total used" to "${Num.fmtSmart(rs.last().value - rs.first().value, 2)} $unit over ${ChronoUnit.DAYS.between(rs.first().date, rs.last().date)} days",
            "Expected reading on ${rs.last().date.plusDays(30)}" to Num.fmt(rs.last().value + lastRate * 30, 0)) +
            (if (price != null) listOf("30-day cost estimate" to Num.fmt(lastRate * 30 * price)) else emptyList()),
        columns = listOf("From", "To", "Days", "Used", "Per day"),
        rows = periods.map { (a, b, d) -> listOf(a.date.toString(), b.date.toString(), "$d", Num.fmtSmart(b.value - a.value, 2), Num.fmt((b.value - a.value) / d, 1)) },
        note = "Estimates use the daily rate between the last two readings. Bills use slabs and taxes, so a flat price per unit is only a rough guide.",
    )
}
