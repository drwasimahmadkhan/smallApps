package com.smallapps.multiplicationtables

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import kotlin.random.Random

fun table(n: Long, upTo: Int) = (1..upTo).map { listOf("$n × $it", "${n * it}") }

/** A quiz of unique questions for that table, with answers shown below. */
fun quiz(n: Long, upTo: Int, count: Int, rnd: Random) = (1..upTo).shuffled(rnd).take(count).map { "$n × $it = ?" to "${n * it}" }

fun buildSpec(rnd: Random = Random.Default) = AppSpec(
    title = "Multiplication Tables",
    tagline = "Learn and quiz tables",
    fields = listOf(
        Field("n", "Table of", default = "7"),
        Field("upto", "Up to", FieldType.SELECT, "10", listOf("10", "12", "20")),
        Field("mode", "Show", FieldType.SELECT, "Table", listOf("Table", "Quiz (5 questions)", "Quiz (10 questions)")),
    ),
) { v ->
    val n = Num.parse(v["n"], "Table", min = -1e6, max = 1e6)
    if (n != Math.floor(n)) fail("Use a whole number.")
    val upTo = Num.parseInt(v["upto"], "Up to", min = 1, max = 20)
    when (val mode = v["mode"]) {
        "Table", null -> Output(columns = listOf("Sum", "Answer"), rows = table(n.toLong(), upTo))
        else -> {
            val q = quiz(n.toLong(), upTo, if (mode.contains("10")) 10 else 5, rnd)
            Output(text = q.joinToString("\n") { it.first }, columns = listOf("Question", "Answer"), rows = q.map { listOf(it.first.removeSuffix(" = ?"), it.second) },
                note = "Cover the answers and try first. Press again for new questions.")
        }
    }
}
