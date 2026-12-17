package com.smallapps.expensebook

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
import java.time.format.DateTimeFormatter
import java.util.Locale

data class Expense(val date: LocalDate, val category: String, val amount: Double, val note: String)

/** Lines like "2026-12-05, Salaries, 90000, 3 staff" (the note may contain commas). */
fun parseExpenses(text: String?, today: LocalDate): List<Expense> {
    val raw = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.fields(line)
        if (p.size < 3 || p[1].isEmpty()) fail("Line ${i + 1}: write date, category, amount, note, like \"2026-12-05, Salaries, 90000, 3 staff\".")
        val d = Dates.parse(p[0], "the date on line ${i + 1}")
        if (d.isAfter(today)) fail("Line ${i + 1}: the date is after today.")
        Expense(d, p[1], Num.parse(p[2], "Amount on line ${i + 1}", positive = true, max = 1e11), p.drop(3).joinToString(", ").trim())
    }
    // One spelling per category: "rent" and "Rent" are the same.
    val names = raw.groupBy { it.category.lowercase() }.mapValues { it.value[0].category }
    return raw.map { it.copy(category = names[it.category.lowercase()]!!) }
}

/** Lines like "Rent, 60000". */
fun parseBudgets(text: String?): Map<String, Pair<String, Double>> {
    val out = LinkedHashMap<String, Pair<String, Double>>()
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.forEachIndexed { i, line ->
        val p = Rows.fields(line, 2)
        if (p.size != 2 || p[0].isEmpty()) fail("Budget line ${i + 1}: write category, amount, like \"Rent, 60000\".")
        if (p[0].lowercase() in out) fail("Budget line ${i + 1}: ${p[0]} already has a budget.")
        out[p[0].lowercase()] = p[0] to Num.parse(p[1], "Budget on line ${i + 1}", min = 0.0, max = 1e11)
    }
    return out
}

fun monthName(m: YearMonth): String = m.format(DateTimeFormatter.ofPattern("MMMM yyyy", Locale.US))

fun parseMonth(s: String?): YearMonth {
    val m = Regex("""^(\d{4})-(\d{1,2})$""").matchEntire(s?.trim().orEmpty()) ?: fail("Enter the month as YYYY-MM, like 2026-12.")
    val mo = m.groupValues[2].toInt()
    if (mo !in 1..12) fail("The month must be between 01 and 12.")
    return YearMonth.of(m.groupValues[1].toInt(), mo)
}

fun buildSpec() = AppSpec(
    title = "Expense Book",
    tagline = "Business expenses",
    fields = listOf(
        Field("expenses", "Expenses: date, category, amount, note", FieldType.MULTILINE,
            "2026-11-01, Rent, 60000, shop rent\n2026-11-03, Electricity, 19800\n2026-11-05, Salaries, 90000\n2026-11-20, Transport, 4100\n2026-11-25, Tea & food, 3900\n" +
                "2026-12-01, Rent, 60000, shop rent\n2026-12-02, Electricity, 23450, November bill\n2026-12-05, Salaries, 90000, 3 staff\n2026-12-06, Transport, 2500, loader rickshaw\n" +
                "2026-12-09, Tea & food, 1800\n2026-12-12, Transport, 3200, Suzuki to the market\n2026-12-14, Repairs, 4500, fridge gas refill\n2026-12-15, Tea & food, 2100"),
        Field("month", "Month to show (YYYY-MM)", FieldType.TEXT, Dates.today().take(7)),
        Field("budgets", "Monthly budget: category, amount", FieldType.MULTILINE, "Rent, 60000\nSalaries, 90000\nElectricity, 25000\nTransport, 8000\nTea & food, 6000",
            help = "Optional. Categories without a budget are still counted."),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val all = parseExpenses(v["expenses"], today)
    val month = parseMonth(v["month"])
    if (month.isAfter(YearMonth.from(today))) fail("${monthName(month)} has not started yet.")
    val budgets = parseBudgets(v["budgets"])
    val list = all.filter { YearMonth.from(it.date) == month }
    val prev = all.filter { YearMonth.from(it.date) == month.minusMonths(1) }.sumOf { it.amount }
    val total = list.sumOf { it.amount }
    val days = if (month == YearMonth.from(today)) today.dayOfMonth else month.lengthOfMonth()
    val spent = list.groupBy { it.category }.mapValues { e -> e.value.sumOf { it.amount } }
    // Categories with spending first (largest first), then budgeted categories with nothing spent yet.
    val cats = spent.keys.sortedByDescending { spent[it] } + budgets.filterKeys { k -> spent.keys.none { it.lowercase() == k } }.values.map { it.first }
    val over = cats.mapNotNull { c -> budgets[c.lowercase()]?.second?.let { b -> (spent[c] ?: 0.0) - b }?.takeIf { it > 0.005 }?.let { "$c by ${Num.fmt(it, 0)}" } }
    val unbudgeted = list.filter { it.category.lowercase() !in budgets }.sumOf { it.amount }
    val change = when {
        prev <= 0.0 -> "No expenses recorded"
        else -> Num.fmt(prev, 0) + " (" + (if (total >= prev) "up " else "down ") + Num.fmt(kotlin.math.abs(total - prev), 0) + ", " + Num.pct(kotlin.math.abs(total - prev) / prev * 100, 1) + ")"
    }
    val biggest = list.maxByOrNull { it.amount }
    Output(
        items = listOf(
            "Spent in ${monthName(month)}" to Num.fmt(total, 0),
            "Previous month (${monthName(month.minusMonths(1))})" to change,
            "Daily average over $days days" to Num.fmt(total / days, 0),
            "Over budget" to over.joinToString(", ").ifEmpty { if (budgets.isEmpty()) "No budgets set" else "None" },
            "Spent outside the budget list" to Num.fmt(unbudgeted, 0),
            "Biggest single expense" to (biggest?.let { "${Num.fmt(it.amount, 0)}, ${it.category} on ${it.date}" + if (it.note.isNotEmpty()) " (${it.note})" else "" } ?: "None"),
            "Entries this month" to "${list.size}",
        ),
        columns = listOf("Category", "Spent", "Budget", "Left", "Share"),
        rows = cats.map { c ->
            val sp = spent[c] ?: 0.0
            val b = budgets[c.lowercase()]?.second
            listOf(c, Num.fmt(sp, 0), b?.let { Num.fmt(it, 0) } ?: "—",
                b?.let { if (sp - it > 0.005) "Over by ${Num.fmt(sp - it, 0)}" else Num.fmt(it - sp, 0) } ?: "—",
                if (total > 0) Num.pct(sp / total * 100, 1) else "—")
        },
        note = "Dates after today are refused. For the current month the daily average uses the days so far.",
    )
}
