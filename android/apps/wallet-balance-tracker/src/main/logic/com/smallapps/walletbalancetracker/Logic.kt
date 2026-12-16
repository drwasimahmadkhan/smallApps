package com.smallapps.walletbalancetracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

/** Splits "Bank > Cash, 20,000" into "Bank > Cash" and "20,000": the amount after the first comma that starts a number (thousands commas allowed). */
fun splitAmount(line: String): Pair<String, String>? =
    Regex("""^(.+?),\s*([+-]?\s*(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)$""").matchEntire(line.trim())
        ?.takeIf { !Regex(""",\s*[+-]?[\d.]+$""").containsMatchIn(it.groupValues[1]) }   // "Cash, 12,00" is a typo, not an account called "Cash, 12"
        ?.let { it.groupValues[1].trim() to it.groupValues[2].replace(" ", "") }

/** Opening balances like "Cash, 12000" or "Bank, 85,000". */
fun parseAccounts(text: String?): LinkedHashMap<String, Double> {
    val m = LinkedHashMap<String, Double>()
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.forEachIndexed { i, line ->
        val (name, amt) = splitAmount(line) ?: fail("Account line ${i + 1}: write account, balance, like \"Cash, 12000\".")
        if (m.keys.any { it.equals(name, true) }) fail("Account line ${i + 1}: $name is listed twice.")
        m[name] = Num.parse(amt, "Balance on account line ${i + 1}", min = -1e12, max = 1e12)
    }
    if (m.isEmpty()) fail("Add at least one account.")
    return m
}

fun buildSpec() = AppSpec(
    title = "Wallet Balance Tracker",
    tagline = "Balances across cash and accounts",
    fields = listOf(
        Field("accounts", "Opening balances: account, amount", FieldType.MULTILINE, "Cash, 12000\nBank, 85000\nJazzCash, 4500\nEasypaisa, 0"),
        Field("moves", "Since then: account, +in or -out  /  from > to, amount", FieldType.MULTILINE,
            "Bank > Cash, 20000\nCash, -6500\nJazzCash, -3200\nBank, +150000\nBank > Easypaisa, 5000\nEasypaisa, -4800"),
        Field("low", "Warn when an account is below", default = "0"),
    ),
) { v ->
    val acc = parseAccounts(v["accounts"])
    val lowAt = Num.parse(v["low"] ?: "0", "Warning level", min = -1e12, max = 1e12)
    fun find(name: String, line: Int): String = acc.keys.firstOrNull { it.equals(name.trim(), true) } ?: fail("Line $line uses \"${name.trim()}\", which is not in your accounts.")
    var inflow = 0.0; var outflow = 0.0
    v["moves"].orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.forEachIndexed { i, line ->
        val (left, amt) = splitAmount(line) ?: fail("Line ${i + 1}: write \"Cash, -500\" or \"Bank > Cash, 2000\".")
        if (left.contains('>')) {
            val (a, b) = left.split('>', limit = 2).let { find(it[0], i + 1) to find(it[1], i + 1) }
            val n = Num.parse(amt, "Amount on line ${i + 1}", positive = true, max = 1e12)
            if (a == b) fail("Line ${i + 1}: a transfer needs two different accounts.")
            acc[a] = acc[a]!! - n; acc[b] = acc[b]!! + n
        } else {
            if (!amt.startsWith("+") && !amt.startsWith("-")) fail("Line ${i + 1}: put + for money in or - for money out, like \"Cash, -500\".")
            val n = Num.parse(amt.drop(1), "Amount on line ${i + 1}", positive = true, max = 1e12)
            val a = find(left, i + 1)
            if (amt.startsWith("+")) { acc[a] = acc[a]!! + n; inflow += n } else { acc[a] = acc[a]!! - n; outflow += n }
        }
    }
    val total = acc.values.sum(); val low = acc.filterValues { it < lowAt }.keys
    Output(
        items = listOf("Total across all" to Num.fmt(total, 0), "Money in" to Num.fmt(inflow, 0), "Money out" to Num.fmt(outflow, 0)) +
            (if (low.isNotEmpty()) listOf((if (lowAt == 0.0) "Below zero" else "Below ${Num.fmt(lowAt, 0)}") to low.joinToString(", ")) else emptyList()),
        columns = listOf("Account", "Balance", "Share"),
        rows = acc.map { (k, b) -> listOf(k, Num.fmt(b, 0), if (total > 0 && b > 0) Num.pct(b / total * 100, 0) else "—") },
        note = "Transfers between your own accounts move money but don't count as money in or out.",
    )
}
