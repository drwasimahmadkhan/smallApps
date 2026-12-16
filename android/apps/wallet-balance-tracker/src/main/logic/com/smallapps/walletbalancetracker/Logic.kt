package com.smallapps.walletbalancetracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

/** Opening balances like "Cash, 12000". */
fun parseAccounts(text: String?): LinkedHashMap<String, Double> {
    val m = LinkedHashMap<String, Double>()
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.forEachIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        if (p.size != 2 || p[0].isEmpty()) fail("Account line ${i + 1}: write account, balance, like \"Cash, 12000\".")
        m[p[0]] = Num.parse(p[1], "Balance on account line ${i + 1}", min = -1e12, max = 1e12)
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
    ),
) { v ->
    val acc = parseAccounts(v["accounts"])
    fun find(name: String, line: Int): String = acc.keys.firstOrNull { it.equals(name.trim(), true) } ?: fail("Line $line uses \"${name.trim()}\", which is not in your accounts.")
    var inflow = 0.0; var outflow = 0.0
    v["moves"].orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.forEachIndexed { i, line ->
        val k = line.lastIndexOf(','); if (k <= 0) fail("Line ${i + 1}: write \"Cash, -500\" or \"Bank > Cash, 2000\".")
        val left = line.substring(0, k); val amt = line.substring(k + 1).trim()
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
    val total = acc.values.sum(); val low = acc.filterValues { it < 0 }.keys
    Output(
        items = listOf("Total across all" to Num.fmt(total, 0), "Money in" to Num.fmt(inflow, 0), "Money out" to Num.fmt(outflow, 0)) +
            (if (low.isNotEmpty()) listOf("Below zero" to low.joinToString(", ")) else emptyList()),
        columns = listOf("Account", "Balance", "Share"),
        rows = acc.map { (k, b) -> listOf(k, Num.fmt(b, 0), if (total > 0 && b > 0) Num.pct(b / total * 100, 0) else "—") },
        note = "Transfers between your own accounts move money but don't count as money in or out.",
    )
}
