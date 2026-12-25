package com.smallapps.shoppinglist

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail

data class Item(val name: String, val qty: Double, val category: String, val price: Double?, val got: Boolean, val line: Int) {
    val amount: Double? get() = price?.let { it * qty }
}

private val TICK = setOf("got", "done", "bought", "x", "✓")
private val RS = Regex("""^(?i)rs\.?\s*""")
private val PRICE = Regex("""^[+-]?\d[\d,]*(?:\.\d+)?$""")

/** Lines like "Atta 10 kg, 1, Grocery, 1250" (item, quantity, category, price each); add ", got" once it is in the basket. */
fun parseList(text: String?): List<Item> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add at least one item, like \"Atta 10 kg, 1, Grocery, 1250\".")
    if (lines.size > 300) fail("Keep the list to 300 items or fewer.")
    return lines.mapIndexed { i, line ->
        val p = Rows.fields(line, 1..5).toMutableList()
        val got = p.size > 1 && p.last().lowercase() in TICK
        if (got) p.removeAt(p.size - 1)
        if (p.size > 4) fail("Line ${i + 1}: write item, quantity, category, price each (and \"got\" when bought).")
        if (p[0].isEmpty()) fail("Line ${i + 1}: the item name is missing.")
        val qty = p.getOrNull(1)?.takeIf { it.isNotEmpty() }?.let { Num.parse(it, "Quantity on line ${i + 1}", positive = true, max = 10000.0) } ?: 1.0
        // "Milk, 2, 220" leaves out the category: a third field that is a price is the price, not a category named "220".
        if (p.size == 3 && PRICE.matches(p[2].replace(RS, ""))) p.add(2, "")
        val price = p.getOrNull(3)?.takeIf { it.isNotEmpty() }?.let { Num.parse(it.replace(RS, ""), "Price on line ${i + 1}", min = 0.0, max = 1e7) }
        Item(p[0], qty, p.getOrNull(2)?.takeIf { it.isNotEmpty() } ?: "Other", price, got, i)
    }
}

private fun rs(n: Double) = "Rs ${Num.fmt(n, 0)}"
private fun count(n: Int) = if (n == 1) "1 item" else "$n items"

fun buildSpec() = AppSpec(
    title = "Shopping List",
    tagline = "Lists with categories and ticks",
    fields = listOf(
        Field("list", "Items: name, quantity, category, price each (add \", got\" when bought)", FieldType.MULTILINE,
            "Atta 10 kg, 1, Grocery, 1250\nSugar 1 kg, 2, Grocery, 150, got\nCooking oil 1 L, 3, Grocery, 560\nMilk 1 L, 6, Dairy, 220\nEggs (dozen), 1, Dairy, 360, got\nTomatoes 1 kg, 2, Vegetables, 120\nOnions 1 kg, 3, Vegetables, 90\nDishwashing liquid, 1, Household, 450",
            help = "Quantity, category and price are optional."),
        Field("budget", "Budget in rupees (optional)", default = "6000"),
        Field("hideGot", "Hide items already bought", FieldType.CHECK, "false"),
        Field("order", "Arrange by", FieldType.SELECT, "Category", options = listOf("Category", "List order")),
    ),
) { v ->
    val items = parseList(v["list"])
    val budget = v["budget"]?.takeIf { it.isNotBlank() }?.let { Num.parse(it, "Budget", min = 0.0, max = 1e9) }
    val left = items.filter { !it.got }; val got = items.filter { it.got }
    val total = items.sumOf { it.amount ?: 0.0 }
    val leftCost = left.sumOf { it.amount ?: 0.0 }
    val cats = items.map { it.category.lowercase() }.distinct()
    val shown = items.filter { !(v["hideGot"] == "true" && it.got) }.let { list ->
        if (v["order"] == "List order") list else list.sortedWith(compareBy({ cats.indexOf(it.category.lowercase()) }, { it.got }, { it.line }))
    }
    val noPrice = left.filter { it.price == null }
    val catLeft = cats.mapNotNull { c ->
        val inCat = left.filter { it.category.lowercase() == c }
        if (inCat.isEmpty()) null else "${inCat[0].category} ${inCat.size}"
    }
    Output(
        items = listOf(
            "Still to buy" to "${count(left.size)}, ${rs(leftCost)}",
            "Already bought" to "${count(got.size)}, ${rs(got.sumOf { it.amount ?: 0.0 })}",
            "Whole list" to rs(total),
            "Budget" to when {
                budget == null -> "No budget set"
                total > budget -> "${rs(total - budget)} over budget"
                else -> "${rs(budget - total)} to spare"
            },
            "Left by category" to catLeft.joinToString(", ").ifEmpty { "Nothing left" },
        ) + (if (noPrice.isNotEmpty()) listOf("No price yet" to noPrice.joinToString(", ") { it.name }) else emptyList()),
        columns = listOf("Item", "Qty", "Category", "Amount", ""),
        rows = shown.map { listOf(it.name, Num.fmtSmart(it.qty, 2), it.category, it.amount?.let { a -> Num.fmt(a, 0) } ?: "—", if (it.got) "Got" else "To buy") },
        note = if (left.isEmpty()) "Everything is bought." else "Amount is quantity times price each. Totals leave out items with no price.",
    )
}
