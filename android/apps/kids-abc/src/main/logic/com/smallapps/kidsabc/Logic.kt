package com.smallapps.kidsabc

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.util.Random

/** One letter: its English name as said in Pakistan (British "zed"), its usual first sound, and a picture word. */
data class Letter(val upper: Char, val name: String, val sound: String, val word: String, val picture: String) {
    val lower: Char get() = upper.lowercaseChar()
}

val LETTERS = listOf(
    Letter('A', "ay", "/a/ as in apple", "Apple", "🍎"),
    Letter('B', "bee", "/b/ as in ball", "Ball", "⚽"),
    Letter('C', "see", "/k/ as in cat (also /s/ as in city)", "Cat", "🐱"),
    Letter('D', "dee", "/d/ as in dog", "Dog", "🐶"),
    Letter('E', "ee", "/e/ as in egg", "Egg", "🥚"),
    Letter('F', "ef", "/f/ as in fish", "Fish", "🐟"),
    Letter('G', "jee", "/g/ as in goat (also /j/ as in giraffe)", "Goat", "🐐"),
    Letter('H', "aych", "/h/ as in hat", "Hat", "🎩"),
    Letter('I', "eye", "/i/ as in insect", "Insect", "🐞"),
    Letter('J', "jay", "/j/ as in juice", "Juice", "🧃"),
    Letter('K', "kay", "/k/ as in kite", "Kite", "🪁"),
    Letter('L', "el", "/l/ as in lion", "Lion", "🦁"),
    Letter('M', "em", "/m/ as in mango", "Mango", "🥭"),
    Letter('N', "en", "/n/ as in nose", "Nose", "👃"),
    Letter('O', "oh", "/o/ as in octopus", "Octopus", "🐙"),
    Letter('P', "pee", "/p/ as in parrot", "Parrot", "🦜"),
    Letter('Q', "kyoo", "/kw/ as in queen (q nearly always has u after it)", "Queen", "👑"),
    Letter('R', "ar", "/r/ as in rabbit", "Rabbit", "🐇"),
    Letter('S', "ess", "/s/ as in sun", "Sun", "☀️"),
    Letter('T', "tee", "/t/ as in tiger", "Tiger", "🐯"),
    Letter('U', "yoo", "/u/ as in umbrella", "Umbrella", "☂️"),
    Letter('V', "vee", "/v/ as in van", "Van", "🚐"),
    Letter('W', "double-yoo", "/w/ as in watch", "Watch", "⌚"),
    Letter('X', "eks", "/ks/ as at the end of box", "Box", "📦"),
    Letter('Y', "wye", "/y/ as in yo-yo", "Yo-yo", "🪀"),
    Letter('Z', "zed", "/z/ as in zebra (\"zee\" in American English)", "Zebra", "🦓"),
)

val VOWELS = setOf('A', 'E', 'I', 'O', 'U')

val GAMES = listOf("Learn the letters", "Which letter does it start with?", "What comes next?", "What comes before?", "Capital and small letters")

data class Q(val prompt: String, val answer: Char, val exactCase: Boolean = false)

/** "a", " B " -> the capital letter; anything else is refused. */
fun letterOf(s: String?, label: String): Char {
    val t = s.orEmpty().trim()
    if (t.length != 1 || t[0].uppercaseChar() !in 'A'..'Z') fail("$label should be one letter from A to Z.")
    return t[0].uppercaseChar()
}

/** The same round number always gives the same five questions; letters do not repeat within a round where possible. */
fun makeQuestions(game: Int, from: Char, to: Char, round: Int, count: Int = 5): List<Q> {
    val range = LETTERS.filter { it.upper in from..to }
    val r = Random(round * 7919L + game * 131L + from.code * 17L + to.code)
    fun picks(pool: List<Letter>): List<Letter> {
        val out = ArrayList<Letter>()
        while (out.size < count) out += pool.shuffled(r).take(count - out.size)
        return out
    }
    return when (game) {
        1 -> {
            // X's picture word (box) does not start with X, so X is left out of this game.
            val pool = range.filter { it.upper != 'X' }
            if (pool.isEmpty()) fail("Pick letters other than just X for this game: no picture word starts with X.")
            picks(pool).map { Q("${it.picture} ${it.word} starts with which letter?", it.upper) }
        }
        2 -> {
            if (range.size < 3) fail("Pick at least 3 letters (like A to C) for this game.")
            picks(range.dropLast(2)).map { val i = LETTERS.indexOf(it); Q("${it.upper}, ${LETTERS[i + 1].upper}, ?", LETTERS[i + 2].upper) }
        }
        3 -> {
            if (range.size < 3) fail("Pick at least 3 letters (like A to C) for this game.")
            picks(range.drop(2)).map { val i = LETTERS.indexOf(it); Q("?, ${LETTERS[i - 1].upper}, ${it.upper}", LETTERS[i - 2].upper) }
        }
        4 -> picks(range).mapIndexed { k, l ->
            if (k % 2 == 0) Q("Small letter for ${l.upper}?", l.lower, exactCase = true)
            else Q("Capital letter for ${l.lower}?", l.upper, exactCase = true)
        }
        else -> emptyList()
    }
}

