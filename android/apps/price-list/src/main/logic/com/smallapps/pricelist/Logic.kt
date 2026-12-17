package com.smallapps.pricelist

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail

/** A heading ("# Dairy") has a null price. */
data class Line(val name: String, val price: Double?, val unit: String?)

/** Lines like "Atta, 1850, 10 kg" (the unit is optional; "1,850" is fine) and "# Heading" lines. */
fun parseList(text: String?): List<Line> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        if (line.startsWith("#")) return@mapIndexed Line(line.trimStart('#').trim().ifEmpty { fail("Line ${i + 1}: write a heading after #.") }, null, null)
        val p = Rows.fields(line)
        val rest = p.drop(1)
        if (p.size < 2 || p[0].isEmpty() || rest.any { it.isEmpty() }) fail("Line ${i + 1}: write item, price, unit, like \"Atta, 1850, 10 kg\".")
        val unit = rest.last().takeIf { s -> s.any { it.isLetter() } }
        val priceParts = if (unit != null) rest.dropLast(1) else rest
        val priceText = priceParts.joinToString(",")
        if (priceParts.isEmpty() || (priceParts.size > 1 && !Regex("""^\d{1,3}(,\d{3})+(\.\d+)?$""").matches(priceText)))
            fail("Line ${i + 1}: write item, price, unit, like \"Atta, 1850, 10 kg\".")
        Line(p[0], Num.parse(priceText, "Price of ${p[0]}", positive = true, max = 1e9), unit)
    }
    if (out.none { it.price != null }) fail("Add at least one item with a price.")
    out.filter { it.price != null }.groupBy { it.name.lowercase() }.values.firstOrNull { it.size > 1 }?.let { fail("${it[0].name} is listed twice.") }
    return out
}

/** Change by pct and round to the nearest step. A price smaller than half a step is kept to the paisa instead of becoming 0. */
fun newPrice(old: Double, pct: Double, step: Double): Double {
    val raw = old * (1 + pct / 100)
    val r = Math.round(Num.round(raw / step, 6)) * step
    return if (r <= 0) Num.round(raw, 2) else r
}

fun buildSpec() = AppSpec(
    title = "Price List",
    tagline = "Product prices to share",
    fields = listOf(
        Field("shop", "Shop name", FieldType.TEXT, "Madina General Store"),
        Field("items", "Items: name, price, unit  (# for a heading)", FieldType.MULTILINE,
            "# Groceries\nAtta, 1850, 10 kg\nSugar, 165, kg\nBasmati rice, 380, kg\nCooking oil, 560, litre\n# Dairy\nMilk, 220, litre\nYogurt, 240, kg\nEggs, 420, dozen"),
        Field("change", "Change all prices by (%)", default = "5", help = "Use a minus sign for a sale, like -10. Use 0 to keep prices."),
        Field("round", "Round new prices to the nearest", FieldType.SELECT, "5", listOf("1", "5", "10", "50", "100")),
        Field("date", "Prices from", FieldType.DATE, Dates.today()),
        Field("phone", "Phone or WhatsApp to order (optional)", FieldType.TEXT, "0300-1234567"),
    ),
) { v ->
    val list = parseList(v["items"])
    val pct = Num.parse(v["change"], "Change", min = -90.0, max = 500.0)
    val step = Num.parse(v["round"], "Rounding", positive = true, max = 1000.0)
    val date = Dates.parse(v["date"], "the price date")
    val shop = v["shop"].orEmpty().trim()
    val priced = list.filter { it.price != null }.map { it to newPrice(it.price!!, pct, step) }
    val newOf = priced.associate { it.first to it.second }
    fun label(l: Line) = l.name + (l.unit?.let { " ($it)" } ?: "")
    val text = buildString {
        if (shop.isNotEmpty()) append(shop).append('\n')
        append("Price list, ").append(Dates.long(date)).append('\n')
        list.forEach { l -> if (l.price == null) append('\n').append(l.name.uppercase()).append('\n') else append(label(l)).append(": Rs ").append(Num.fmtSmart(newOf[l]!!)).append('\n') }
        v["phone"]?.trim()?.takeIf { it.isNotEmpty() }?.let { append("\nTo order: ").append(it) }
    }.trim()
    val oldSum = priced.sumOf { it.first.price!! }; val newSum = priced.sumOf { it.second }
    val cheap = priced.minBy { it.second }; val dear = priced.maxBy { it.second }
    Output(
        items = listOf(
            "Items" to "${priced.size}",
            "Whole list changed by" to (if (newSum >= oldSum) "+" else "") + Num.pct((newSum / oldSum - 1) * 100, 1),
            "Cheapest" to "${label(cheap.first)}, Rs ${Num.fmtSmart(cheap.second)}",
            "Dearest" to "${label(dear.first)}, Rs ${Num.fmtSmart(dear.second)}"),
        columns = listOf("Item", "Old", "New", "Change"),
        rows = priced.map { (l, n) -> listOf(label(l), Num.fmtSmart(l.price!!), Num.fmtSmart(n), (if (n >= l.price) "+" else "") + Num.fmtSmart(n - l.price)) },
        text = text,
        note = "Tap Copy result to paste the list into WhatsApp. Rounding means each price may move a little more or less than the percent.",
    )
}
