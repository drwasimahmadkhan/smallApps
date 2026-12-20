package com.smallapps.networthtracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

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

private fun splitNameValue(line: String): Pair<String, String>? {
    val t = line.trim()
    for ((k, c) in t.withIndex()) {
        if (c != ',' || k == 0) continue
        val name = t.substring(0, k).trim()
        val rest = t.substring(k + 1).trim()
        if (name.isNotEmpty() && Regex("""^[+-]?\d[\d,]*(?:\.\d+)?$""").matches(rest)) return name to rest
    }
    return null
}

fun items(text: String?, what: String): List<Pair<String, Double>> =
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val (name, value) = splitNameValue(line) ?: fail("$what line ${i + 1}: write name, value, like \"Bank account, 250000\".")
        val label = "Value on $what line ${i + 1}"
        name to Num.parse(normalizeNumber(value, label), label, min = 0.0, max = 1e13)
    }

fun buildSpec() = AppSpec(
    title = "Net Worth Tracker",
    tagline = "Assets and liabilities over time",
    fields = listOf(
        Field("assets", "Assets: name, value", FieldType.MULTILINE, "Bank account, 350000\nCash at home, 40000\nGold (5 tola), 1250000\nCar, 1800000\nCommittee paid in, 120000"),
        Field("debts", "Liabilities: name, amount owed", FieldType.MULTILINE, "Car loan, 650000\nCredit card, 45000\nOwed to brother, 100000"),
        Field("previous", "Net worth last time (optional)", default = "2500000"),
    ),
) { v ->
    val a = items(v["assets"], "Asset"); val d = items(v["debts"], "Liability")
    if (a.isEmpty() && d.isEmpty()) fail("Add your assets and liabilities.")
    val ta = a.sumOf { it.second }; val td = d.sumOf { it.second }; val net = ta - td
    val prev = v["previous"]?.takeIf { it.isNotBlank() }?.let { Num.parse(it, "Last net worth", min = -1e13, max = 1e13) }
    Output(
        items = listOf("Net worth" to Num.fmt(net, 0), "Total assets" to Num.fmt(ta, 0), "Total liabilities" to Num.fmt(td, 0),
            "Debt to assets" to if (ta > 0) Num.pct(td / ta * 100, 1) else "—") +
            (prev?.let { listOf("Change since last time" to (net - it).let { c -> (if (c >= 0) "+" else "−") + Num.fmt(kotlin.math.abs(c), 0) + if (it != 0.0) " (${Num.pct(kotlin.math.abs(c) / kotlin.math.abs(it) * 100, 1)})" else "" }) } ?: emptyList()),
        columns = listOf("Item", "Type", "Value", "Share"),
        rows = a.sortedByDescending { it.second }.map { listOf(it.first, "Asset", Num.fmt(it.second, 0), if (ta > 0) Num.pct(it.second / ta * 100, 0) else "—") } +
            d.sortedByDescending { it.second }.map { listOf(it.first, "Liability", Num.fmt(it.second, 0), if (td > 0) Num.pct(it.second / td * 100, 0) else "—") },
        note = "Use today's selling value for things like gold or a car, not what you paid.",
    )
}
