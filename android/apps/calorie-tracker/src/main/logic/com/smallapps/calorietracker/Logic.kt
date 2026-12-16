package com.smallapps.calorietracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

data class Food(val name: String, val qty: Double, val kcal: Double)

/** Lines like "Roti, 2, 120" (food, how many, calories each) or "Lunch, 650" (one item with its calories). */
fun parseFoods(text: String?): List<Food> =
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        when (p.size) {
            2 -> Food(p[0].ifEmpty { "Item ${i + 1}" }, 1.0, Num.parse(p[1], "Calories on line ${i + 1}", min = 0.0, max = 10000.0))
            3 -> Food(p[0].ifEmpty { "Item ${i + 1}" }, Num.parse(p[1], "Amount on line ${i + 1}", positive = true, max = 100.0), Num.parse(p[2], "Calories on line ${i + 1}", min = 0.0, max = 10000.0))
            else -> fail("Line ${i + 1}: write food, how many, calories each, like \"Roti, 2, 120\".")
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
    val meals = listOf("breakfast" to "Breakfast", "lunch" to "Lunch", "dinner" to "Dinner", "snacks" to "Snacks").map { (id, name) -> name to parseFoods(v[id]) }
    val total = meals.sumOf { (_, f) -> f.sumOf { it.qty * it.kcal } }
    Output(
        items = listOf("Eaten today" to "${Num.fmt(total, 0)} kcal", "Goal" to "${Num.fmt(goal, 0)} kcal",
            if (total <= goal) "Left" to "${Num.fmt(goal - total, 0)} kcal" else "Over" to "${Num.fmt(total - goal, 0)} kcal",
            "Of goal" to Num.pct(total / goal * 100, 0)),
        columns = listOf("Meal", "kcal", "Share"),
        rows = meals.map { (n, f) -> val k = f.sumOf { it.qty * it.kcal }; listOf(n, Num.fmt(k, 0), if (total > 0) Num.pct(k / total * 100, 0) else "—") },
        note = "Calories are what you type, from labels or a food table. Home portions vary, so treat the total as a guide.",
    )
}
