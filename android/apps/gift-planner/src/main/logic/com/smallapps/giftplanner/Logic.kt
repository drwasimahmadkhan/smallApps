package com.smallapps.giftplanner

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail

data class Gift(val person: String, val idea: String, val price: Double, val bought: Boolean)

/** Lines like "Ammi, shawl, 4500, yes" (person, idea, price, bought yes/no). */
fun parseGifts(text: String?): List<Gift> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.fields(line, 3..4)
        if (p.size !in 3..4 || p[0].isEmpty()) fail("Line ${i + 1}: write person, idea, price, bought, like \"Ammi, shawl, 4500, yes\" (no commas inside the price).")
        val b = p.getOrNull(3)?.lowercase() ?: "no"
        if (b !in setOf("yes", "no", "y", "n", "")) fail("Line ${i + 1}: write yes or no for bought.")
        Gift(p[0], p[1].ifEmpty { "Gift" }, Num.parse(p[2], "Price on line ${i + 1}", min = 0.0, max = 1e10), b.startsWith("y"))
    }
    if (out.isEmpty()) fail("Add at least one gift.")
    return out
}

fun buildSpec() = AppSpec(
    title = "Gift Planner",
    tagline = "Gift ideas and budget",
    fields = listOf(
        Field("budget", "Total budget", default = "25000"),
        Field("list", "Gifts: person, idea, price, bought", FieldType.MULTILINE,
            "Ammi, shawl, 4500, yes\nAbbu, wallet, 3000, no\nSara, art set, 2200, yes\nNephews (3), toy cars, 3600, no\nHina, perfume, 6500, no\nCousin's wedding, cash envelope, 5000, no"),
    ),
) { v ->
    val budget = Num.parse(v["budget"], "Budget", min = 0.0, max = 1e11); val g = parseGifts(v["list"])
    val spent = g.filter { it.bought }.sumOf { it.price }; val planned = g.sumOf { it.price }
    Output(
        items = listOf("Spent" to Num.fmt(spent, 0), "Still to buy" to "${Num.fmt(planned - spent, 0)} for ${g.count { !it.bought }} gift${if (g.count { !it.bought } == 1) "" else "s"}",
            if (planned <= budget) "Left after all gifts" to Num.fmt(budget - planned, 0) else "Over budget by" to Num.fmt(planned - budget, 0),
            "Most expensive" to g.maxBy { it.price }.let { "${it.idea} for ${it.person}" },
            "People" to "${g.map { it.person.lowercase() }.distinct().size}"),
        columns = listOf("Person", "Gift", "Price", "Bought"),
        rows = g.sortedWith(compareBy<Gift> { it.bought }.thenByDescending { it.price }).map { listOf(it.person, it.idea, Num.fmt(it.price, 0), if (it.bought) "Yes" else "No") },
    )
}