/** Answers in order, separated by spaces or commas; ? or - skips one. Case is kept for the capital/small game. */
fun parseAnswers(text: String?, count: Int): List<Char?> {
    val parts = text.orEmpty().split(Regex("[,\\s]+")).filter { it.isNotEmpty() }
    if (parts.size > count) fail("There are only $count questions, but ${parts.size} answers. Put one letter for each question.")
    val out = parts.mapIndexed { i, p ->
        if (p == "?" || p == "-") null
        else if (p.length != 1 || p[0].uppercaseChar() !in 'A'..'Z') fail("Answer ${i + 1}: \"$p\" is not a letter. Type one letter, like b, or ? to skip.")
        else p[0]
    }
    return out + List(count - out.size) { null }
}

fun isRight(q: Q, a: Char?): Boolean = a != null && if (q.exactCase) a == q.answer else a.uppercaseChar() == q.answer.uppercaseChar()

fun stars(right: Int, total: Int) = "⭐".repeat(right) + "☆".repeat(total - right)

fun buildSpec() = AppSpec(
    title = "Kids ABC",
    tagline = "Alphabet with sounds",
    fields = listOf(
        Field("game", "Game", FieldType.SELECT, GAMES[0], GAMES),
        Field("from", "From letter", FieldType.TEXT, "A"),
        Field("to", "To letter", FieldType.TEXT, "Z", help = "Start small, like A to E, and add letters as your child learns them."),
        Field("round", "Round number (change it for new questions)", default = "1"),
        Field("answers", "Answers, in order (like b d k)", FieldType.TEXT, "", help = "One letter for each question. Type ? to skip one."),
        Field("reveal", "Show the right answers", FieldType.CHECK, "false"),
    ),
) { v ->
    val game = GAMES.indexOf(v["game"]).coerceAtLeast(0)
    val from = letterOf(v["from"], "From letter")
    val to = letterOf(v["to"], "To letter")
    if (to < from) fail("To letter should come after From letter (like A to Z), not before it.")
    val range = LETTERS.filter { it.upper in from..to }
    val table = range.map { listOf("${it.upper} ${it.lower}", it.name, it.sound, "${it.picture} ${it.word}") }
    val note = "The phone does not speak: a grown-up says each letter's name and sound aloud while the child points. " +
        "Sounds are the usual first sound in simple phonics; letter names are the British ones taught in Pakistan."
    if (game == 0) {
        val vowels = range.filter { it.upper in VOWELS }
        return@AppSpec Output(
            items = listOf(
                "Letters" to "$from to $to (${range.size} ${if (range.size == 1) "letter" else "letters"})",
                "Vowels here" to vowels.joinToString(", ") { it.upper.toString() }.ifEmpty { "None" },
                "Say it" to range.first().let { "${it.upper}: name \"${it.name}\", sound ${it.sound.substringBefore(" (")}" },
            ),
            columns = listOf("Letter", "Name", "Sound", "Word"),
            rows = table,
            note = note,
        )
    }
    val round = Num.parseInt(v["round"], "Round number", min = 1, max = 9999)
    val qs = makeQuestions(game, from, to, round)
    val ans = parseAnswers(v["answers"], qs.size)
    val reveal = v["reveal"] == "true"
    val right = qs.indices.count { isRight(qs[it], ans[it]) }
    val next = qs.indices.firstOrNull { ans[it] == null }
    Output(
        items = listOf(
            "Score" to "$right of ${qs.size} ${stars(right, qs.size)}",
            "Answered" to "${ans.count { it != null }} of ${qs.size}",
            "Now" to when {
                next != null -> "Question ${next + 1}: ${qs[next].prompt}"
                right == qs.size -> "All right, well done! Change the round number to play again."
                else -> "Fix the ones marked Try again, or tick Show the right answers."
            },
        ),
        columns = listOf("#", "Question", "Your answer", "Result") + if (reveal) listOf("Right answer") else emptyList(),
        rows = qs.mapIndexed { i, q ->
            listOf("${i + 1}", q.prompt, ans[i]?.toString() ?: "", when { ans[i] == null -> "—"; isRight(q, ans[i]) -> "Right!"; else -> "Try again" }) +
                if (reveal) listOf(q.answer.toString()) else emptyList()
        },
        note = note + (if (game == 4) " In this game a capital letter is not right where a small one is asked for." else "") +
            (if (game == 1) " X is left out: its picture word, box, ends with x." else ""),
    )
}
