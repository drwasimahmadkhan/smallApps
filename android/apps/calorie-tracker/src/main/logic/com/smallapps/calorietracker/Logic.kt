package com.smallapps.calorietracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail
import com.smallapps.common.sentence

data class Food(val name: String, val qty: Double, val kcal: Double)

/**
 * Lines like "Roti, 2, 120" (food, how many, calories each) or "Lunch, 650" (one item with its calories).
 * [meal] names the box in messages, so a mistake in Dinner is not confused with one in Lunch.
 */
fun parseFoods(text: String?, meal: String = "this meal"): List<Food> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.size > 100) fail("$meal: keep it to 100 lines or fewer.")
    return lines.mapIndexed { i, line ->
        val at = "$meal, line ${i + 1}"
        val p = Rows.fields(line, 2..3)
        when (p.size) {
            2 -> Food(p[0].ifEmpty { "Item ${i + 1}" }, 1.0, Num.parse(p[1], "the calories in $at", min = 0.0, max = 10000.0))
            3 -> Food(p[0].ifEmpty { "Item ${i + 1}" }, Num.parse(p[1], "the amount in $at", positive = true, max = 100.0), Num.parse(p[2], "the calories in $at", min = 0.0, max = 10000.0))
            else -> fail("${sentence(at)}: write food, how many, calories each, like \"Roti, 2, 120\" (no commas inside the food name).")
        }
    }
}

fun buildSpec() = AppSpec(
    title = "Calorie Tracker",
    tagline = "Log meals and see daily calories",
    fields = listOf(
        Field("goal", "Daily calorie goal", default = "2000"),
        Field("breakfast", "Breakfast", FieldType.MULTILINE, "Paratha, 1, 300\nEgg, 2, 78\nTea with milk, 1, 90"),
        Field("lunch", "Lunch", FieldType.MULTILINE, "Roti, 2, 120\nDaal, 1, 230\nSalad, 1, 40"),
        Field("dinner", "Dinner", FieldType.MULTILINE, "Rice, 1, 250\nChicken karahi, 1, 420"),
        Field("snacks", "Snacks", FieldType.MULTILINE, "Apple, 1, 95\nBiscuits, 4, 35"),
    ),
) { v ->
    val goal = Num.parse(v["goal"], "Goal", positive = true, max = 10000.0)
    val meals = listOf("breakfast" to "Breakfast", "lunch" to "Lunch", "dinner" to "Dinner", "snacks" to "Snacks").map { (id, name) -> name to parseFoods(v[id], name) }
    val total = meals.sumOf { (_, f) -> f.sumOf { it.qty * it.kcal } }
    Output(
        items = listOf("Eaten today" to "${Num.fmt(total, 0)} kcal", "Goal" to "${Num.fmt(goal, 0)} kcal",
            if (total <= goal) "Left" to "${Num.fmt(goal - total, 0)} kcal" else "Over" to "${Num.fmt(total - goal, 0)} kcal",
            "Of goal" to Num.pct(total / goal * 100, 0),
            "Biggest item" to (meals.flatMap { (n, f) -> f.map { n to it } }.maxByOrNull { it.second.qty * it.second.kcal }
                ?.takeIf { it.second.kcal > 0 }?.let { (n, f) -> "${f.name} (${n.lowercase()}), ${Num.fmt(f.qty * f.kcal, 0)} kcal" } ?: "Nothing logged")),
        columns = listOf("Meal", "kcal", "Share"),
        rows = meals.map { (n, f) -> val k = f.sumOf { it.qty * it.kcal }; listOf(n, Num.fmt(k, 0), if (total > 0) Num.pct(k / total * 100, 0) else "—") },
        note = "Calories are what you type, from labels or a food table. Home portions vary, so treat the total as a guide. A line with two parts, like \"Lunch, 650\", is one item of that many calories.",
    )
}
