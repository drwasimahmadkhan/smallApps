package com.smallapps.familyshoppinglist

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail

const val ANYONE = "Anyone"

data class Need(val item: String, val qty: Double, val askedBy: String, val buyer: String, val price: Double?, val got: Boolean, val line: Int) {
    val amount: Double? get() = price?.let { it * qty }
    val key: String get() = item.lowercase().replace(Regex("""\s+"""), " ")
}

private val TICK = setOf("got", "bought", "done", "x")

/** Lines like "Atta 10 kg, 1, Ammi, Bilal, 1250": item, quantity, asked by, who buys, price each. Add ", got" once bought. */
fun parseNeeds(text: String?): List<Need> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add at least one item, like \"Atta 10 kg, 1, Ammi, Bilal, 1250\".")
    if (lines.size > 300) fail("Keep the list to 300 items or fewer.")
    return lines.mapIndexed { i, line ->
        val p = Rows.fields(line, 3..6).toMutableList()
        val got = p.size > 1 && p.last().lowercase() in TICK
        if (got) p.removeAt(p.size - 1)
        if (p.size !in 3..5) fail("Line ${i + 1}: write item, quantity, asked by, who buys, price each, like \"Atta 10 kg, 1, Ammi, Bilal, 1250\". Who buys and price can be left out.")
        if (p[0].isEmpty()) fail("Line ${i + 1}: the item name is missing.")
        if (p[2].isEmpty()) fail("Line ${i + 1}: write who asked for ${p[0]}.")
        val qty = if (p[1].isEmpty()) 1.0 else Num.parse(p[1], "Quantity on line ${i + 1}", positive = true, max = 10000.0)
        val buyer = p.getOrNull(3)?.takeIf { it.isNotEmpty() }?.let { if (it.equals(ANYONE, true)) ANYONE else it } ?: ANYONE
        val price = p.getOrNull(4)?.takeIf { it.isNotEmpty() }
            ?.let { Num.parse(it.replace(Regex("""^(?i)rs\.?\s*"""), ""), "Price on line ${i + 1}", min = 0.0, max = 1e7) }
        Need(p[0], qty, p[2], buyer, price, got, i)
    }
}

private fun rs(n: Double) = "Rs ${Num.fmt(n, 0)}"
private fun items(n: Int) = if (n == 1) "1 item" else "$n items"

/** Buyers in the order they first appear, with "Anyone" last. Names match without caring about capitals. */
fun buyers(list: List<Need>): List<String> {
    val names = list.map { it.buyer }.distinctBy { it.lowercase() }
    return names.filter { it != ANYONE } + names.filter { it == ANYONE }
}

/** The message to paste into the family group: what each person still has to buy. */
fun message(left: List<Need>, who: List<String>): String =
    if (left.isEmpty()) "Nothing left to buy." else "Still to buy:\n" + who.mapNotNull { b ->
        val mine = left.filter { it.buyer.equals(b, true) }
        if (mine.isEmpty()) null else "$b: " + mine.joinToString(", ") { "${it.item} × ${Num.fmtSmart(it.qty, 2)}" }
    }.joinToString("\n")

fun buildSpec() = AppSpec(
    title = "Family Shopping List",
    tagline = "Shared list for the house",
    fields = listOf(
        Field("list", "Items: name, quantity, asked by, who buys, price each (add \", got\" when bought)", FieldType.MULTILINE,
            "Atta 10 kg, 1, Ammi, Bilal, 1250\nCooking oil 1 L, 3, Ammi, Bilal, 560\nMilk 1 L, 6, Sara, Sara, 220\nEggs (dozen), 1, Abbu, Sara, 360, got\nTomatoes 1 kg, 2, Ammi, , 120\nMilk 1 L, 2, Ammi, Bilal, 220\nShampoo, 1, Sara, Sara, 650\nSugar 1 kg, 2, Ammi, Bilal, 150, got",
            help = "Leave \"who buys\" empty if anyone going out can pick it up. Price is optional."),
        Field("view", "Show the list for (a name, or empty for everyone)", FieldType.TEXT, ""),
        Field("budget", "Household budget for this list in rupees (optional)", default = "6000"),
    ),
) { v ->
    val all = parseNeeds(v["list"])
    val budget = v["budget"]?.takeIf { it.isNotBlank() }?.let { Num.parse(it, "Budget", min = 0.0, max = 1e9) }
    val who = buyers(all)
    val view = v["view"].orEmpty().trim().takeIf { it.isNotEmpty() && !it.equals("everyone", true) }
    if (view != null && who.none { it.equals(view, true) })
        fail("No one called $view is buying anything. Names on the list: ${who.joinToString(", ")}.")
    val left = all.filter { !it.got }; val got = all.filter { it.got }
    val total = all.sumOf { it.amount ?: 0.0 }
    val shownWho = if (view == null) who else who.filter { it.equals(view, true) || it == ANYONE }
    val twice = left.groupBy { it.key }.values.filter { g -> g.size > 1 }
        .map { g -> "${g[0].item}: " + g.joinToString(", ") { "${it.askedBy} ${Num.fmtSmart(it.qty, 2)}" } }
    val noPrice = left.filter { it.price == null }
    val share = who.mapNotNull { b ->
        val mine = left.filter { it.buyer.equals(b, true) }
        if (mine.isEmpty()) null else "$b ${items(mine.size)} ${rs(mine.sumOf { it.amount ?: 0.0 })}"
    }
    val spent = who.mapNotNull { b ->
        val mine = got.filter { it.buyer.equals(b, true) }
        if (mine.isEmpty()) null else "$b ${rs(mine.sumOf { it.amount ?: 0.0 })}"
    }
    val rows = shownWho.flatMap { b -> all.filter { it.buyer.equals(b, true) }.sortedBy { it.got } }
    Output(
        items = listOf(
            "Still to buy" to "${items(left.size)}, ${rs(left.sumOf { it.amount ?: 0.0 })}",
            "Already bought" to "${items(got.size)}, ${rs(got.sumOf { it.amount ?: 0.0 })}",
            "Who buys what" to share.joinToString("; ").ifEmpty { "Nothing left" },
            "Asked for twice" to twice.joinToString("; ").ifEmpty { "None" },
            "Paid so far by" to spent.joinToString("; ").ifEmpty { "Nothing bought yet" },
            "Budget" to when {
                budget == null -> "No budget set"
                total > budget -> "${rs(total - budget)} over budget"
                else -> "${rs(budget - total)} to spare"
            },
        ) + (if (view != null) {
            val mine = left.filter { it.buyer.equals(view, true) }; val any = left.count { it.buyer == ANYONE }
            listOf("For ${who.first { it.equals(view, true) }}" to "${items(mine.size)} to buy, ${rs(mine.sumOf { it.amount ?: 0.0 })}" + if (any > 0 && !view.equals(ANYONE, true)) ", plus ${items(any)} anyone can get" else "")
        } else emptyList()) + (if (noPrice.isNotEmpty()) listOf("No price yet" to noPrice.joinToString(", ") { it.item }) else emptyList()),
        text = message(left, shownWho),
        columns = listOf("Item", "Qty", "Asked by", "Who buys", "Amount", ""),
        rows = rows.map { listOf(it.item, Num.fmtSmart(it.qty, 2), it.askedBy, it.buyer, it.amount?.let { a -> Num.fmt(a, 0) } ?: "—", if (it.got) "Got" else "To buy") },
        note = "Copy the result and paste it into the family WhatsApp group. The phone keeps one list; it does not sync between phones by itself.",
    )
}
