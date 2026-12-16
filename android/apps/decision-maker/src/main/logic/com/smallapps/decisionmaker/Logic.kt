package com.smallapps.decisionmaker

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import kotlin.random.Random

/**
 * Options one per line; "Pizza x3" gives that option three times the chance. The x needs a space before it,
 * so names like "Matrix 4" or "Xbox 360" stay as they are. The same option written twice is merged.
 */
fun parseOptions(text: String?): List<Pair<String, Int>> {
    val out = LinkedHashMap<String, Pair<String, Int>>()
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.forEach { line ->
        val m = Regex("""^(.*?)(?:\s+[xX]|\s*×)\s*(\d+)$""").matchEntire(line)
        val (name, w) = if (m != null && m.groupValues[1].isNotBlank()) {
            val w = m.groupValues[2].toIntOrNull() ?: 0
            if (w !in 1..100) fail("The weight after x must be from 1 to 100 (\"$line\").")
            m.groupValues[1].trim() to w
        } else line to 1
        val old = out[name.lowercase()]
        out[name.lowercase()] = (old?.first ?: name) to (old?.second ?: 0) + w
    }
    if (out.size < 2) fail("Add at least two different options, one per line.")
    if (out.size > 500) fail("Keep the list to 500 options or fewer.")
    return out.values.toList()
}

fun pick(options: List<Pair<String, Int>>, rnd: Random): String {
    var r = rnd.nextInt(options.sumOf { it.second })
    for ((name, w) in options) { if (r < w) return name; r -= w }
    return options.last().first
}

fun buildSpec(rnd: Random = Random.Default) = AppSpec(
    title = "Decision Maker",
    tagline = "Pick from options randomly",
    fields = listOf(
        Field("opts", "Options, one per line", FieldType.MULTILINE, "Biryani\nPizza\nKarahi x2\nBurgers", help = "Add x2 or x3 after an option to make it more likely."),
        Field("n", "How many to pick", FieldType.SELECT, "1", listOf("1", "2", "3", "All, in random order")),
    ),
) { v ->
    val opts = parseOptions(v["opts"])
    val all = v["n"]?.startsWith("All") == true
    val n = if (all) opts.size else Num.parseInt(v["n"], "How many", min = 1, max = 3)
    if (!all && n >= opts.size) fail("Pick fewer than the number of options.")
    val left = opts.toMutableList(); val chosen = mutableListOf<String>()
    repeat(n) { val c = pick(left, rnd); chosen += c; left.removeAll { it.first == c } }
    val total = opts.sumOf { it.second }
    Output(
        items = listOf((if (all) "Random order" else if (n == 1) "The pick" else "The picks") to chosen.joinToString(", "),
            "Options" to "${opts.size}", "Chance of the first pick" to Num.pct(opts.first { it.first == chosen[0] }.second * 100.0 / opts.sumOf { it.second }, 0)),
        columns = listOf("Option", "Chance"), rows = opts.map { listOf(it.first, Num.pct(it.second * 100.0 / total, 0)) },
        note = "Press the button again for a new pick.",
    )
}
