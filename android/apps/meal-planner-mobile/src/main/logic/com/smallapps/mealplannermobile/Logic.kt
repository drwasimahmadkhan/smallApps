package com.smallapps.mealplannermobile

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.DayOfWeek
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.time.temporal.TemporalAdjusters
import java.util.Locale

val MEALS = listOf("Breakfast", "Lunch", "Dinner")

data class Meal(val day: DayOfWeek, val meal: Int, val dish: String)
data class Need(val name: String, val qty: Double, val unit: String)

fun dayOf(s: String, label: String): DayOfWeek {
    val k = s.trim().lowercase()
    if (k.length >= 3) DayOfWeek.values().firstOrNull { it.name.lowercase().startsWith(k) }?.let { return it }
    fail("$label: \"${s.trim()}\" is not a day. Write Mon, Tue, Wed, Thu, Fri, Sat or Sun.")
}

/** Lines like "Mon, Lunch, Daal chawal". */
fun parsePlan(text: String?): List<Meal> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        val label = "Meal line ${i + 1}"
        if (p.size < 3 || p.drop(2).joinToString(", ").isEmpty()) fail("$label: write day, meal, dish, like \"Mon, Lunch, Daal chawal\".")
        val meal = MEALS.indexOfFirst { it.equals(p[1], true) }.takeIf { it >= 0 } ?: fail("$label: the meal should be Breakfast, Lunch or Dinner.")
        Meal(dayOf(p[0], label), meal, p.drop(2).joinToString(", "))
    }
    out.groupBy { it.day to it.meal }.values.firstOrNull { it.size > 1 }?.let {
        fail("${short(it[0].day)} ${MEALS[it[0].meal].lowercase()} is planned twice: ${it.joinToString(" and ") { m -> m.dish }}.")
    }
    return out
}

fun short(d: DayOfWeek) = d.name.take(1) + d.name.substring(1, 3).lowercase()

/** Lines like "Chicken pulao: chicken 750 g, rice 1 kg, onion 2" - what one cooking of the dish needs. */
fun parseDishes(text: String?): Map<String, List<Need>> {
    val out = LinkedHashMap<String, List<Need>>()
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.forEachIndexed { i, line ->
        val label = "Dish line ${i + 1}"
        val colon = line.indexOf(':')
        if (colon <= 0) fail("$label: write the dish, a colon, then items, like \"Daal chawal: masoor daal 250 g, rice 500 g\".")
        val dish = line.take(colon).trim()
        if (dish.lowercase() in out) fail("$label: $dish is listed twice.")
        out[dish.lowercase()] = line.drop(colon + 1).split(",").map { it.trim() }.filter { it.isNotEmpty() }.map { part ->
            val m = Regex("""^(.+?)\s+(\d+(?:\.\d+)?)\s*([A-Za-z]*)$""").matchEntire(part) ?: fail("$label: \"$part\" should be an item, an amount and a unit, like \"rice 500 g\" or \"onion 2\".")
            Need(m.groupValues[1].lowercase(), Num.parse(m.groupValues[2], "the amount of ${m.groupValues[1]} on dish line ${i + 1}", positive = true, max = 100000.0), m.groupValues[3].lowercase())
        }.ifEmpty { fail("$label: list at least one item for $dish.") }
    }
    return out
}

/** Weights and volumes are added up across g/kg and ml/litre; other units only with the same unit. */
fun shopping(needs: List<Need>): List<Pair<String, String>> {
    fun base(n: Need): Pair<String, Double> = when (n.unit) {
        "kg", "kgs", "kilo" -> "g" to n.qty * 1000; "g", "gm", "gms", "gram", "grams" -> "g" to n.qty
        "l", "litre", "liter", "litres", "liters" -> "ml" to n.qty * 1000; "ml" -> "ml" to n.qty
        else -> n.unit to n.qty
    }
    return needs.groupBy { it.name to base(it).first }.map { (k, list) ->
        val total = list.sumOf { base(it).second }
        val shown = when {
            k.second == "g" && total >= 1000 -> Num.fmtSmart(Num.round(total / 1000, 3)) + " kg"
            k.second == "ml" && total >= 1000 -> Num.fmtSmart(Num.round(total / 1000, 3)) + " litre"
            k.second.isEmpty() -> Num.fmtSmart(Num.round(total, 2))
            else -> Num.fmtSmart(Num.round(total, 2)) + " " + k.second
        }
        k.first to shown
    }.sortedBy { it.first }
}

