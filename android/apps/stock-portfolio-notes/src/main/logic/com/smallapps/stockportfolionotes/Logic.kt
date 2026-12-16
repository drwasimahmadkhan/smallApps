package com.smallapps.stockportfolionotes

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate

private val GROUPED = Regex("""^\d{1,3}((,\d{3})+|(,\d{2})*,\d{3})(\.\d+)?$""")

/** A number that may use thousands commas (1,000 or 1,00,000); "1,5" or "120,50" is refused instead of being read as 15 or 12050. */
fun amount(s: String, label: String, positive: Boolean = true, max: Double = 1e12): Double {
    val t = s.trim()
    if (t.contains(",") && !GROUPED.matches(t)) fail("$label: \"$t\" is not a number. Use a dot for decimals, like 120.50.")
    return if (positive) Num.parse(t, label, positive = true, max = max) else Num.parse(t, label, min = 0.0, max = max)
}

enum class Kind { BUY, SELL, BONUS, DIVIDEND }

data class Trade(val date: LocalDate, val kind: Kind, val symbol: String, val qty: Double, val price: Double, val fee: Double, val line: Int)

private val SYMBOL = Regex("""^[A-Z0-9][A-Z0-9.&-]{0,11}$""")

private fun symbol(s: String, n: Int): String {
    val u = s.uppercase()
    if (!SYMBOL.matches(u)) fail("Line $n: \"$s\" does not look like a share symbol (letters and digits, up to 12).")
    return u
}

/**
 * Lines like "2026-01-10 buy 100 OGDC @ 120 fee 50", "2026-03-01 sell 100 OGDC @ 200 fee 80",
 * "2026-05-02 bonus 50 HBL" (free shares) and "2026-09-20 dividend HBL 2,000" (cash received).
 */
fun parseTrades(text: String?): List<Trade> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add a trade, like \"2026-01-10 buy 100 OGDC @ 120 fee 50\".")
    if (lines.size > 2000) fail("Keep the list to 2,000 lines or fewer.")
    return lines.mapIndexed { i, line ->
        val n = i + 1
        val p = line.split(Regex("""\s+"""))
        val how = "Line $n: write date, buy or sell, shares, symbol, @ price (and fee), like \"2026-01-10 buy 100 OGDC @ 120 fee 50\"."
        if (p.size < 4) fail(how)
        val date = Dates.parse(p[0], "the date on line $n")
        when (p[1].lowercase()) {
            "buy", "sell" -> {
                val ok = (p.size == 6 || p.size == 8) && p[4] == "@" && (p.size == 6 || p[6].lowercase() == "fee")
                if (!ok) fail(how)
                Trade(date, if (p[1].lowercase() == "buy") Kind.BUY else Kind.SELL, symbol(p[3], n),
                    amount(p[2], "Shares on line $n", max = 1e9), amount(p[5], "Price on line $n", max = 1e7),
                    if (p.size == 8) amount(p[7], "Fee on line $n", positive = false, max = 1e9) else 0.0, i)
            }
            "bonus" -> {
                if (p.size != 4) fail("Line $n: write bonus shares like \"2026-05-02 bonus 50 HBL\".")
                Trade(date, Kind.BONUS, symbol(p[3], n), amount(p[2], "Bonus shares on line $n", max = 1e9), 0.0, 0.0, i)
            }
            "dividend", "div" -> {
                if (p.size != 4) fail("Line $n: write a dividend like \"2026-09-20 dividend HBL 2000\" (the cash you received).")
                Trade(date, Kind.DIVIDEND, symbol(p[2], n), 0.0, amount(p[3], "Dividend on line $n", max = 1e12), 0.0, i)
            }
            else -> fail(how)
        }
    }
}

/** Lines like "OGDC 215.30": the latest price of each share. */
fun parsePrices(text: String?): Map<String, Double> {
    val out = LinkedHashMap<String, Double>()
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.forEachIndexed { i, line ->
        val p = line.split(Regex("""[\s:=]+""")).filter { it.isNotEmpty() }
        if (p.size != 2) fail("Price line ${i + 1}: write symbol and price, like \"OGDC 215.30\".")
        val s = symbol(p[0], i + 1)
        if (s in out) fail("$s has two prices. Keep one line per share.")
        out[s] = amount(p[1], "The price of $s", max = 1e7)
    }
    return out
}

data class Holding(val symbol: String) {
    var shares = 0.0; var cost = 0.0; var realized = 0.0; var dividends = 0.0; var bought = 0.0
    val avg: Double get() = if (shares > 1e-9) cost / shares else 0.0
}

/**
 * Average-cost method: a buy adds its price times shares plus the fee to the cost; bonus shares add shares at no cost;
 * a sale takes out shares at the average cost, and the profit is what you received after the fee minus that cost.
 */
