package com.smallapps.renttracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.YearMonth

fun ym(s: String?, label: String): YearMonth {
    val m = try { YearMonth.parse(s?.trim() ?: "") } catch (e: Exception) { fail("Enter $label as YYYY-MM.") }
    // Same year range as Dates.parse, so a typo like 0026-07 is not read as a month two thousand years ago.
    if (m.year !in 1900..2200) fail("Enter $label as YYYY-MM with a year from 1900 to 2200.")
    return m
}

fun buildSpec() = AppSpec(
    title = "Rent Tracker",
    tagline = "Rent received or paid",
    fields = listOf(
        Field("rent", "Monthly rent", default = "45000"),
        Field("start", "Rent starts (YYYY-MM)", FieldType.TEXT, "2026-07"),
        Field("rise", "Yearly increase (%)", default = "10"),
        Field("paid", "Payments: month, amount", FieldType.MULTILINE, "2026-07 45000\n2026-08 45000\n2026-09 45000\n2026-10 40000\n2026-11 45000"),
        Field("now", "Up to month (YYYY-MM)", FieldType.TEXT, Dates.today().substring(0, 7)),
    ),
) { v ->
    val base = Num.parse(v["rent"], "Monthly rent", positive = true, max = 1e10)
    val rise = Num.parse(v["rise"], "Yearly increase", min = 0.0, max = 100.0)
    val start = ym(v["start"], "the start month"); val now = ym(v["now"], "the last month")
    if (now.isBefore(start)) fail("The last month is before the rent starts.")
    if (now.isAfter(start.plusYears(50))) fail("Keep the record to 50 years or less.")
    val paid = HashMap<YearMonth, Double>()
    v["paid"].orEmpty().lines().withIndex().filter { it.value.isNotBlank() }.forEach { (i, line) ->
        val p = Rows.words(line.trim(), 2)
        if (p.size != 2) fail("Payment line ${i + 1}: write the month and amount, like \"2026-10 45000\".")
        val m = ym(p[0], "the month on payment line ${i + 1}")
        paid[m] = (paid[m] ?: 0.0) + Num.parse(p[1], "Amount on payment line ${i + 1}", min = 0.0, max = 1e10)
    }
    val outside = paid.filterKeys { it.isBefore(start) || it.isAfter(now) }
    val months = generateSequence(start) { it.plusMonths(1) }.takeWhile { !it.isAfter(now) }.toList()
    var balance = 0.0
    val rows = months.map { m ->
        val years = (m.year - start.year) * 12 + m.monthValue - start.monthValue
        val due = Num.round(base * Math.pow(1 + rise / 100, (years / 12).toDouble()), 0)
        val got = paid[m] ?: 0.0; balance += due - got
        listOf(m.toString(), Num.fmt(due, 0), Num.fmt(got, 0), Num.fmt(balance, 0))
    }
    Output(
        items = listOf("Balance" to if (balance > 0) "${Num.fmt(balance, 0)} still due" else if (balance < 0) "${Num.fmt(-balance, 0)} paid ahead" else "All clear",
            "Rent now" to Num.fmt(rows.last()[1].replace(",", "").toDouble(), 0), "Total paid" to Num.fmt(paid.filterKeys { !it.isAfter(now) && !it.isBefore(start) }.values.sum(), 0),
            "Total due so far" to Num.fmt(rows.sumOf { it[1].replace(",", "").toDouble() }, 0)),
        columns = listOf("Month", "Due", "Paid", "Balance"), rows = rows,
        note = (if (outside.isEmpty()) "" else "Left out ${Num.fmt(outside.values.sum(), 0)} paid for months outside $start to $now (${outside.keys.sorted().joinToString(", ")}). ") +
            "The yearly increase applies from each anniversary of the start month. Use the rate in your rent agreement.",
    )
}