private val dm = DateTimeFormatter.ofPattern("d MMM", Locale.US)

fun buildSpec() = AppSpec(
    title = "Meal Planner (mobile)",
    tagline = "Weekly meals",
    fields = listOf(
        Field("start", "Week starts on", FieldType.DATE, LocalDate.now().with(TemporalAdjusters.previousOrSame(DayOfWeek.MONDAY)).toString()),
        Field("plan", "Meals: day, meal, dish", FieldType.MULTILINE,
            "Mon, Breakfast, Paratha & omelette\nMon, Lunch, Daal chawal\nMon, Dinner, Chicken karahi\nTue, Breakfast, Paratha & omelette\nTue, Lunch, Leftover karahi\n" +
                "Tue, Dinner, Aloo gosht\nWed, Lunch, Daal chawal\nWed, Dinner, Bhindi & roti\nThu, Dinner, Chicken pulao\nFri, Lunch, Chicken pulao\nFri, Dinner, Daal chawal\n" +
                "Sat, Dinner, Haleem\nSun, Breakfast, Halwa puri",
            help = "Meals are Breakfast, Lunch and Dinner. Leave a slot out if it is not planned yet."),
        Field("dishes", "What each dish needs: dish: item amount unit, ...", FieldType.MULTILINE,
            "Daal chawal: masoor daal 250 g, rice 500 g, onion 1\nChicken karahi: chicken 1 kg, tomato 4, oil 0.5 cup\nAloo gosht: mutton 750 g, potato 4, onion 2\n" +
                "Chicken pulao: chicken 750 g, rice 1 kg, onion 2\nParatha & omelette: egg 4, atta 500 g\nBhindi & roti: bhindi 500 g, atta 500 g, onion 1",
            help = "Amounts for one cooking for your family. Dishes without a line here are left off the shopping list."),
        Field("repeat", "Warn if a dish comes more than (times a week)", default = "2"),
    ),
) { v ->
    val start = Dates.parse(v["start"], "the week start")
    val plan = parsePlan(v["plan"])
    val dishes = parseDishes(v["dishes"])
    val repeat = Num.parseInt(v["repeat"], "Repeat limit", min = 1, max = 21)
    val days = (0L..6L).map { start.plusDays(it) }
    fun slot(d: LocalDate, m: Int) = plan.firstOrNull { it.day == d.dayOfWeek && it.meal == m }?.dish
    val empty = days.flatMap { d -> MEALS.indices.filter { slot(d, it) == null }.map { "${short(d.dayOfWeek)} ${MEALS[it].lowercase()}" } }
    val counts = plan.groupBy { it.dish.lowercase() }.values.map { it[0].dish to it.size }
    val repeats = counts.filter { it.second > repeat }.sortedByDescending { it.second }
    val unknown = counts.filter { it.first.lowercase() !in dishes }.map { it.first }
    val list = shopping(plan.flatMap { dishes[it.dish.lowercase()].orEmpty() })
    Output(
        items = listOf(
            "Week" to "${days.first().format(dm)} to ${days.last().format(dm)} ${days.last().year}",
            "Meals planned" to "${plan.size} of 21",
            "Not planned yet" to if (empty.isEmpty()) "Nothing, the week is full" else "${empty.size}: ${empty.joinToString(", ")}",
            "Dishes repeated more than $repeat times" to repeats.joinToString(", ") { "${it.first} (${it.second} times)" }.ifEmpty { "None" },
            "Not on the shopping list (no items given)" to unknown.joinToString(", ").ifEmpty { "None" },
        ),
        columns = listOf("Day", "Breakfast", "Lunch", "Dinner"),
        rows = days.map { d -> listOf("${short(d.dayOfWeek)} ${d.format(dm)}") + MEALS.indices.map { slot(d, it) ?: "—" } },
        text = "Shopping list for the week\n" + if (list.isEmpty()) "Nothing yet: add what each dish needs." else list.joinToString("\n") { "• ${it.first}: ${it.second}" },
        note = "The shopping list adds up each dish every time it is planned. g and kg, and ml and litres, are added together; other units are added only when they match.",
    )
}
