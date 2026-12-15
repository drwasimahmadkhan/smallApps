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
    val parts = text.split(Regex("""[,+\s]+""")).map { it.trim().removeSuffix("%") }.filter { it.isNotEmpty() }
    if (parts.isEmpty()) fail("Enter at least one discount.")
    return parts.mapIndexed { i, s -> Num.parse(s, "Discount ${i + 1}", min = 0.0, max = 100.0) }
}

fun buildSpec() = AppSpec(
    title = "Discount Calculator (mobile)",
    tagline = "Sale price after discounts",
    fields = listOf(
        Field("price", "Original price", default = "5000"),
        Field("discounts", "Discounts % (e.g. 20 + 10)", FieldType.TEXT, "20 + 10", help = "Each discount applies after the previous one."),
    ),
) { v ->
    val d = discount(Num.parse(v["price"], "Price", min = 0.0), parseDiscounts(v["discounts"] ?: ""))
    Output(items = listOf("Final price" to Num.fmt(d.finalPrice), "You save" to Num.fmt(d.saved), "Combined discount" to Num.pct(d.effectivePct)))
}
