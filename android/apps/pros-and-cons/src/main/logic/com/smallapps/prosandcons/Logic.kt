package com.smallapps.prosandcons

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

/** Lines like "Higher salary +3" or "Longer commute -2". No number means weight 1. */
fun parseItems(text: String?, sign: Int): List<Pair<String, Int>> = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.map { line ->
    val m = Regex("""^(.*?)\s+[+-]?(\d+)$""").matchEntire(line)
    if (m != null && m.groupValues[1].isNotBlank()) {
        val w = m.groupValues[2].toInt(); if (w !in 1..5) fail("Weights go from 1 to 5 (\"$line\")."); m.groupValues[1] to w * sign
    } else line to sign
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
    Output(
        items = listOf("Verdict" to verdict, "Pros score" to "$p", "Cons score" to "$c", "Pros share of all weight" to Num.pct(p * 100.0 / (p + c), 0)),
        columns = listOf("Point", "Weight"), rows = (pros + cons).sortedByDescending { Math.abs(it.second) }.map { listOf(it.first, (if (it.second > 0) "+" else "") + it.second) },
        note = v["q"].orEmpty().ifBlank { "" }.let { if (it.isBlank()) "" else "Decision: $it" },
    )
}
