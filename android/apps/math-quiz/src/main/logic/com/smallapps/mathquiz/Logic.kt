package com.smallapps.mathquiz

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.util.Locale
import kotlin.random.Random

val OPS = listOf("Addition", "Subtraction", "Multiplication", "Division", "Mixed")
val LEVELS = listOf("Easy", "Medium", "Hard")

data class Q(val a: Int, val op: Char, val b: Int) {
    val answer: Int get() = when (op) { '+' -> a + b; '-' -> a - b; '×' -> a * b; else -> a / b }
    override fun toString() = "$a $op $b"
}

/** Number ranges per level: adding and taking away use [plus]; times and divide use [times]. */
private val PLUS = listOf(1..10, 10..99, 100..999)
private val TIMES = listOf((2..10) to (2..10), (2..12) to (11..25), (11..30) to (11..30))

fun question(op: Char, level: Int, r: Random): Q {
    val p = PLUS[level]; val (x, y) = TIMES[level]
    return when (op) {
        '+' -> Q(p.random(r), '+', p.random(r))
        '-' -> { val a = p.random(r); val b = p.random(r); Q(maxOf(a, b), '-', minOf(a, b)) } // never below zero
        '×' -> Q(x.random(r), '×', y.random(r))
        else -> { val d = x.random(r); val q = y.random(r); Q(d * q, '÷', d) } // always divides exactly
    }
}

/** The same quiz number always gives the same questions, so a quiz can be retaken or shared. No question repeats. */
fun makeQuiz(opName: String, level: Int, count: Int, quizNo: Int): List<Q> {
    val r = Random(quizNo * 97L + OPS.indexOf(opName) * 7L + level)
    val ops = when (opName) { "Addition" -> "+"; "Subtraction" -> "-"; "Multiplication" -> "×"; "Division" -> "÷"; else -> "+-×÷" }
    val out = LinkedHashSet<Q>()
    var tries = 0
    while (out.size < count && tries++ < count * 50) out += question(ops[r.nextInt(ops.length)], level, r)
    return out.toList()
}

/** "12, 7, , 30" keeps places (an empty one is skipped); "12 7 30" also works. */
fun parseAnswers(s: String?, count: Int): List<Long?> {
    val t = s.orEmpty().trim()
    if (t.isEmpty()) return emptyList()
    val parts = if (t.contains(",")) t.split(",").map { it.trim() } else t.split(Regex("""\s+"""))
    if (parts.size > count) fail("There are ${parts.size} answers but only $count questions.")
    return parts.mapIndexed { i, p ->
        if (p.isEmpty()) null else Num.parse(p, "Answer ${i + 1}", min = -1e9, max = 1e9).also { if (it != Math.floor(it)) fail("Answer ${i + 1} should be a whole number.") }.toLong()
    }
}

/** "1:15" or "75" -> seconds. */
fun parseSeconds(s: String): Int {
    val m = Regex("""^(?:(\d{1,3}):)?(\d{1,4})$""").matchEntire(s.trim()) ?: fail("Write the time as minutes:seconds, like 1:15, or just seconds, like 75.")
    val min = m.groupValues[1].takeIf { it.isNotEmpty() }?.toInt() ?: 0
    val sec = m.groupValues[2].toInt()
    if (m.groupValues[1].isNotEmpty() && sec > 59) fail("Seconds should be 0 to 59 after the colon.")
    val total = min * 60 + sec
    if (total !in 1..3600) fail("The time should be between 1 second and 60 minutes.")
    return total
}

fun buildSpec() = AppSpec(
    title = "Math Quiz",
    tagline = "Timed arithmetic practice",
    fields = listOf(
        Field("op", "Practise", FieldType.SELECT, "Mixed", OPS),
        Field("level", "Level", FieldType.SELECT, "Easy", LEVELS,
            help = "Easy: adding 1-10, tables to 10. Medium: two-digit adding, tables to 12 times up to 25. Hard: three-digit adding, 11-30 times 11-30."),
        Field("count", "Questions", default = "10"),
        Field("quiz", "Quiz number (change it for new questions)", default = "1"),
        Field("answers", "Your answers in order, separated by commas", FieldType.TEXT, "", help = "Leave a gap between commas to skip one. Type 1250, not 1,250."),
        Field("time", "Time you took (m:ss) from your phone's stopwatch", FieldType.TEXT, ""),
        Field("target", "Target seconds per question", default = "6"),
    ),
) { v ->
    val opName = v["op"]?.takeIf { it in OPS } ?: "Mixed"
    val level = LEVELS.indexOf(v["level"]).coerceAtLeast(0)
    val count = Num.parseInt(v["count"], "Questions", min = 5, max = 30)
    val quizNo = Num.parseInt(v["quiz"], "Quiz number", min = 1, max = 100000)
    val target = Num.parse(v["target"], "Target seconds", positive = true, max = 600.0)
    val qs = makeQuiz(opName, level, count, quizNo)
    val ans = parseAnswers(v["answers"], qs.size)
    val secs = v["time"]?.takeIf { it.isNotBlank() }?.let { parseSeconds(it) }
    val done = ans.indices.filter { ans[it] != null }
    val right = done.count { ans[it] == qs[it].answer.toLong() }
    val wrong = done.filter { ans[it] != qs[it].answer.toLong() }
    val left = qs.indices.filter { it >= ans.size || ans[it] == null }
    val pct = if (done.isEmpty()) 0.0 else right * 100.0 / done.size
    val each = if (secs != null && done.isNotEmpty()) secs.toDouble() / done.size else null
    Output(
        items = listOf(
            "Score" to if (done.isEmpty()) "Type your answers below the questions" else "$right of ${done.size} right (${Num.fmt(pct, 0)}%)",
            "Not answered" to if (left.isEmpty()) "None" else "${left.size}: " + left.joinToString(", ") { "#${it + 1}" },
            "Time per question" to when {
                secs != null && done.isEmpty() -> "Type your answers to see your speed"
                each == null -> "Add your time to see your speed"
                else -> "${Num.fmtSmart(Num.round(each, 1), 1)} s (${secs!! / 60}:${String.format(Locale.US, "%02d", secs % 60)} for ${done.size} ${if (done.size == 1) "answer" else "answers"})"
            },
            "Speed" to when {
                each == null -> "—"
                each <= target -> "Within your ${Num.fmtSmart(target, 1)} s target"
                else -> "${Num.fmtSmart(Num.round(each - target, 1), 1)} s slower than your target"
            },
            "Verdict" to when {
                done.size < qs.size -> "Finish all ${qs.size} questions"
                pct >= 90 && (each == null || each <= target) -> "Excellent. Try the next level"
                pct >= 90 -> "Accurate. Now work on speed"
                pct >= 70 -> "Good. Practise the ones you missed"
                else -> "Keep practising this level"
            },
            "To practise" to wrong.joinToString("; ") { "#${it + 1} ${qs[it]} = ${qs[it].answer} (you wrote ${ans[it]})" }.ifEmpty { "Nothing yet" },
        ),
        text = qs.mapIndexed { i, q -> "${i + 1}. $q = ?" }.joinToString("\n"),
        columns = listOf("#", "Question", "You", "Answer", ""),
        rows = qs.mapIndexed { i, q ->
            val a = ans.getOrNull(i)
            listOf("${i + 1}", "$q", a?.toString() ?: "", if (a == null) "?" else "${q.answer}", when { a == null -> ""; a == q.answer.toLong() -> "✓"; else -> "✗" })
        },
        note = "Start your phone's stopwatch, answer on paper or in the box, then type the time. Answers show only after you answer.",
    )
}
