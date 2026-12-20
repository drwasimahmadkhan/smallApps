package com.smallapps.quizmakermobile

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

data class Question(val text: String, val options: List<Pair<Char, String>>, val answer: Char) {
    fun option(c: Char) = options.first { it.first == c }.second
}

private val Q_LINE = Regex("""^[Qq]\s*\d*\s*[:.)]\s*(.+)$""")
private val OPT_LINE = Regex("""^([A-Ha-h])\s*[).:]\s*(.+)$""")

/** "Q: question" lines, each followed by options "a) ...", "b) ..."; put * after the right option. */
fun parseQuiz(text: String?): List<Question> {
    val out = mutableListOf<Question>()
    var q: String? = null
    var opts = mutableListOf<Pair<Char, String>>()
    var right: Char? = null
    fun close() {
        val t = q ?: return
        val n = out.size + 1
        if (opts.size < 2) fail("Question $n (\"${t.take(40)}\") needs at least 2 options, like \"a) Karachi\".")
        val r = right ?: fail("Question $n (\"${t.take(40)}\"): put * after the right option, like \"b) Islamabad *\".")
        out += Question(t, opts, r)
    }
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.forEachIndexed { i, line ->
        val qm = Q_LINE.matchEntire(line)
        val om = OPT_LINE.matchEntire(line)
        when {
            qm != null -> { close(); q = qm.groupValues[1].trim(); opts = mutableListOf(); right = null }
            om != null -> {
                if (q == null) fail("Line ${i + 1}: start with a question line, like \"Q: What is the capital of Pakistan?\".")
                val letter = om.groupValues[1].lowercase()[0]
                if (opts.any { it.first == letter }) fail("Question ${out.size + 1}: option $letter) is written twice.")
                var body = om.groupValues[2].trim()
                if (body.endsWith("*")) {
                    if (right != null) fail("Question ${out.size + 1}: only one option can be marked right with *.")
                    right = letter; body = body.dropLast(1).trim()
                }
                if (body.isEmpty()) fail("Question ${out.size + 1}: option $letter) is empty.")
                opts += letter to body
            }
            else -> fail("Line ${i + 1}: start questions with \"Q:\" and options with a), b), c) ... (\"${line.take(40)}\").")
        }
    }
    close()
    if (out.isEmpty()) fail("Write at least one question, like \"Q: What is 2 + 2?\" then options \"a) 3\" and \"b) 4 *\".")
    if (out.size > 200) fail("Keep the quiz to 200 questions or fewer.")
    return out
}

/** "1b 2a 3c", "b a c" or "1-b, 2-a": one letter per question, in order or numbered. Missing answers stay null. */
fun parseAnswers(text: String?, quiz: List<Question>): List<Char?> {
    val tokens = text.orEmpty().split(Regex("""[\s,;]+""")).filter { it.isNotEmpty() }
    val got = arrayOfNulls<Char>(quiz.size)
    val numbered = tokens.any { it[0].isDigit() }
    tokens.forEachIndexed { i, tok ->
        val (idx, letter) = if (numbered) {
            val m = Regex("""^(\d{1,3})\s*[-.:)]?\s*([A-Za-z])$""").matchEntire(tok) ?: fail("Answer \"$tok\": write a number and a letter, like 1b.")
            m.groupValues[1].toInt() - 1 to m.groupValues[2].lowercase()[0]
        } else {
            if (tok.length != 1 || !tok[0].isLetter()) fail("Answer \"$tok\": write one letter per question, like \"b a c\".")
            i to tok.lowercase()[0]
        }
        if (idx !in quiz.indices) fail("Answer \"$tok\": the quiz has only ${quiz.size} questions.")
        if (got[idx] != null) fail("Question ${idx + 1} is answered twice.")
        if (quiz[idx].options.none { it.first == letter }) fail("Answer \"$tok\": question ${idx + 1} has no option $letter).")
        got[idx] = letter
    }
    return got.toList()
}

