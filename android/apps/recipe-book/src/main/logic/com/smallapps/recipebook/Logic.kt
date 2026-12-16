package com.smallapps.recipebook

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import kotlin.math.abs
import kotlin.math.floor

data class Ingredient(val qty: Double?, val unit: String, val name: String)
data class Recipe(val name: String, val serves: Int, val ingredients: List<Ingredient>, val steps: List<String>)

val UNITS = setOf("g", "gm", "gram", "grams", "kg", "ml", "l", "litre", "litres", "liter", "liters", "tsp", "tbsp", "cup", "cups", "glass", "glasses",
    "pinch", "pinches", "piece", "pieces", "pc", "pcs", "clove", "cloves", "bunch", "bunches", "packet", "packets", "pack", "can", "cans", "tin", "tins",
    "pao", "handful", "dozen", "slice", "slices", "stick", "sticks", "inch")

private val number = Regex("""^\d+(\.\d+)?$""")
private val fraction = Regex("""^(\d+)/(\d+)$""")

/** "1/2", "1 1/2", "0.5" or "2" at the start of [words]; returns the amount and how many words it used. */
fun amount(words: List<String>, label: String): Pair<Double, Int> {
    fun one(w: String): Double? = when {
        number.matches(w) -> w.toDouble()
        fraction.matches(w) -> fraction.matchEntire(w)!!.groupValues.let { g ->
            if (g[2].toInt() == 0) fail("$label: a fraction cannot have 0 at the bottom.")
            g[1].toDouble() / g[2].toDouble()
        }
        else -> null
    }
    val first = one(words[0]) ?: fail("$label: \"${words[0]}\" is not an amount. Write it like 2, 1/2, 1 1/2 or 0.5.")
    val second = words.getOrNull(1)?.takeIf { number.matches(words[0]) && fraction.matches(it) }?.let { one(it) }
    val total = first + (second ?: 0.0)
    if (total <= 0 || total > 100000) fail("$label: the amount must be more than 0 and at most 100,000.")
    return total to if (second != null) 2 else 1
}

/**
 * A recipe starts with a title line "# Chicken Karahi, serves 4". Then ingredient lines like "1 1/2 tsp salt" or "fresh coriander"
 * (no amount = to taste), and step lines starting with "-".
 */
fun parseRecipes(text: String?): List<Recipe> {
    val out = mutableListOf<Recipe>()
    var name: String? = null; var serves = 0
    var ing = mutableListOf<Ingredient>(); var steps = mutableListOf<String>()
    fun close() {
        name?.let { n ->
            if (ing.isEmpty()) fail("$n has no ingredients. Add them under its title line.")
            if (out.any { it.name.equals(n, true) }) fail("There are two recipes called $n.")
            out += Recipe(n, serves, ing, steps)
        }
    }
    text.orEmpty().lines().map { it.trim() }.forEachIndexed { i, line ->
        val label = "Line ${i + 1}"
        when {
            line.isEmpty() -> {}
            line.startsWith("#") -> {
                close()
                val m = Regex("""^#\s*(.+?)\s*,\s*(?:serves|makes|for)\s+(\d+)\s*(?:people|persons|pieces)?$""", RegexOption.IGNORE_CASE).matchEntire(line)
                    ?: fail("$label: write the title like \"# Chicken Karahi, serves 4\".")
                name = m.groupValues[1]; serves = Num.parseInt(m.groupValues[2], "Serves on line ${i + 1}", min = 1, max = 100)
                ing = mutableListOf(); steps = mutableListOf()
            }
            name == null -> fail("$label: start each recipe with a title line like \"# Chicken Karahi, serves 4\".")
            line.startsWith("-") -> line.drop(1).trim().takeIf { it.isNotEmpty() }?.let { steps += it }
            // Numbered steps ("1. Heat the oil" or "2) Add rice") are steps too, not ingredients.
            Regex("""^\d{1,2}[.)]\s+\S.*""").matches(line) -> steps += line.replaceFirst(Regex("""^\d{1,2}[.)]\s+"""), "")
            line[0].isDigit() -> {
                val w = line.split(Regex("\\s+"))
                val (q, used) = amount(w, label)
                val rest = w.drop(used)
                val unit = rest.firstOrNull()?.takeIf { it.lowercase() in UNITS } ?: ""
                val ingName = rest.drop(if (unit.isEmpty()) 0 else 1).joinToString(" ")
                if (ingName.isEmpty()) fail("$label: say what the ingredient is, like \"2 cups rice\".")
                ing += Ingredient(q, unit, ingName)
            }
            else -> ing += Ingredient(null, "", line)
        }
    }
    close()
    if (out.isEmpty()) fail("Add a recipe: a title line like \"# Kheer, serves 6\", then its ingredients and steps.")
    return out
}

