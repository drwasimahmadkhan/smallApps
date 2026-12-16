package com.smallapps.grocerybudget

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.YearMonth

fun buildSpec() = AppSpec(
    title = "Grocery Budget",
    tagline = "Monthly grocery spending",
    fields = listOf(
        Field("budget", "Grocery budget this month", default = "60000"),
        Field("spent", "Spending: date or shop, amount (one per line)", FieldType.MULTILINE, "Dec 1 monthly ration, 24500\nDec 4 vegetables, 1800\nDec 7 milk and eggs, 2600\nDec 9 fruit, 1500\nDec 12 meat, 4800\nDec 15 vegetables, 2100"),
        Field("month", "Month (YYYY-MM)", FieldType.TEXT, Dates.today().substring(0, 7)),
        Field("today", "Day of the month today", default = Dates.today().substring(8).trimStart('0')),
    ),
) { v ->
    val budget = Num.parse(v["budget"], "Budget", positive = true, max = 1e12)
    val ym = try { YearMonth.parse(v["month"]?.trim() ?: "") } catch (e: Exception) { fail("Enter the month as YYYY-MM.") }
    val day = Num.parseInt(v["today"], "Day of the month", min = 1, max = ym.lengthOfMonth())
    val items = v["spent"].orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val k = line.lastIndexOf(',').takeIf { it > 0 } ?: fail("Line ${i + 1}: put a comma before the amount, like \"Vegetables, 1800\".")
        line.substring(0, k).trim() to Num.parse(line.substring(k + 1), "Amount on line ${i + 1}", min = 0.0, max = 1e12)
    }
    val spent = items.sumOf { it.second }
    val left = budget - spent
    val daysLeft = ym.lengthOfMonth() - day + 1
    val pace = spent / day * ym.lengthOfMonth()
    Output(
        items = listOf("Spent" to "${Num.fmt(spent, 0)} of ${Num.fmt(budget, 0)} (${Num.pct(spent / budget * 100, 0)})",
            (if (left >= 0) "Left" else "Over budget by") to Num.fmt(Math.abs(left), 0),
            "Per day for the rest of the month" to if (left > 0) Num.fmt(left / daysLeft, 0) else "Over budget",
            "At this pace the month ends at" to Num.fmt(pace, 0),
            "Even spending by today would be" to Num.fmt(budget * day / ym.lengthOfMonth(), 0),
            "Biggest spend" to (items.maxByOrNull { it.second }?.let { "${it.first} (${Num.fmt(it.second, 0)})" } ?: "—")),
        columns = listOf("What", "Amount"), rows = items.map { listOf(it.first, Num.fmt(it.second, 0)) },
        note = "A big monthly ration at the start makes the pace look high early in the month.",
    )
}