fun buildSpec() = AppSpec(
    title = "Quiz Maker (mobile)",
    tagline = "Make quizzes and share",
    fields = listOf(
        Field("title", "Quiz title", FieldType.TEXT, "General Knowledge Quiz"),
        Field("quiz", "Questions: \"Q:\" then options a), b) ...; put * after the right one", FieldType.MULTILINE,
            "Q: What is the capital of Pakistan?\na) Karachi\nb) Islamabad *\nc) Lahore\nd) Peshawar\n" +
                "Q: Who wrote the national anthem of Pakistan?\na) Allama Iqbal\nb) Faiz Ahmed Faiz\nc) Hafeez Jalandhari *\n" +
                "Q: How many provinces does Pakistan have?\na) Four *\nb) Five\nc) Six\n" +
                "Q: Which is the highest mountain in Pakistan?\na) Nanga Parbat\nb) K2 *\nc) Tirich Mir\n" +
                "Q: Water boils at 100 °C at sea level.\na) True *\nb) False"),
        Field("mode", "Show", FieldType.SELECT, "Quiz to share", listOf("Quiz to share", "Answer key", "Check answers")),
        Field("answers", "Answers to check (like 1b 2a 3c)", FieldType.TEXT, "1b 2a 3a 4b 5a"),
        Field("pass", "Pass mark (%)", default = "50"),
    ),
) { v ->
    val quiz = parseQuiz(v["quiz"])
    val title = v["title"].orEmpty().trim().ifEmpty { "Quiz" }
    val pass = Num.parse(v["pass"], "Pass mark", min = 0.0, max = 100.0)
    val n = quiz.size
    val basics = listOf("Questions" to "$n", "Total marks" to "$n (1 per question)")
    when (v["mode"]) {
        "Answer key" -> Output(
            items = basics + ("Answers in short" to quiz.mapIndexed { i, q -> "${i + 1}${q.answer}" }.joinToString(" ")),
            text = "$title: answer key\n\n" + quiz.mapIndexed { i, q -> "${i + 1}. ${q.answer}) ${q.option(q.answer)}" }.joinToString("\n"),
        )
        "Check answers" -> {
            val got = parseAnswers(v["answers"], quiz)
            val right = quiz.indices.count { got[it] == quiz[it].answer }
            val pctScore = right * 100.0 / n
            val wrong = quiz.indices.filter { got[it] != null && got[it] != quiz[it].answer }.map { "Q${it + 1}" }
            val skipped = quiz.indices.filter { got[it] == null }.map { "Q${it + 1}" }
            Output(
                items = listOf(
                    "Score" to "$right / $n",
                    "Percentage" to Num.fmtSmart(Num.round(pctScore, 1)) + "%",
                    "Result" to if (pctScore + 1e-9 >= pass) "Pass (pass mark ${Num.fmtSmart(pass)}%)" else "Not passed yet (pass mark ${Num.fmtSmart(pass)}%)",
                    "Wrong" to wrong.joinToString(", ").ifEmpty { "None" },
                    "Not answered" to skipped.joinToString(", ").ifEmpty { "None" },
                ),
                columns = listOf("Q", "Your answer", "Right answer", "Mark"),
                rows = quiz.mapIndexed { i, q ->
                    listOf("${i + 1}", got[i]?.let { "$it) ${q.option(it)}" } ?: "—", "${q.answer}) ${q.option(q.answer)}", if (got[i] == q.answer) "1" else "0")
                },
            )
        }
        else -> Output(
            items = basics + ("How to answer" to "Reply with the letters, like ${(1..minOf(3, n)).joinToString(" ") { "${it}a" }}"),
            text = "$title\n$n ${if (n == 1) "question" else "questions"}. Reply with your answers like 1a 2b.\n\n" +
                quiz.mapIndexed { i, q -> "${i + 1}. ${q.text}\n" + q.options.joinToString("\n") { "   ${it.first}) ${it.second}" } }.joinToString("\n\n"),
            note = "Tap Copy result and paste it into WhatsApp or a message to share. The right answers are not shown in this view.",
        )
    }
}
