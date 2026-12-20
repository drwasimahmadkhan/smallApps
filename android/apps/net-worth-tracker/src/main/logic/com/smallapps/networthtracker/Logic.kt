package com.smallapps.networthtracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.temporal.ChronoUnit
import kotlin.math.abs

/**
 * Lines like "Gold (5 tola), 1,250,000": the value is the last field and may use grouping commas;
 * a name may itself hold commas ("Plot, phase 2, 5000000").
 */
fun items(text: String?, what: String): List<Pair<String, Double>> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.size > 500) fail("Keep the $what list to 500 lines or fewer.")
    return lines.mapIndexed { i, line ->
        val p = Rows.fields(line)
        val name = p.dropLast(1).joinToString(", ").trim()
        if (p.size < 2 || name.isEmpty()) fail("$what line ${i + 1}: write name, value, like \"Bank account, 250000\".")
        name to Num.parse(p.last(), "Value on $what line ${i + 1}", min = 0.0, max = 1e13)
    }
}

/** Earlier totals: "2026-06-30, 2,500,000" (a negative net worth is allowed). Sorted by date; one record per date. */
fun history(text: String?, today: LocalDate): List<Pair<LocalDate, Double>> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.fields(line, 2)
        if (p.size != 2) fail("Earlier record line ${i + 1}: write date, net worth, like \"2026-06-30, 2500000\".")
        val d = Dates.parse(p[0], "the date on earlier record line ${i + 1}")
        if (!d.isBefore(today)) fail("Earlier record line ${i + 1} is not before today.")
        d to Num.parse(p[1], "Net worth on earlier record line ${i + 1}", min = -1e13, max = 1e13)
    }.sortedBy { it.first }
    out.zipWithNext().firstOrNull { it.first.first == it.second.first }?.let { fail("Two earlier records are dated ${it.first.first}.") }
    return out
}

fun signed(c: Double) = (if (c >= 0) "+" else "−") + Num.fmt(abs(c), 0)

fun change(now: Double, before: Double) = signed(now - before) + if (before != 0.0) " (${Num.pct(abs(now - before) / abs(before) * 100, 1)})" else ""

fun buildSpec() = AppSpec(
    title = "Net Worth Tracker",
    tagline = "Assets and liabilities over time",
    fields = listOf(
        Field("assets", "Assets: name, value", FieldType.MULTILINE, "Bank account, 350000\nCash at home, 40000\nGold (5 tola), 1250000\nCar, 1800000\nCommittee paid in, 120000"),
        Field("debts", "Liabilities: name, amount owed", FieldType.MULTILINE, "Car loan, 650000\nCredit card, 45000\nOwed to brother, 100000"),
        Field("history", "Earlier net worth: date, amount (optional)", FieldType.MULTILINE, "2026-01-01, 2300000\n2026-06-30, 2500000",
            help = "Copy your net worth here each time you update, to see how it changes over time."),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val a = items(v["assets"], "Asset"); val d = items(v["debts"], "Liability")
    if (a.isEmpty() && d.isEmpty()) fail("Add your assets and liabilities.")
    val today = Dates.parse(v["today"], "today")
    val hist = history(v["history"], today)
    val ta = a.sumOf { it.second }; val td = d.sumOf { it.second }; val net = ta - td
    val trend = mutableListOf<Pair<String, String>>()
    hist.lastOrNull()?.let { (date, amt) -> trend += "Change since $date" to change(net, amt) }
    hist.firstOrNull()?.let { (date, amt) ->
        val months = ChronoUnit.MONTHS.between(date, today)
        if (months >= 1) trend += "Average change per month (over $months months)" to signed((net - amt) / months)
    }
    Output(
        items = listOf("Net worth" to Num.fmt(net, 0), "Total assets" to Num.fmt(ta, 0), "Total liabilities" to Num.fmt(td, 0),
            "Debt to assets" to if (ta > 0) Num.pct(td / ta * 100, 1) else "—") + trend,
        columns = listOf("Item", "Type", "Value", "Share"),
        rows = a.sortedByDescending { it.second }.map { listOf(it.first, "Asset", Num.fmt(it.second, 0), if (ta > 0) Num.pct(it.second / ta * 100, 0) else "—") } +
            d.sortedByDescending { it.second }.map { listOf(it.first, "Liability", Num.fmt(it.second, 0), if (td > 0) Num.pct(it.second / td * 100, 0) else "—") },
        text = if (hist.isEmpty()) null else "Net worth over time\n" +
            (hist + (today to net)).joinToString("\n") { (dt, amt) -> "$dt   ${Num.fmt(amt, 0)}" + if (dt == today) "   (today)" else "" },
        note = "Use today's selling value for things like gold or a car, not what you paid.",
    )
}
