package com.smallapps.discountcalculatormobile

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

data class Discount(val finalPrice: Double, val saved: Double, val effectivePct: Double)

fun discount(price: Double, discounts: List<Double>): Discount {
    var p = price
    discounts.forEach { p *= 1 - it / 100 }
    return Discount(p, price - p, if (price > 0) (price - p) / price * 100 else 0.0)
}

fun parseDiscounts(text: String): List<Double> {
    // "12,5" could be a decimal comma (12.5%) or two discounts; refuse it rather than guess.
    if (Regex("""\d,\d""").containsMatchIn(text)) fail("Use a point for decimals, like 12.5, and + or a space between discounts, like 20 + 10.")
    val parts = text.split(Regex("""[,+\s]+""")).map { it.trim().removeSuffix("%") }.filter { it.isNotEmpty() }
    if (parts.isEmpty()) fail("Enter at least one discount.")
    if (parts.size > 10) fail("Enter at most 10 discounts.")
    return parts.mapIndexed { i, s -> Num.parse(s, "discount ${i + 1}", min = 0.0, max = 100.0) }
}

fun buildSpec() = AppSpec(
    title = "Discount Calculator (mobile)",
    tagline = "Sale price after discounts",
    fields = listOf(
        Field("price", "Original price", default = "5000"),
        Field("discounts", "Discounts % (e.g. 20 + 10)", FieldType.TEXT, "20 + 10", help = "Each discount applies after the previous one."),
        Field("tax", "Sales tax % added after discount", default = "0"),
    ),
) { v ->
    val price = Num.parse(v["price"], "the original price", min = 0.0, max = 1e12)
    val list = parseDiscounts(v["discounts"] ?: "")
    val d = discount(price, list)
    val tax = Num.parse(v["tax"]?.ifBlank { "0" }?.trim()?.removeSuffix("%"), "the sales tax", min = 0.0, max = 100.0)
    var p = price
    Output(items = listOf("Final price" to Num.fmt(d.finalPrice), "You save" to Num.fmt(d.saved), "Combined discount" to Num.pct(d.effectivePct)) +
        (if (tax > 0) listOf("Sales tax" to Num.fmt(d.finalPrice * tax / 100), "You pay with tax" to Num.fmt(d.finalPrice * (1 + tax / 100))) else emptyList()),
        columns = listOf("Step", "Discount", "Amount off", "Price after"),
        rows = list.mapIndexed { i, pc -> val off = p * pc / 100; p -= off; listOf("${i + 1}", Num.fmtSmart(pc) + "%", Num.fmt(off), Num.fmt(p)) },
        note = "Stacked discounts multiply: 20% then 10% is 28% off, not 30%.")
}
