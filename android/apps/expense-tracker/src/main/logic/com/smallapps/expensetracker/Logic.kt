package com.smallapps.expensetracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail

import com.smallapps.common.Dates
data class Spend(val date: java.time.LocalDate, val category: String, val amount: Double, val note: String)

/** Lines like "2026-12-01, Food, 850, lunch" (date, category, amount, optional note). */
fun parseSpends(text: String?): List<Spend> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.fields(line, 3..4, limit = 4)
        if (p.size < 3) fail("Line ${i + 1}: write date, category, amount, like \"2026-12-01, Food, 850\".")
        Spend(Dates.parse(p[0], "the date on line ${i + 1}"), p[1].ifEmpty { "Other" }.take(40).replaceFirstChar { it.uppercase() },
            Num.parse(p[2], "Amount on line ${i + 1}", positive = true, max = 1e12), p.getOrElse(3) { "" })
    }
    if (out.isEmpty()) fail("Add at least one expense.")
    return out
}

fun buildSpec() = AppSpec(
    title = "Expense Tracker",
    tagline = "Quick daily expenses with categories",
    fields = listOf(
        Field("list", "Expenses: date, category, amount, note", FieldType.MULTILINE,
            "2026-12-01, Food, 850, lunch\n2026-12-01, Transport, 300, rickshaw\n2026-12-02, Food, 1200, groceries\n2026-12-03, Bills, 4500, internet\n2026-12-04, Food, 600\n2026-12-05, Transport, 2500, petrol"),
        Field("from", "From date (optional)", FieldType.DATE, ""),
        Field("to", "To date (optional)", FieldType.DATE, ""),
    ),
) { v ->
    val from = v["from"]?.takeIf { it.isNotBlank() }?.let { Dates.parse(it, "From date") }
    val to = v["to"]?.takeIf { it.isNotBlank() }?.let { Dates.parse(it, "To date") }
    if (from != null && to != null && to.isBefore(from)) fail("The To date is before the From date.")
    val list = parseSpends(v["list"]).filter { (from == null || !it.date.isBefore(from)) && (to == null || !it.date.isAfter(to)) }
    if (list.isEmpty()) fail("No expenses between those dates.")
    val total = list.sumOf { it.amount }
    val first = from ?: list.minOf { it.date }; val last = to ?: list.maxOf { it.date }
    val days = java.time.temporal.ChronoUnit.DAYS.between(first, last) + 1
    val byCat = list.groupBy { it.category.lowercase() }.map { (_, s) -> s[0].category to s.sumOf { it.amount } }.sortedByDescending { it.second }
    Output(
        items = listOf("Total" to Num.fmt(total, 0), "Days covered" to "$days", "Average a day" to Num.fmt(total / days, 0), "At this pace, 30 days" to Num.fmt(total / days * 30, 0),
            "Biggest category" to "${byCat[0].first} (${Num.pct(byCat[0].second / total * 100, 0)})", "Biggest single expense" to list.maxBy { it.amount }.let { "${Num.fmt(it.amount, 0)} on ${it.category}" }),
        columns = listOf("Category", "Spent", "Share", "Entries"),
        rows = byCat.map { (c, s) -> listOf(c, Num.fmt(s, 0), Num.pct(s / total * 100, 0), "${list.count { it.category.equals(c, true) }}") },
    )
}
