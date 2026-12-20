package com.smallapps.shoppingpricecompare

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail

data class Offer(val name: String, val price: Double, val qty: Double, val perUnit: Double)

val UNITS = mapOf("g / ml" to 1.0, "kg / litre" to 1000.0, "pieces" to 1.0)

/** A size like "400", "3x400", "1.5kg" or "500 ml" in base units (g, ml or pieces); a unit after the number overrides [defaultFactor]. */
fun parseSize(s: String, defaultFactor: Double, label: String): Double {
    val m = Regex("""^([\d.,\sxX×*]+?)\s*(kg|g|ml|l|litre|liter|pcs)?$""").matchEntire(s.trim().lowercase()) ?: fail("$label: write a size like 400, 3x400 or 1.5kg.")
    val factor = when (m.groupValues[2]) { "kg", "l", "litre", "liter" -> 1000.0; "g", "ml", "pcs" -> 1.0; else -> defaultFactor }
    val qty = m.groupValues[1].split('x', '×', '*').map { Num.parse(it, label, positive = true) }.fold(1.0) { a, b -> a * b }
    if (qty * factor > 1e9) fail("$label is too large.")
    return qty * factor
}

/** Lines like "Brand A, 450, 1" = name, price, size (in the chosen unit). "3x200" and "1.5kg" sizes work too. */
fun parseOffers(text: String?, defaultFactor: Double = 1.0): List<Offer> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.fields(line, 3)
        if (p.size != 3) fail("Line ${i + 1}: write name, price, size.")
        val qty = parseSize(p[2], defaultFactor, "Size on line ${i + 1}")
        val price = Num.parse(p[1], "Price on line ${i + 1}", positive = true, max = 1e10)
        Offer(p[0].ifEmpty { "Item ${i + 1}" }, price, qty, price / qty)
    }
    if (out.size < 2) fail("Add at least two items to compare.")
    return out
}

fun buildSpec() = AppSpec(
    title = "Shopping Price Compare",
    tagline = "Compare unit prices in store",
    fields = listOf(
        Field("items", "Items: name, price, size", FieldType.MULTILINE, "Small pack, 180, 400\nLarge pack, 420, 1000\nMulti-pack, 520, 3x400", help = "Size like 400, 3x400 for a pack of 3, or with its own unit like 1.5kg or 500ml."),
        Field("unit", "Sizes are in", FieldType.SELECT, "g / ml", UNITS.keys.toList()),
    ),
) { v ->
    val unit = v["unit"] ?: "g / ml"
    val offers = parseOffers(v["items"], UNITS[unit] ?: 1.0).sortedBy { it.perUnit }
    val per = if (unit == "pieces") 1.0 else 1000.0
    val perLabel = if (unit == "pieces") "per piece" else "per kg / litre"
    val scale = per  // sizes are held in g, ml or pieces
    val best = offers.first()
    Output(
        items = listOf("Best value" to best.name, "Price $perLabel" to Num.fmt(best.perUnit * scale),
            "Saves vs the dearest" to Num.pct((1 - best.perUnit / offers.last().perUnit) * 100, 0)),
        columns = listOf("Item", perLabel.replaceFirstChar { it.uppercase() }, "Extra cost"),
        rows = offers.map { listOf(it.name, Num.fmt(it.perUnit * scale), if (it === best) "best" else "+" + Num.pct((it.perUnit / best.perUnit - 1) * 100, 0)) },
        note = "Cheapest per unit is only a saving if you will use it all before it goes off.",
    )
}
