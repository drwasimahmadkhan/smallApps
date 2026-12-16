package com.smallapps.decisionmaker

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import kotlin.random.Random

/** Options one per line; "Pizza x3" gives that option three times the chance. */
fun parseOptions(text: String?): List<Pair<String, Int>> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.map { line ->
        val m = Regex("""^(.*?)\s*[x×]\s*(\d+)$""").matchEntire(line)
        if (m != null && m.groupValues[1].isNotBlank()) m.groupValues[1] to m.groupValues[2].toInt().coerceIn(1, 100) else line to 1
    }
    if (out.size < 2) fail("Add at least two options, one per line.")
    return out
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
        Field("n", "How many to pick", FieldType.SELECT, "1", listOf("1", "2", "3")),
    ),
) { v ->
    val opts = parseOptions(v["opts"])
    val n = Num.parseInt(v["n"], "How many", min = 1, max = 3)
    if (n >= opts.size) fail("Pick fewer than the number of options.")
    val left = opts.toMutableList(); val chosen = mutableListOf<String>()
    repeat(n) { val c = pick(left, rnd); chosen += c; left.removeAll { it.first == c } }
    val total = opts.sumOf { it.second }
    Output(
        items = listOf((if (n == 1) "The pick" else "The picks") to chosen.joinToString(", ")),
        columns = listOf("Option", "Chance"), rows = opts.map { listOf(it.first, Num.pct(it.second * 100.0 / total, 0)) },
        note = "Press the button again for a new pick.",
    )
}