fun holdings(trades: List<Trade>): Map<String, Holding> {
    val out = LinkedHashMap<String, Holding>()
    for (t in trades.sortedWith(compareBy({ it.date }, { it.line }))) {
        val h = out.getOrPut(t.symbol) { Holding(t.symbol) }
        when (t.kind) {
            Kind.BUY -> { h.shares += t.qty; h.cost += t.qty * t.price + t.fee; h.bought += t.qty * t.price + t.fee }
            Kind.BONUS -> { if (h.shares <= 0) fail("Line ${t.line + 1}: bonus ${t.symbol} shares on ${t.date}, but you hold none then. Check the date."); h.shares += t.qty }
            Kind.DIVIDEND -> { if (h.bought <= 0) fail("Line ${t.line + 1}: a ${t.symbol} dividend on ${t.date}, before any ${t.symbol} buy. Check the date or symbol."); h.dividends += t.price }
            Kind.SELL -> {
                if (t.qty > h.shares + 1e-9) fail("Line ${t.line + 1}: you sell ${Num.fmtSmart(t.qty)} ${t.symbol} on ${t.date} but hold only ${Num.fmtSmart(h.shares)} then.")
                val out0 = h.avg * t.qty
                h.realized += t.qty * t.price - t.fee - out0
                h.shares -= t.qty; h.cost -= out0
                if (h.shares < 1e-9) { h.shares = 0.0; h.cost = 0.0 }
            }
        }
    }
    return out
}

private fun rs(x: Double) = "Rs " + Num.fmt(x, 2).replace("Rs -", "-Rs ")
private fun signed(x: Double) = (if (x < -0.005) "-Rs " else if (x > 0.005) "+Rs " else "Rs ") + Num.fmt(Math.abs(x), 2)

fun buildSpec() = AppSpec(
    title = "Stock Portfolio Notes",
    tagline = "Holdings and average price",
    fields = listOf(
        Field("trades", "Trades: date buy/sell shares SYMBOL @ price fee", FieldType.MULTILINE,
            "2026-01-10 buy 100 OGDC @ 120 fee 50\n2026-02-15 buy 200 OGDC @ 150 fee 100\n2026-03-01 sell 100 OGDC @ 200 fee 80\n" +
                "2026-04-05 buy 500 HBL @ 100\n2026-05-02 bonus 50 HBL\n2026-09-20 dividend HBL 2,000\n2026-06-10 buy 10 LUCK @ 800\n2026-07-01 sell 10 LUCK @ 750",
            help = "Also \"2026-05-02 bonus 50 HBL\" for bonus shares and \"2026-09-20 dividend HBL 2000\" for cash received. Fee is optional (broker, CVT and other charges)."),
        Field("prices", "Latest prices: SYMBOL price", FieldType.MULTILINE, "OGDC 215.30\nHBL 110",
            help = "Example prices. Type today's prices from your broker's app or the PSX website."),
        Field("search", "Show only symbols containing", FieldType.TEXT, ""),
        Field("showSold", "Show shares you have sold out of", FieldType.CHECK, "true"),
    ),
) { v ->
    val all = holdings(parseTrades(v["trades"]))
    val prices = parsePrices(v["prices"])
    prices.keys.firstOrNull { it !in all }?.let { fail("$it has a price but no trades. Check the symbol.") }
    val q = v["search"].orEmpty().trim().uppercase()
    val list = all.values.filter { q.isEmpty() || it.symbol.contains(q) }
    if (list.isEmpty()) fail("No symbol contains \"$q\".")
    val open = list.filter { it.shares > 0 }
    val priced = open.filter { it.symbol in prices }
    val invested = open.sumOf { it.cost }
    val value = priced.sumOf { it.shares * prices.getValue(it.symbol) }
    val pricedCost = priced.sumOf { it.cost }
    val unreal = value - pricedCost
    val realized = list.sumOf { it.realized }
    val divs = list.sumOf { it.dividends }
    val missing = open.filter { it.symbol !in prices }.map { it.symbol }
    val top = priced.maxByOrNull { it.shares * prices.getValue(it.symbol) }
    Output(
        items = listOf(
            "Invested in shares you hold" to rs(invested),
            "Market value" to if (priced.isEmpty()) "Add prices to see it" else rs(value) + if (missing.isNotEmpty()) " (no price for ${missing.joinToString(", ")})" else "",
            "Unrealised profit / loss" to if (priced.isEmpty()) "—" else signed(unreal) + if (pricedCost > 0) " (${Num.fmt(unreal * 100 / pricedCost, 2)}%)" else "",
            "Realised profit / loss from sales" to signed(realized),
            "Dividends received" to rs(divs),
            "Total gain" to signed((if (priced.isEmpty()) 0.0 else unreal) + realized + divs),
            "Biggest holding" to (top?.let { "${it.symbol}, ${Num.fmt(it.shares * prices.getValue(it.symbol) * 100 / value, 1)}% of value" } ?: "—"),
        ),
        columns = listOf("Symbol", "Shares", "Avg price", "Invested", "Price", "Value", "Profit / loss"),
        rows = list.filter { it.shares > 0 || v["showSold"] == "true" }.sortedByDescending { it.cost }.map { h ->
            val p = prices[h.symbol]
            if (h.shares <= 0) listOf(h.symbol, "0", "—", "—", p?.let { Num.fmt(it, 2) } ?: "—", "Sold out", "Realised " + signed(h.realized))
            else listOf(h.symbol, Num.fmtSmart(h.shares, 4), Num.fmt(h.avg, 2), Num.fmt(h.cost, 2), p?.let { Num.fmt(it, 2) } ?: "?",
                p?.let { Num.fmt(h.shares * it, 2) } ?: "?", p?.let { val g = h.shares * it - h.cost; signed(g) + if (h.cost > 0) " (${Num.fmt(g * 100 / h.cost, 1)}%)" else "" } ?: "?")
        },
        note = "Average price includes the fees you typed. A sale takes shares out at the average price, so the average of what is left does not change; bonus shares lower it. " +
            "Capital gains tax is not deducted. Prices are only what you type; this app does not fetch live prices.",
    )
}
