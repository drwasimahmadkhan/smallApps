package com.smallapps.grocerybudget

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.YearMonth

private fun normalizeNumber(raw: String, label: String): String {
    val t = raw.trim()
    if (t.isEmpty()) fail("Enter a valid number for $label.")
    val m = Regex("""^([+-]?)(\d[\d,]*(?:\.\d+)?)$""").matchEntire(t) ?: return t
    val sign = m.groupValues[1]; val body = m.groupValues[2]
    if (!body.contains(',')) return t
    fun groupsOk(gs: List<String>): Boolean {
        if (gs.any { it.isEmpty() || !it.all { c -> c.isDigit() } }) return false
        if (gs.size == 1) return true
        val western = gs.first().length in 1..3 && gs.drop(1).all { it.length == 3 }
        val southAsian = gs.first().length in 1..3 && gs.subList(1, gs.size - 1).all { it.length == 2 } && gs.last().length == 3
        return western || southAsian
    }
    if (body.contains('.')) {
        val dot = body.indexOf('.')
        val whole = body.substring(0, dot); val frac = body.substring(dot + 1)
        val gs = whole.split(',')
        if (!groupsOk(gs)) fail("Enter a valid number for $label.")
        return sign + gs.joinToString("") + "." + frac
    }
    val gs = body.split(',')
    if (gs.any { it.isEmpty() || !it.all { c -> c.isDigit() } }) fail("Enter a valid number for $label.")
    if (gs.size == 2 && gs[1].length != 3) return sign + gs[0] + "." + gs[1]
    if (!groupsOk(gs)) fail("Enter a valid number for $label.")
    return sign + gs.joinToString("")
}

private fun splitNameAmount(line: String, lineNo: Int): Pair<String, String> {
    val t = line.trim()
    if (t.startsWith("\"")) {
        val name = StringBuilder(); var i = 1; var closed = false
        while (i < t.length) {
            val c = t[i]
            if (c == '"') {
                if (i + 1 < t.length && t[i + 1] == '"') { name.append('"'); i += 2; continue }
                closed = true; i++; break
            }
            name.append(c); i++
        }
        if (!closed) fail("Line $lineNo: close the quote around the name.")
        val rest = t.substring(i).trim()
        if (!rest.startsWith(",")) fail("Line $lineNo: put a comma before the amount, like \"Vegetables, 1800\".")
        val amount = rest.drop(1).trim()
        if (name.isBlank() || amount.isEmpty()) fail("Line $lineNo: put a name and amount, like \"Vegetables, 1800\".")
        return name.toString().trim() to amount
    }
    val k = t.indexOf(',')
    if (k <= 0) fail("Line $lineNo: put a comma before the amount, like \"Vegetables, 1800\".")
    val name = t.substring(0, k).trim(); val amount = t.substring(k + 1).trim()
    if (name.isEmpty() || amount.isEmpty()) fail("Line $lineNo: put a name and amount, like \"Vegetables, 1800\".")
    return name to amount
}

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
        val (name, amountText) = splitNameAmount(line, i + 1)
        val label = "Amount on line ${i + 1}"
        name to Num.parse(normalizeNumber(amountText, label), label, min = 0.0, max = 1e12)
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
