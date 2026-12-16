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

/** "56, , 63" -> answers by position; an empty place is a question skipped. */
fun parseAnswers(text: String?, count: Int): List<Long?> {
    val t = text.orEmpty().trim()
    if (t.isEmpty()) return emptyList()
    val parts = if (t.contains(",")) t.split(",").map { it.trim() } else t.split(Regex("""\s+"""))
    if (parts.size > count) fail("There are ${parts.size} answers but only $count questions.")
    return parts.mapIndexed { i, a ->
        if (a.isEmpty()) null else Num.parse(a, "Answer ${i + 1}", min = -1e13, max = 1e13).also { if (it != Math.floor(it)) fail("Answer ${i + 1} should be a whole number.") }.toLong()
    }
}

const val MIXED = "Mixed quiz (tables 2 to this one)"

fun buildSpec() = AppSpec(
    title = "Multiplication Tables",
    tagline = "Learn and quiz tables",
    fields = listOf(
        Field("n", "Table of", default = "7"),
        Field("upto", "Up to", FieldType.SELECT, "10", listOf("10", "12", "20")),
        Field("mode", "Show", FieldType.SELECT, "Table", listOf("Table", "Quiz (5 questions)", "Quiz (10 questions)", MIXED)),
        Field("quiz", "Quiz number (change it for new questions)", default = "1"),
        Field("answers", "Your quiz answers in order, separated by commas", FieldType.TEXT, "", help = "Leave a gap between commas to skip one."),
        Field("show", "Show all the answers", FieldType.CHECK, "false"),
    ),
) { v ->
    val n = Num.parse(v["n"], "Table", min = -1e6, max = 1e6)
    if (n != Math.floor(n)) fail("Use a whole number.")
    val upTo = Num.parseInt(v["upto"], "Up to", min = 1, max = 20)
    val mode = v["mode"] ?: "Table"
    if (mode == "Table") Output(columns = listOf("Sum", "Answer"), rows = table(n.toLong(), upTo)) else quizOutput(v, n, upTo, mode)
}

fun quizOutput(v: Map<String, String>, n: Double, upTo: Int, mode: String): Output {
    val quizNo = Num.parseInt(v["quiz"], "Quiz number", min = 1, max = 100000)
    // The same quiz number always gives the same questions, so typing answers does not change them.
    val rnd = Random(quizNo * 1_000_003L + n.toLong() * 31 + upTo * 7 + mode.length)
    val q = if (mode == MIXED) {
        if (n < 2 || n > 30) fail("For a mixed quiz, choose a table from 2 to 30.")
        mixedQuiz(n.toInt(), upTo, 10, rnd)
    } else quiz(n.toLong(), upTo, if (mode.contains("10")) 10 else 5, rnd)
    val ans = parseAnswers(v["answers"], q.size)
    val done = ans.indices.filter { ans[it] != null }
    val right = done.count { ans[it].toString() == q[it].second }
    val wrong = done.filter { ans[it].toString() != q[it].second }
    val show = v["show"] == "true"
    return Output(
        items = listOf(
            "Score" to if (done.isEmpty()) "Type your answers to check them" else "$right of ${done.size} right" + if (done.size < q.size) " (${q.size - done.size} not answered)" else "",
            "To practise" to wrong.joinToString(", ") { q[it].first.replace("= ?", "= ${q[it].second}") }.ifEmpty { if (done.isEmpty()) "—" else "Nothing, well done" },
        ),
        text = q.mapIndexed { i, (s, _) -> "${i + 1}. $s" }.joinToString("\n"),
        columns = listOf("#", "Question", "You", "Answer", ""),
        rows = q.mapIndexed { i, (s, a) ->
            val mine = ans.getOrNull(i)
            listOf("${i + 1}", s.removeSuffix(" = ?"), mine?.toString() ?: "", if (show || mine != null) a else "?", when { mine == null -> ""; mine.toString() == a -> "✓"; else -> "✗" })
        },
        note = if (mode == MIXED) "Ten questions from every table from 2 up to ${n.toInt()}. Change the quiz number for new ones."
            else "Answers appear as you answer each one. Change the quiz number for new questions.",
    )
}
