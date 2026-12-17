package com.smallapps.watertankerlog

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.YearMonth
import java.time.temporal.ChronoUnit

data class Tanker(val date: LocalDate, val gallons: Double, val price: Double)

/** Lines like "2026-12-01, 3000, 5500": date, gallons, price paid. */
fun parseTankers(text: String?): List<Tanker> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.fields(line, 3)
        if (p.size != 3) fail("Line ${i + 1}: write date, gallons, price, like \"2026-12-01, 3000, 5500\".")
        Tanker(Dates.parse(p[0], "the date on line ${i + 1}"), Num.parse(p[1], "Gallons on line ${i + 1}", positive = true, max = 100000.0),
            Num.parse(p[2], "Price on line ${i + 1}", min = 0.0, max = 1e7))
    }
    if (out.isEmpty()) fail("Add at least one tanker delivery.")
    return out.sortedBy { it.date }
}

fun per1000(cost: Double, gallons: Double) = cost / gallons * 1000

fun buildSpec() = AppSpec(
    title = "Water Tanker Log",
    tagline = "Tanker deliveries and cost",
    fields = listOf(
        Field("log", "Deliveries: date, gallons, price", FieldType.MULTILINE,
            "2026-10-03, 3000, 4500\n2026-10-15, 3000, 4500\n2026-10-28, 3000, 5000\n2026-11-09, 3000, 5000\n2026-11-20, 2000, 3800\n2026-12-01, 3000, 5500\n2026-12-12, 3000, 5500"),
        Field("month", "Month to total (YYYY-MM)", FieldType.TEXT, Dates.today().substring(0, 7)),
        Field("use", "Water used per day in gallons (optional)", default = "250", help = "Leave empty to guess the next tanker from your usual gap."),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val log = parseTankers(v["log"])
    val ym = try { YearMonth.parse(v["month"]?.trim() ?: "") } catch (e: Exception) { fail("Enter the month as YYYY-MM, for example 2026-12.") }
    val use = v["use"]?.takeIf { it.isNotBlank() }?.let { Num.parse(it, "Water used per day", positive = true, max = 100000.0) }
    val today = Dates.parse(v["today"], "Today")
    val inMonth = log.filter { YearMonth.from(it.date) == ym }
    val gaps = log.zipWithNext { a, b -> ChronoUnit.DAYS.between(a.date, b.date) }
    val avgGap = if (gaps.isEmpty()) null else gaps.average()
    val last = log.last()
    val nextDays: Long? = use?.let { Math.floor(last.gallons / it).toLong() } ?: avgGap?.let { Math.round(it) }
    val next = nextDays?.let { last.date.plusDays(it) }
    val first = log.first()
    Output(
        items = listOf(
            "Spent in $ym" to Num.fmt(inMonth.sumOf { it.price }, 0),
            "Tankers in $ym" to "${inMonth.size} (${Num.fmt(inMonth.sumOf { it.gallons }, 0)} gallons)",
            "Next tanker likely" to (next?.let { n ->
                val d = ChronoUnit.DAYS.between(today, n)
                "$n (" + (if (d > 0) "in $d days" else if (d == 0L) "today" else "${-d} days ago") + ")"
            } ?: "Add a daily use or a second delivery"),
            "Average days between tankers" to (avgGap?.let { Num.fmtSmart(Num.round(it, 1)) } ?: "—"),
            "Average price per 1,000 gallons" to Num.fmt(per1000(log.sumOf { it.price }, log.sumOf { it.gallons }), 0),
            "Price change, first to last" to (if (first.price > 0 && log.size > 1) {
                val ch = (per1000(last.price, last.gallons) / per1000(first.price, first.gallons) - 1) * 100
                (if (ch > 0) "+" else "") + Num.pct(ch, 1)
            } else "—"),
            "Spent in total" to "${Num.fmt(log.sumOf { it.price }, 0)} for ${log.size} tankers"),
        columns = listOf("Month", "Tankers", "Gallons", "Cost", "Per 1,000 gal"),
        rows = log.groupBy { YearMonth.from(it.date) }.map { (m, l) ->
            listOf(m.toString(), "${l.size}", Num.fmt(l.sumOf { it.gallons }, 0), Num.fmt(l.sumOf { it.price }, 0), Num.fmt(per1000(l.sumOf { it.price }, l.sumOf { it.gallons }), 0))
        },
        note = "The next tanker is a guess: the last tanker's gallons divided by your daily use, or your usual gap between tankers.",
    )
}
