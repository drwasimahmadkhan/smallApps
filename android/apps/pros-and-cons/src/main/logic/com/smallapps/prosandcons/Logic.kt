package com.smallapps.prosandcons

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

/**
 * Lines like "Higher salary 3" (or "+3" for a pro, "-2" for a con). No number means weight 1.
 * A minus weight in the pros list (or a plus in the cons) is refused rather than silently flipped.
 */
fun parseItems(text: String?, sign: Int): List<Pair<String, Int>> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.size > 100) fail("Keep each list to 100 points or fewer.")
    return lines.map { line ->
        val m = Regex("""^(.*?)\s+([+-]?)(\d+)$""").matchEntire(line)
        if (m != null && m.groupValues[1].isNotBlank()) {
            val w = m.groupValues[3].toIntOrNull()?.takeIf { it in 1..5 } ?: fail("Weights go from 1 to 5 (\"$line\").")
            val s = m.groupValues[2]
            if ((s == "-" && sign > 0) || (s == "+" && sign < 0)) fail("\"$line\" has a ${if (s == "-") "minus" else "plus"} weight. Move it to the ${if (sign > 0) "cons" else "pros"} list, or drop the sign.")
            m.groupValues[1].trim() to w * sign
        } else line to sign
    }
}

fun buildSpec() = AppSpec(
    title = "Pros and Cons",
    tagline = "Score a decision",
    fields = listOf(
        Field("q", "Decision", FieldType.TEXT, "Take the new job?"),
        Field("pros", "Pros, one per line (weight 1-5 at the end)", FieldType.MULTILINE, "Higher salary 4\nBetter learning 3\nNew city 1"),
        Field("cons", "Cons, one per line (weight 1-5 at the end)", FieldType.MULTILINE, "Longer commute 2\nLeave good team 3"),
    ),
) { v ->
    val pros = parseItems(v["pros"], 1); val cons = parseItems(v["cons"], -1)
    if (pros.isEmpty() && cons.isEmpty()) fail("Add at least one pro or con.")
    val p = pros.sumOf { it.second }; val c = -cons.sumOf { it.second }
    val verdict = when {
        p == c -> "Even. Sleep on it, or add what is missing."
        p >= c * 2 -> "Strong yes"
        p > c -> "Leaning yes"
        c >= p * 2 -> "Strong no"
        else -> "Leaning no"
    }
    fun top(list: List<Pair<String, Int>>) = list.maxOfOrNull { Math.abs(it.second) }?.let { w -> list.filter { Math.abs(it.second) == w }.joinToString(", ") { it.first } + " ($w)" } ?: "None listed"
    Output(
        items = listOf("Verdict" to verdict, "Pros score" to "$p", "Cons score" to "$c", "Pros share of all weight" to Num.pct(p * 100.0 / (p + c), 0),
            "Biggest reason for" to top(pros), "Biggest reason against" to top(cons)),
        columns = listOf("Point", "Weight"), rows = (pros + cons).sortedByDescending { Math.abs(it.second) }.map { listOf(it.first, (if (it.second > 0) "+" else "") + it.second) },
        note = v["q"].orEmpty().trim().let { if (it.isBlank()) "" else "Decision: $it. " } + "Strong means one side weighs at least twice the other.",
    )
}
