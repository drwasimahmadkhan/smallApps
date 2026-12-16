package com.smallapps.kidscounting

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.util.Random

data class Q(val prompt: String, val answer: Int)

val GAMES = listOf("Count the objects", "What comes next?", "What comes before?", "Which is bigger?", "Add", "Take away", "Skip counting", "Number words")
val LEVELS = listOf("1 to 10", "1 to 20", "1 to 100")
val DIGITS = listOf("English digits (1 2 3)", "Urdu digits (۱ ۲ ۳)")
val THINGS = listOf("🍎" to "apples", "⭐" to "stars", "🐟" to "fish", "🎈" to "balloons", "🍌" to "bananas", "🚗" to "cars")

private val ONES = listOf("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
    "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen")
private val TENS = listOf("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")

/** English name of 0-100, e.g. 45 -> "forty-five". */
fun numberWord(n: Int): String = when {
    n !in 0..100 -> fail("Number words go from 0 to 100.")
    n == 100 -> "one hundred"
    n < 20 -> ONES[n]
    n % 10 == 0 -> TENS[n / 10]
    else -> TENS[n / 10] + "-" + ONES[n % 10]
}

/** Urdu (Extended Arabic-Indic) digits U+06F0..U+06F9. */
fun urduDigits(s: String) = s.map { if (it in '0'..'9') '۰' + (it - '0') else it }.joinToString("")
fun westernDigits(s: String) = s.map { if (it in '۰'..'۹') '0' + (it - '۰') else if (it in '٠'..'٩') '0' + (it - '٠') else it }.joinToString("")

/** Objects in rows of five so they are easy to count: 7 apples -> "🍎🍎🍎🍎🍎 🍎🍎". */
fun objects(emoji: String, n: Int) = (0 until n).chunked(5).joinToString(" ") { c -> emoji.repeat(c.size) }

fun makeQuestions(game: Int, level: Int, seed: Int, count: Int, urdu: Boolean): List<Q> {
    val max = listOf(10, 20, 100)[level]
    val r = Random(seed * 1009L + game * 31L + level)
    fun d(n: Int) = if (urdu) urduDigits(n.toString()) else n.toString()
    fun pick(lo: Int, hi: Int) = lo + r.nextInt(hi - lo + 1)
    return (0 until count).map {
        when (game) {
            0 -> { val n = pick(1, minOf(max, 20)); val (e, name) = THINGS[r.nextInt(THINGS.size)]; Q("How many $name? ${objects(e, n)}", n) }
            1 -> { val a = pick(0, max - 3); Q("${d(a)}, ${d(a + 1)}, ${d(a + 2)}, ?", a + 3) }
            2 -> { val a = pick(1, max - 1); Q("?, ${d(a)}, ${d(a + 1)}", a - 1) }
            3 -> { val a = pick(1, max); var b = pick(1, max); while (b == a) b = pick(1, max); Q("${d(a)} or ${d(b)}: which is bigger?", maxOf(a, b)) }
            4 -> { val a = pick(1, max - 1); val b = pick(1, max - a)
                if (max <= 10) { val (e, _) = THINGS[r.nextInt(THINGS.size)]; Q("${d(a)} + ${d(b)} = ?   ${objects(e, a)} + ${objects(e, b)}", a + b) } else Q("${d(a)} + ${d(b)} = ?", a + b) }
            5 -> { val a = pick(1, max); val b = pick(0, a)
                if (max <= 10) { val (e, _) = THINGS[r.nextInt(THINGS.size)]; Q("${d(a)} - ${d(b)} = ?   ${objects(e, a)}, take away ${d(b)}", a - b) } else Q("${d(a)} - ${d(b)} = ?", a - b) }
            6 -> { val step = when (max) { 10 -> 2; 20 -> listOf(2, 5)[r.nextInt(2)]; else -> listOf(2, 5, 10)[r.nextInt(3)] }; val start = step * pick(0, maxOf(0, max / step - 3)); Q("Count by ${d(step)}: ${d(start)}, ${d(start + step)}, ${d(start + 2 * step)}, ?", start + 3 * step) }
            else -> { val n = pick(0, max); Q("Write the number: ${numberWord(n)}", n) }
        }
    }
}

/** Answers in order, separated by spaces or commas; ? or - skips one. null = not answered. */
fun parseAnswers(text: String?, count: Int): List<Int?> {
    val parts = westernDigits(text.orEmpty()).split(Regex("[,\\s]+")).filter { it.isNotEmpty() }
    if (parts.size > count) fail("There are only $count questions, but ${parts.size} answers. Put one answer for each question.")
    val out = parts.mapIndexed { i, p ->
        if (p == "?" || p == "-") null
        else {
            if (!Regex("^\\d{1,4}$").matches(p)) fail("Answer ${i + 1}: \"$p\" is not a number. Type numbers like 7, or ? to skip.")
            Num.parseInt(p, "Answer ${i + 1}", min = 0, max = 1000)
        }
    }
    return out + List(count - out.size) { null }
}

fun stars(right: Int, total: Int) = "⭐".repeat(right) + "☆".repeat(total - right)

fun buildSpec() = AppSpec(
    title = "Kids Counting",
    tagline = "Numbers and counting games",
    fields = listOf(
        Field("game", "Game", FieldType.SELECT, GAMES[0], GAMES),
        Field("level", "Numbers", FieldType.SELECT, LEVELS[0], LEVELS),
        Field("round", "Game number (change it for new questions)", default = "1"),
        Field("answers", "Answers, in order (like 7 3 9)", FieldType.TEXT, "", help = "Type ? to skip a question. Urdu digits work too."),
        Field("digits", "Show numbers in", FieldType.SELECT, DIGITS[0], DIGITS),
        Field("reveal", "Show the right answers", FieldType.CHECK, "false"),
    ),
) { v ->
    val game = GAMES.indexOf(v["game"]).coerceAtLeast(0)
    val level = LEVELS.indexOf(v["level"]).coerceAtLeast(0)
    val round = Num.parseInt(v["round"], "Game number", min = 1, max = 9999)
    val urdu = v["digits"] == DIGITS[1]
    val qs = makeQuestions(game, level, round, 5, urdu)
    val ans = parseAnswers(v["answers"], qs.size)
    val reveal = v["reveal"] == "true"
    fun d(n: Int) = if (urdu) urduDigits(n.toString()) else n.toString()
    val right = qs.indices.count { ans[it] == qs[it].answer }
    val done = ans.count { it != null }
    val next = qs.indices.firstOrNull { ans[it] == null }
    Output(
        items = listOf(
            "Score" to "$right of ${qs.size} ${stars(right, qs.size)}",
            "Answered" to "$done of ${qs.size}",
            "Now" to when {
                next != null -> "Question ${next + 1}: ${qs[next].prompt}"
                right == qs.size -> "All right, well done! Change the game number to play again."
                else -> "Fix the ones marked Try again, or tick Show the right answers."
            },
        ),
        columns = listOf("#", "Question", "Your answer", "Result") + if (reveal) listOf("Right answer") else emptyList(),
        rows = qs.mapIndexed { i, q ->
            listOf("${i + 1}", q.prompt, ans[i]?.let { d(it) } ?: "", when (ans[i]) { null -> "—"; q.answer -> "Right!"; else -> "Try again" }) +
                if (reveal) listOf(d(q.answer) + if (game == 7 || level < 2) " (${numberWord(q.answer)})" else "") else emptyList()
        },
        note = "A grown-up can read the question aloud. Count the objects with a finger, one by one. The same game number always gives the same questions.",
    )
}
