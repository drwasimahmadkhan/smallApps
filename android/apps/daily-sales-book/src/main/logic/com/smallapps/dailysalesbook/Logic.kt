package com.smallapps.dailysalesbook

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

data class Sale(val item: String, val qty: Double, val price: Double, val cost: Double?)

/**
 * Splits a line at its commas, except a comma written between two digits, which groups thousands:
 * "Oil 5L, 2, 2,850, 2,700" is Oil 5L / 2 / 2,850 / 2,700. Num.parse refuses a badly grouped number.
 */
fun fields(line: String): List<String> = line.split(Regex("""(?<!\d),|,(?!\d)""")).map { it.trim() }

/** Lines like "Sugar 1kg, 12, 160, 145" (item, quantity, sale price each, optional cost each). */
fun parseSales(text: String?): List<Sale> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = fields(line)
        if (p.size !in 3..4 || p[0].isEmpty()) fail("Line ${i + 1}: write item, quantity, price, cost with a comma and space between them, like \"Sugar 1kg, 12, 160, 145\".")
        Sale(p[0], Num.parse(p[1], "the quantity on line ${i + 1}", positive = true, max = 1e6), Num.parse(p[2], "the price on line ${i + 1}", min = 0.0, max = 1e8),
            p.getOrNull(3)?.takeIf { it.isNotEmpty() }?.let { Num.parse(it, "the cost on line ${i + 1}", min = 0.0, max = 1e8) })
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
        Field("opening", "Cash in drawer at opening", default = "5000"),
        Field("closing", "Cash counted at closing (optional)", default = ""),
    ),
) { v ->
    val s = parseSales(v["sales"]); val exp = Num.parse(v["expenses"]?.ifBlank { "0" }, "the expenses", min = 0.0, max = 1e10)
    val opening = Num.parse(v["opening"]?.ifBlank { "0" }, "the opening cash", min = 0.0, max = 1e10)
    val closing = v["closing"]?.takeIf { it.isNotBlank() }?.let { Num.parse(it, "the closing cash", min = 0.0, max = 1e10) }
    val revenue = s.sumOf { it.qty * it.price }
    val withCost = s.filter { it.cost != null }
    val gross = withCost.sumOf { it.qty * (it.price - it.cost!!) }
    val missing = s.filter { it.cost == null }
    Output(
        items = listOf("Sales" to Num.fmt(revenue, 0), "Gross profit" to Num.fmt(gross, 0) + if (missing.isNotEmpty()) " (without ${missing.size} item${if (missing.size > 1) "s" else ""} with no cost)" else "",
            "Margin" to if (withCost.isNotEmpty()) Num.pct(gross / withCost.sumOf { it.qty * it.price } * 100, 1) else "—",
            (if (missing.isEmpty()) "Profit after expenses" else "Profit after expenses (costed items only)") to Num.fmt(gross - exp, 0), "Top seller (by sales)" to s.maxBy { it.qty * it.price }.item,
            "Cash expected in drawer" to Num.fmt(opening + revenue - exp, 0)) +
            (closing?.let { c -> val d = c - (opening + revenue - exp); listOf("Drawer check" to when { Math.abs(d) < 0.5 -> "Matches"; d > 0 -> "${Num.fmt(d, 0)} extra"; else -> "${Num.fmt(-d, 0)} short" }) } ?: emptyList()),
        columns = listOf("Item", "Qty", "Sales", "Profit"),
        note = "The drawer check assumes every sale was paid in cash and expenses were paid from the drawer.",
        rows = s.sortedByDescending { it.qty * it.price }.map { listOf(it.item, Num.fmtSmart(it.qty, 2), Num.fmt(it.qty * it.price, 0), it.cost?.let { c -> Num.fmt(it.qty * (it.price - c), 0) } ?: "—") },
    )
}
