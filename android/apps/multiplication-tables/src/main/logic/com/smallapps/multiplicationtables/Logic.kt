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

/** Questions mixed from tables 2..[maxTable], no question repeated. */
fun mixedQuiz(maxTable: Int, upTo: Int, count: Int, rnd: Random) =
    (2..maxTable).flatMap { a -> (1..upTo).map { b -> a to b } }.shuffled(rnd).take(count).map { (a, b) -> "$a × $b = ?" to "${a * b}" }

fun buildSpec(rnd: Random = Random.Default) = AppSpec(
    title = "Multiplication Tables",
    tagline = "Learn and quiz tables",
    fields = listOf(
        Field("n", "Table of", default = "7"),
        Field("upto", "Up to", FieldType.SELECT, "10", listOf("10", "12", "20")),
        Field("mode", "Show", FieldType.SELECT, "Table", listOf("Table", "Quiz (5 questions)", "Quiz (10 questions)", "Mixed quiz (tables 2 to this one)")),
    ),
) { v ->
    val n = Num.parse(v["n"], "Table", min = -1e6, max = 1e6)
    if (n != Math.floor(n)) fail("Use a whole number.")
    val upTo = Num.parseInt(v["upto"], "Up to", min = 1, max = 20)
    when (val mode = v["mode"]) {
        "Table", null -> Output(columns = listOf("Sum", "Answer"), rows = table(n.toLong(), upTo))
        "Mixed quiz (tables 2 to this one)" -> {
            if (n < 2 || n > 30) fail("For a mixed quiz, choose a table from 2 to 30.")
            val q = mixedQuiz(n.toInt(), upTo, 10, rnd)
            Output(text = q.joinToString("\n") { it.first }, columns = listOf("Question", "Answer"), rows = q.map { listOf(it.first.removeSuffix(" = ?"), it.second) },
                note = "Ten questions from every table from 2 up to ${n.toInt()}. Press again for new ones.")
        }
        else -> {
            val q = quiz(n.toLong(), upTo, if (mode.contains("10")) 10 else 5, rnd)
            Output(text = q.joinToString("\n") { it.first }, columns = listOf("Question", "Answer"), rows = q.map { listOf(it.first.removeSuffix(" = ?"), it.second) },
                note = "Cover the answers and try first. Press again for new questions.")
        }
    }
}
