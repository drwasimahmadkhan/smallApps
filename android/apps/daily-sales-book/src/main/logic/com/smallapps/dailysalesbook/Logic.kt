package com.smallapps.dailysalesbook

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

data class Sale(val item: String, val qty: Double, val price: Double, val cost: Double?)

/** Lines like "Sugar 1kg, 12, 160, 145" (item, quantity, sale price each, optional cost each). */
fun parseSales(text: String?): List<Sale> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        if (p.size !in 3..4 || p[0].isEmpty()) fail("Line ${i + 1}: write item, quantity, price, cost, like \"Sugar 1kg, 12, 160, 145\".")
        Sale(p[0], Num.parse(p[1], "Quantity on line ${i + 1}", positive = true), Num.parse(p[2], "Price on line ${i + 1}", min = 0.0),
            p.getOrNull(3)?.takeIf { it.isNotEmpty() }?.let { Num.parse(it, "Cost on line ${i + 1}", min = 0.0) })
    }
    if (out.isEmpty()) fail("Add at least one sale.")
    return out
}

fun buildSpec() = AppSpec(
    title = "Daily Sales Book",
    tagline = "Shopkeeper daily sales log",
    fields = listOf(
        Field("sales", "Today's sales: item, qty, price, cost", FieldType.MULTILINE,
            "Sugar 1kg, 12, 160, 145\nCooking oil 1L, 6, 560, 520\nTea 200g, 9, 420, 380\nEggs (dozen), 15, 360, 330\nBread, 20, 140, 120\nSoap, 8, 110"),
        Field("expenses", "Shop expenses today", default = "1500"),
    ),
) { v ->
    val s = parseSales(v["sales"]); val exp = Num.parse(v["expenses"], "Expenses", min = 0.0)
    val revenue = s.sumOf { it.qty * it.price }
    val withCost = s.filter { it.cost != null }
    val gross = withCost.sumOf { it.qty * (it.price - it.cost!!) }
    val missing = s.filter { it.cost == null }
    Output(
        items = listOf("Sales" to Num.fmt(revenue, 0), "Gross profit" to Num.fmt(gross, 0) + if (missing.isNotEmpty()) " (without ${missing.size} item${if (missing.size > 1) "s" else ""} with no cost)" else "",
            "Margin" to if (withCost.isNotEmpty()) Num.pct(gross / withCost.sumOf { it.qty * it.price } * 100, 1) else "—",
            "Profit after expenses" to Num.fmt(gross - exp, 0), "Top seller" to s.maxBy { it.qty * it.price }.item),
        columns = listOf("Item", "Qty", "Sales", "Profit"),
        rows = s.sortedByDescending { it.qty * it.price }.map { listOf(it.item, Num.fmtSmart(it.qty, 2), Num.fmt(it.qty * it.price, 0), it.cost?.let { c -> Num.fmt(it.qty * (it.price - c), 0) } ?: "—") },
    )
}