/** 2.25 -> "2 1/4", 0.75 -> "3/4", 9.0 -> "9", 0.17 -> "0.17": the way cooks read measures. */
fun pretty(q: Double): String {
    val whole = floor(q + 0.02)
    val frac = q - whole
    if (abs(frac) < 0.02) return Num.fmtSmart(whole)
    val f = listOf(0.125 to "1/8", 0.25 to "1/4", 1.0 / 3 to "1/3", 0.5 to "1/2", 2.0 / 3 to "2/3", 0.75 to "3/4").firstOrNull { abs(it.first - frac) < 0.02 }
        ?: return Num.fmtSmart(Num.round(q, 2))
    return if (whole == 0.0) f.second else "${Num.fmtSmart(whole)} ${f.second}"
}

fun buildSpec() = AppSpec(
    title = "Recipe Book",
    tagline = "Save recipes with ingredients",
    fields = listOf(
        Field("recipes", "Recipes", FieldType.MULTILINE,
            "# Chicken Karahi, serves 4\n1 kg chicken\n4 tomatoes\n1/2 cup oil\n1 tbsp ginger garlic paste\n1 1/2 tsp salt\n6 green chillies\n1 tsp black pepper\nfresh coriander\n" +
                "- Heat the oil, add the chicken and fry till it changes colour.\n- Add tomatoes, salt and ginger garlic paste; cover and cook for 15 minutes.\n" +
                "- Add pepper and green chillies and cook on high heat till the oil separates.\n- Garnish with coriander.\n\n" +
                "# Kheer, serves 6\n1 litre milk\n1/4 cup rice\n1/2 cup sugar\n4 green cardamoms\n2 tbsp almonds\n- Soak the rice for an hour.\n" +
                "- Boil the milk, add the rice and cook on low heat for 45 minutes, stirring often.\n- Add sugar and cardamom, cook 10 minutes more and top with almonds.\n\n" +
                "# Aloo Paratha, makes 6\n3 cups atta\n4 boiled potatoes\n1 tsp salt\n1 tsp red chilli\n1 onion\n6 tbsp ghee\n" +
                "- Knead the atta into a soft dough and rest it for 20 minutes.\n- Mash the potatoes with salt, chilli and chopped onion.\n- Fill, roll and cook on a hot tawa with ghee.",
            help = "Start each recipe with \"# Name, serves 4\". Ingredients one per line like \"1 1/2 tsp salt\"; steps start with \"-\" or a number like \"1.\"."),
        Field("open", "Recipe to open (name or part of it)", FieldType.TEXT, "karahi", help = "Leave blank to list all recipes."),
        Field("servings", "Cook for (people or pieces)", default = "6"),
        Field("have", "Find recipes that use (comma list)", FieldType.TEXT, "", help = "Like: chicken, tomato"),
    ),
) { v ->
    val recipes = parseRecipes(v["recipes"])
    val q = v["open"]?.trim().orEmpty()
    val want = Num.parseInt(v["servings"], "Cook for", min = 1, max = 500)
    val have = v["have"].orEmpty().split(",").map { it.trim().lowercase() }.filter { it.isNotEmpty() }
    val found = recipes.filter { r -> have.all { h -> r.ingredients.any { it.name.lowercase().contains(h) } } }.map { it.name }
    val haveItem = "Recipes that use ${have.joinToString(", ")}" to (found.joinToString(", ").ifEmpty { "None" })
    if (q.isEmpty()) {
        return@AppSpec Output(
            items = listOfNotNull("Recipes saved" to "${recipes.size}", "Showing" to "All recipes. Type a name above to open one.", haveItem.takeIf { have.isNotEmpty() }),
            columns = listOf("Recipe", "Serves", "Ingredients", "Steps"),
            rows = recipes.sortedBy { it.name.lowercase() }.map { listOf(it.name, "${it.serves}", "${it.ingredients.size}", "${it.steps.size}") },
        )
    }
    val matches = recipes.filter { it.name.equals(q, true) }.ifEmpty { recipes.filter { it.name.contains(q, true) } }
    val r = matches.firstOrNull() ?: fail("No recipe matches \"$q\". Saved: ${recipes.joinToString(", ") { it.name }}.")
    val f = want.toDouble() / r.serves
    Output(
        items = listOfNotNull(
            "Recipes saved" to "${recipes.size}",
            "Showing" to "${r.name} for $want" + (if (want == r.serves) " (as written)" else " (written for ${r.serves}, amounts × ${Num.fmtSmart(Num.round(f, 2))})") +
                if (matches.size > 1) "; also matches: ${matches.drop(1).joinToString(", ") { it.name }}" else "",
            "Ingredients" to "${r.ingredients.size}, ${r.ingredients.count { it.qty == null }} to taste",
            haveItem.takeIf { have.isNotEmpty() },
        ),
        columns = listOf("Amount", "Unit", "Ingredient"),
        rows = r.ingredients.map { listOf(it.qty?.let { a -> pretty(a * f) } ?: "to taste", it.unit, it.name) },
        text = if (r.steps.isEmpty()) "No steps written yet." else r.steps.mapIndexed { i, st -> "${i + 1}. $st" }.joinToString("\n"),
        note = "Amounts are scaled in proportion. Spices, salt and cooking times do not always scale exactly, so taste as you go.",
    )
}
