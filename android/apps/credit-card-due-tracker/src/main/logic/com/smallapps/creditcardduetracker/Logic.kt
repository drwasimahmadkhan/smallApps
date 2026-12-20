package com.smallapps.creditcardduetracker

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

data class Card(val name: String, val limit: Double, val used: Double, val dueDay: Int, val minPct: Double)

/** Lines like "Visa gold, 200000, 45000, 28" (card, limit, amount used, due day of month), optional minimum payment % at the end. */
fun parseCards(text: String?): List<Card> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.fields(line, 4..5)
        if (p.size !in 4..5) fail("Line ${i + 1}: write card, limit, used, due day (and minimum payment %).")
        Card(p[0].ifEmpty { "Card ${i + 1}" }, Num.parse(p[1], "Limit on line ${i + 1}", positive = true, max = 1e10), Num.parse(p[2], "Used on line ${i + 1}", min = 0.0, max = 1e10),
            Num.parseInt(p[3], "Due day on line ${i + 1}", min = 1, max = 31), p.getOrNull(4)?.let { Num.parse(it, "Minimum % on line ${i + 1}", min = 0.0, max = 100.0) } ?: 5.0)
    }
    if (out.isEmpty()) fail("Add at least one card.")
    return out
}

/** Next date with that day of month, on or after today; short months use their last day. */
fun nextDue(day: Int, today: LocalDate): LocalDate {
    fun inMonth(d: LocalDate) = d.withDayOfMonth(minOf(day, d.lengthOfMonth()))
    val here = inMonth(today)
    return if (here.isBefore(today)) inMonth(today.plusMonths(1).withDayOfMonth(1)) else here
}

fun buildSpec() = AppSpec(
    title = "Credit Card Due Tracker",
    tagline = "Cards, limits and due dates",
    fields = listOf(
        Field("cards", "Cards: name, limit, used, due day", FieldType.MULTILINE, "Visa gold, 200000, 45000, 28\nMastercard, 100000, 62000, 5"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
        Field("alert", "Warn when a card uses more than (% of its limit)", default = "30", help = "Keeping use under about 30% is usually advised."),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val cards = parseCards(v["cards"]).map { it to nextDue(it.dueDay, today) }.sortedBy { it.second }
    val limit = cards.sumOf { it.first.limit }; val used = cards.sumOf { it.first.used }
    val alert = Num.parse(v["alert"], "Warning level", min = 1.0, max = 100.0)
    val high = cards.filter { it.first.used / it.first.limit * 100 > alert }
    Output(
        items = listOf("Total used" to "${Num.fmt(used, 0)} of ${Num.fmt(limit, 0)}", "Use of limit" to Num.pct(used / limit * 100, 0),
            "Next payment due" to (cards.firstOrNull { it.first.used > 0 }?.let { "${it.first.name}, ${Dates.long(it.second)}" } ?: "Nothing to pay"),
            "Pay in full" to Num.fmt(used, 0), "Credit still available" to Num.fmt(cards.sumOf { maxOf(0.0, it.first.limit - it.first.used) }, 0),
            "Minimum payments" to Num.fmt(cards.sumOf { it.first.used * it.first.minPct / 100 }, 0)),
        columns = listOf("Card", "Due", "Days", "Used", "Use %", "Minimum"),
        rows = cards.map { (c, d) -> listOf(c.name, d.toString(), ChronoUnit.DAYS.between(today, d).let { if (it == 0L) "Today" else "$it" }, Num.fmt(c.used, 0), Num.pct(c.used / c.limit * 100, 0), Num.fmt(c.used * c.minPct / 100, 0)) },
        note = (if (high.isNotEmpty()) "${high.joinToString { it.first.name }} above ${Num.fmtSmart(alert)}% of the limit. " else "") +
            "Paying only the minimum adds interest on the rest. Check each statement for the exact due amount.",
    )
}
