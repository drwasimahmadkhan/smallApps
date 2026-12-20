package com.smallapps.grocerybudget

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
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
    val mt = v["month"]?.trim() ?: ""
    if (!Regex("""^\d{4}-\d{2}$""").matches(mt)) fail("Enter the month as YYYY-MM, like 2026-12.")
    if (mt.substring(5).toInt() !in 1..12) fail("The month must be from 01 to 12.")
    val ym = YearMonth.from(Dates.parse("$mt-01", "the month"))
    val day = Num.parseInt(v["today"], "Day of the month", min = 1, max = ym.lengthOfMonth())
    val items = v["spent"].orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        // Rows.fields keeps grouped amounts whole: "Ration, 24,500" is Ration | 24,500, not "Ration, 24" | 500.
        val p = Rows.fields(line)
        if (p.size < 2 || p.last().isEmpty()) fail("Line ${i + 1}: put a comma before the amount, like \"Vegetables, 1800\".")
        p.dropLast(1).joinToString(", ").ifEmpty { "Item ${i + 1}" } to Num.parse(p.last(), "Amount on line ${i + 1}", min = 0.0, max = 1e12)
    }
    val spent = items.sumOf { it.second }
    val left = budget - spent
    val daysLeft = ym.lengthOfMonth() - day + 1
    val pace = spent / day * ym.lengthOfMonth()
    Output(
        items = listOf("Spent" to "${Num.fmt(spent, 0)} of ${Num.fmt(budget, 0)} (${Num.pct(spent / budget * 100, 0)})",
            (if (left >= 0) "Left" else "Over budget by") to Num.fmt(Math.abs(left), 0),
            "Per day for the rest of the month (today included)" to when { left > 0 -> Num.fmt(left / daysLeft, 0); left == 0.0 -> "0 (budget used up)"; else -> "Over budget" },
            "At this pace the month ends at" to Num.fmt(pace, 0),
            "Even spending by today would be" to Num.fmt(budget * day / ym.lengthOfMonth(), 0),
            "Biggest spend" to (items.maxByOrNull { it.second }?.let { "${it.first} (${Num.fmt(it.second, 0)})" } ?: "—")),
        columns = listOf("What", "Amount"), rows = items.map { listOf(it.first, Num.fmt(it.second, 0)) },
        note = "A big monthly ration at the start makes the pace look high early in the month.",
    )
}
