package com.smallapps.profitcalculator

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

data class Profit(val profit: Double, val markup: Double, val margin: Double)

fun profit(cost: Double, price: Double) = Profit(price - cost, if (cost > 0) (price - cost) / cost * 100 else Double.NaN, (price - cost) / price * 100)

fun priceForMargin(cost: Double, marginPct: Double): Double {
    if (marginPct >= 100) fail("Margin must be below 100%.")
    return cost / (1 - marginPct / 100)
}

fun buildSpec() = AppSpec(
    title = "Profit Calculator",
    tagline = "Cost, price and margin",
    fields = listOf(
        Field("cost", "Cost price (per item)", default = "800"),
        Field("price", "Selling price (per item)", default = "1000"),
        Field("other", "Other costs per item (packing, delivery, fees)", default = "0"),
        Field("qty", "Quantity sold", default = "1"),
        Field("target", "Target margin % (optional)", default = "30"),
    ),
) { v ->
    val buy = Num.parse(v["cost"], "Cost", min = 0.0, max = 1e10)
    val other = Num.parse(v["other"]?.ifBlank { "0" }, "Other costs", min = 0.0, max = 1e10)
    val cost = buy + other
    val price = Num.parse(v["price"], "Selling price", positive = true, max = 1e10)
    val qty = Num.parse(v["qty"]?.ifBlank { "1" }, "Quantity", positive = true, max = 1e7)
    val p = profit(cost, price)
    val items = mutableListOf(
        (if (p.profit >= 0) "Total profit" else "Total loss") to Num.fmt(kotlin.math.abs(p.profit * qty)),
        "Profit per item" to Num.fmt(p.profit),
        "Margin (on price)" to Num.pct(p.margin),
        "Markup (on cost)" to if (cost > 0) Num.pct(p.markup) else "—",
        "Total sales" to Num.fmt(price * qty),
        "Total cost" to Num.fmt(cost * qty),
    )
    v["target"]?.takeIf { it.isNotBlank() }?.let { Num.parse(it, "Target margin", min = 0.0, max = 99.0) }?.takeIf { it > 0 }?.let { items += "Price for ${Num.fmtSmart(it)}% margin" to Num.fmt(priceForMargin(cost, it)) }
    Output(items = items, note = "Margin is profit as a share of the selling price; markup is profit as a share of the full cost per item" +
        (if (other > 0) " (${Num.fmt(buy)} + ${Num.fmt(other)} other costs = ${Num.fmt(cost)})." else "."))
}
