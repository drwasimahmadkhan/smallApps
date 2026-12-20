package com.smallapps.salescounter

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail

data class Price(val item: String, val price: Double)
data class Sale(val item: String, val qty: Int, val online: Boolean)

/** Lines like "Chai, 60". */
fun parsePrices(text: String?): List<Price> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.fields(line, 2)
        if (p.size != 2 || p[0].isEmpty()) fail("Price line ${i + 1}: write item, price, like \"Chai, 60\".")
        Price(p[0], Num.parse(p[1], "Price on line ${i + 1}", positive = true, max = 1e8))
    }
    if (out.isEmpty()) fail("Add at least one item to the price list.")
    out.groupBy { it.item.lowercase() }.values.firstOrNull { it.size > 1 }?.let { fail("${it[0].item} is in the price list twice.") }
    return out
}

/** Lines like "Chai, 45" or "Chai, 12, online" (card, JazzCash, Easypaisa or bank transfer). */
fun parseSales(text: String?, prices: List<Price>): List<Sale> =
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.fields(line, 2..3)
        if (p.size !in 2..3) fail("Sale line ${i + 1}: write item, quantity (and \"online\" if not paid in cash), like \"Chai, 12\".")
        val price = prices.firstOrNull { it.item.equals(p[0], true) } ?: fail("Sale line ${i + 1}: \"${p[0]}\" is not in the price list.")
        val mode = p.getOrNull(2)?.lowercase()
        if (mode != null && mode != "online" && mode != "cash") fail("Sale line ${i + 1}: after the quantity write only \"online\" or \"cash\".")
        Sale(price.item, Num.parseInt(p[1], "Quantity on sale line ${i + 1}", min = 1, max = 100000), mode == "online")
    }

fun buildSpec() = AppSpec(
    title = "Sales Counter",
    tagline = "Quick sales tally",
    fields = listOf(
        Field("prices", "Price list: item, price", FieldType.MULTILINE, "Chai, 60\nSamosa, 40\nParatha, 80\nAnda paratha, 150\nLassi, 120\nWater bottle, 70"),
        Field("sales", "Sold: item, quantity, online", FieldType.MULTILINE,
            "Chai, 45\nSamosa, 30\nParatha, 22\nAnda paratha, 14, online\nLassi, 9\nChai, 12, online\nWater bottle, 6",
            help = "Add a line each time you count up. Write \"online\" when paid by card, JazzCash, Easypaisa or bank transfer."),
        Field("opening", "Cash in the drawer at the start", default = "2000"),
        Field("paidOut", "Cash taken out for expenses", default = "0"),
        Field("counted", "Cash counted now (leave blank to skip)", FieldType.TEXT, ""),
    ),
) { v ->
    val prices = parsePrices(v["prices"])
    val sales = parseSales(v["sales"], prices)
    val opening = Num.parse(v["opening"], "Cash at the start", min = 0.0, max = 1e10)
    val paidOut = Num.parse(v["paidOut"], "Cash taken out", min = 0.0, max = 1e10)
    val counted = v["counted"]?.trim().orEmpty().takeIf { it.isNotEmpty() }?.let { Num.parse(it, "Cash counted", min = 0.0, max = 1e10) }
    fun amount(s: Sale) = s.qty * prices.first { it.item == s.item }.price
    val total = sales.sumOf { amount(it) }
    val online = sales.filter { it.online }.sumOf { amount(it) }
    val cash = total - online
    val expected = opening + cash - paidOut
    if (expected < -0.005) fail("More cash was taken out than the drawer could hold. Check the cash taken out.")
    val byItem = prices.map { p -> Triple(p, sales.filter { it.item == p.item }.sumOf { it.qty }, sales.filter { it.item == p.item }.sumOf { amount(it) }) }
        .sortedByDescending { it.third }
    val best = byItem.firstOrNull { it.second > 0 }
    val check = when {
        counted == null -> "Not counted yet"
        counted - expected > 0.005 -> "Over by ${Num.fmt(counted - expected, 0)}"
        expected - counted > 0.005 -> "Short by ${Num.fmt(expected - counted, 0)}"
        else -> "Matches"
    }
    Output(
        items = listOf(
            "Total sales" to Num.fmt(total, 0),
            "Cash sales" to Num.fmt(cash, 0),
            "Online sales" to Num.fmt(online, 0),
            "Items sold" to "${sales.sumOf { it.qty }}",
            "Best seller" to (best?.let { "${it.first.item}: ${it.second} sold for ${Num.fmt(it.third, 0)}" } ?: "Nothing sold yet"),
            "Cash that should be in the drawer" to Num.fmt(expected, 0),
            "Cash check" to check,
        ),
        columns = listOf("Item", "Price", "Sold", "Amount", "Share"),
        rows = byItem.map { (p, q, a) -> listOf(p.item, Num.fmtSmart(p.price), "$q", Num.fmt(a, 0), if (total > 0) Num.pct(a / total * 100, 1) else "—") },
        note = "Drawer cash = cash at the start + cash sales − cash taken out. Online payments do not go into the drawer.",
    )
}
