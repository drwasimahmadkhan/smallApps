package com.smallapps.profitmarginmobile

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

/** Margin is profit as a share of the selling price; markup is profit as a share of cost. */
fun priceForMargin(cost: Double, marginPct: Double): Double { if (marginPct >= 100) fail("Margin must be below 100%."); return cost / (1 - marginPct / 100) }
fun priceForMarkup(cost: Double, markupPct: Double) = cost * (1 + markupPct / 100)

fun buildSpec() = AppSpec(
    title = "Profit Margin (mobile)",
    tagline = "Cost and price helper",
    fields = listOf(
        Field("mode", "I know", FieldType.SELECT, "Cost and selling price", listOf("Cost and selling price", "Cost and margin I want", "Cost and markup I want")),
        Field("cost", "Cost per item", default = "800"),
        Field("price", "Selling price", default = "1000"),
        Field("pct", "Margin or markup (%)", default = "25"),
        Field("qty", "Items sold (optional)", default = ""),
    ),
) { v ->
    val cost = Num.parse(v["cost"], "Cost", positive = true, max = 1e12)
    val price = when (v["mode"]) {
        "Cost and margin I want" -> priceForMargin(cost, Num.parse(v["pct"], "Margin", min = -1000.0, max = 99.99))
        "Cost and markup I want" -> priceForMarkup(cost, Num.parse(v["pct"], "Markup", min = -99.99, max = 100000.0))
        else -> Num.parse(v["price"], "Selling price", positive = true, max = 1e12)
    }
    val profit = price - cost
    val items = mutableListOf("Selling price" to Num.fmt(price), "Profit per item" to Num.fmt(profit), "Margin" to Num.pct(profit / price * 100), "Markup" to Num.pct(profit / cost * 100),
        "Largest discount before a loss" to if (profit > 0) "${Num.pct(profit / price * 100)} (${Num.fmt(profit)} off)" else "None: already at or below cost")
    v["qty"]?.takeIf { it.isNotBlank() }?.let {
        val q = Num.parse(it, "Items sold", min = 0.0, max = 1e9)
        items += "Total sales" to Num.fmt(price * q); items += "Total cost" to Num.fmt(cost * q); items += "Total profit" to Num.fmt(profit * q)
    }
    Output(items = items, note = if (profit < 0) "You are selling below cost." else "A 25% margin is the same as a 33.3% markup: margin divides by price, markup by cost.")
}
