package com.smallapps.spellingbee

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.util.Random

data class Word(val word: String, val sentence: String = "", val alsoRight: List<String> = emptyList())

val LISTS = listOf("Easy (Class 1-2)", "Medium (Class 3-5)", "Hard (Class 6-8)", "My own words")

/** Built-in words in British spelling (as taught in Pakistan), each with a sentence to read aloud. */
val BUILT_IN: List<List<Word>> = listOf(
    listOf(
        Word("cat", "The cat is asleep on the mat."), Word("dog", "Our dog barks at night."), Word("sun", "The sun is very hot today."),
        Word("hat", "Put on your hat."), Word("bed", "It is time for bed."), Word("pen", "Write with a blue pen."),
        Word("cup", "Fill the cup with milk."), Word("fish", "The fish swims in the pond."), Word("milk", "I drink milk every morning."),
        Word("book", "Open your book to page five."), Word("tree", "A bird sits in the tree."), Word("ball", "Kick the ball to me."),
        Word("red", "The apple is red."), Word("blue", "The sky is blue."), Word("frog", "The frog can jump far."),
        Word("duck", "A duck says quack."), Word("star", "I can see a bright star."), Word("rain", "The rain made the road wet."),
        Word("cake", "We ate cake on Eid."), Word("ship", "The ship sails on the sea."),
    ),
    listOf(
        Word("apple", "She ate a green apple."), Word("school", "We walk to school."), Word("water", "Drink a glass of water."),
        Word("friend", "Ali is my best friend."), Word("house", "Their house has a red door."), Word("green", "The grass is green."),
        Word("people", "Many people came to the wedding."), Word("because", "I stayed home because it rained."),
        Word("family", "My family eats dinner together."), Word("garden", "Roses grow in the garden."),
        Word("mother", "My mother cooks biryani."), Word("father", "My father drives a rickshaw."),
        Word("flower", "Pick a flower for Ammi."), Word("orange", "An orange is full of juice."), Word("window", "Close the window, please."),
        Word("little", "The kitten is very little."), Word("yellow", "A mango is yellow inside."), Word("animal", "A camel is a desert animal."),
        Word("number", "Seven is my lucky number."), Word("answer", "Write the answer in your copy."),
    ),
    listOf(
        Word("beautiful", "The Badshahi Mosque is beautiful."), Word("necessary", "It is necessary to drink water in summer."),
        Word("February", "February is the shortest month."), Word("Wednesday", "We have a test on Wednesday."),
        Word("environment", "Planting trees helps the environment."), Word("separate", "Keep the red and blue beads separate."),
        Word("government", "The government built a new road."), Word("knowledge", "Reading gives us knowledge."),
        Word("restaurant", "We had dinner at a restaurant."), Word("rhythm", "Clap to the rhythm of the song."),
        Word("believe", "I believe you can win."), Word("calendar", "Mark the date on the calendar."),
        Word("definitely", "I will definitely come tomorrow."), Word("embarrass", "Please do not embarrass your sister."),
        Word("library", "Return the book to the library."), Word("neighbour", "Our neighbour sent us kheer.", listOf("neighbor")),
        Word("receive", "Did you receive my letter?"), Word("tomorrow", "School opens tomorrow."),
        Word("vegetable", "A carrot is a vegetable."), Word("island", "Astola is an island near Pasni."),
    ),
)

private val WORD_CHARS = Regex("^[A-Za-z]+(?:['-][A-Za-z]+)*$")

/** Own words, one per line: "word" or "word | sentence to read aloud". Repeats are kept once. */
fun parseOwnWords(text: String?): List<Word> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add your own words, one per line, like \"giraffe | The giraffe has a long neck.\"")
    if (lines.size > 200) fail("Use 200 words or fewer.")
    val out = lines.mapIndexed { i, line ->
        val w = line.substringBefore('|').trim()
        val s = if ('|' in line) line.substringAfter('|').trim() else ""
        if (w.isEmpty()) fail("Line ${i + 1}: put the word before the |.")
        if (!WORD_CHARS.matches(w)) fail("Line ${i + 1}: \"$w\" should be one word made of letters (a hyphen or apostrophe inside is fine).")
        if (w.length > 30) fail("Line ${i + 1}: \"$w\" is longer than 30 letters.")
        if (s.length > 200) fail("Line ${i + 1}: keep the sentence under 200 characters.")
        Word(w, s)
    }
    return out.distinctBy { it.word.lowercase() }
}

/** The words for this round, in a shuffled order that is the same for the same round number. */
fun pickWords(all: List<Word>, round: Int, count: Int): List<Word> = all.shuffled(Random(round * 104729L + all.size)).take(count)

/** The child's spellings in order, separated by commas, spaces or new lines; ? skips one. */
fun parseSpellings(text: String?, count: Int): List<String?> {
    val parts = text.orEmpty().split(Regex("[,\\s]+")).filter { it.isNotEmpty() }
    if (parts.size > count) fail("There are $count words but ${parts.size} spellings. Type one spelling for each word, in order.")
    val out = parts.mapIndexed { i, p ->
        if (p == "?") null
        else if (!WORD_CHARS.matches(p)) fail("Spelling ${i + 1}: \"$p\" has something that is not a letter. Type letters only, or ? to skip.")
        else p
    }
    return out + List(count - out.size) { null }
}

/** Levenshtein distance: the fewest single-letter changes (add, remove or swap one letter for another). */
fun distance(a: String, b: String): Int {
    var prev = IntArray(b.length + 1) { it }
    for (i in 1..a.length) {
        val cur = IntArray(b.length + 1); cur[0] = i
        for (j in 1..b.length) cur[j] = minOf(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + if (a[i - 1] == b[j - 1]) 0 else 1)
        prev = cur
    }
    return prev[b.length]
}

fun isRight(w: Word, s: String?) = s != null && (w.word.equals(s, true) || w.alsoRight.any { it.equals(s, true) })

/** A gentle hint for a wrong spelling: where it first goes wrong and how far off it is. */
fun hint(word: String, typed: String): String {
    val a = word.lowercase(); val b = typed.lowercase()
    val first = (0 until minOf(a.length, b.length)).firstOrNull { a[it] != b[it] } ?: minOf(a.length, b.length)
    val d = distance(a, b)
    val off = if (d == 1) "1 letter off" else "$d letters off"
    return "$off; first mistake at letter ${first + 1}"
}

fun buildSpec() = AppSpec(
    title = "Spelling Bee",
    tagline = "Hear and spell words",
    fields = listOf(
        Field("list", "Word list", FieldType.SELECT, LISTS[0], LISTS),
        Field("own", "My own words (one per line, word | sentence)", FieldType.MULTILINE, "giraffe | The giraffe has a long neck.\nPakistan | Pakistan has four provinces.\nthirsty | I am thirsty after playing.",
            help = "Used when the list is My own words. The sentence helps the reader use the word."),
        Field("count", "Words in this round", default = "10"),
        Field("round", "Round number (change it for new words)", default = "1"),
        Field("show", "Show the words (for the person reading aloud)", FieldType.CHECK, "false",
            help = "The reader ticks this, reads each word and its sentence aloud, then unticks it before the speller looks."),
        Field("spellings", "Spellings, in order", FieldType.MULTILINE, "", help = "One per line or separated by commas. Type ? to skip a word."),
    ),
) { v ->
    val list = LISTS.indexOf(v["list"]).coerceAtLeast(0)
    val all = if (list == 3) parseOwnWords(v["own"]) else BUILT_IN[list]
    val count = Num.parseInt(v["count"], "Words in this round", min = 1, max = 50)
    val round = Num.parseInt(v["round"], "Round number", min = 1, max = 9999)
    val words = pickWords(all, round, count)
    val typed = parseSpellings(v["spellings"], words.size)
    val show = v["show"] == "true"
    val answered = words.indices.filter { typed[it] != null }
    val right = answered.count { isRight(words[it], typed[it]) }
    val wrong = answered.filter { !isRight(words[it], typed[it]) }
    val next = words.indices.firstOrNull { typed[it] == null }
    Output(
        items = listOf(
            "Score" to "$right of ${words.size}" + if (answered.isEmpty()) "" else " (${Num.pct(right * 100.0 / answered.size, 0)} of those spelt)",
            "Next word" to when {
                next == null -> if (wrong.isEmpty()) "All done and all right. Well done!" else "All done. Practise the words below."
                show -> "Word ${next + 1}: read \"${words[next].word}\"" + (words[next].sentence.takeIf { it.isNotEmpty() }?.let { ", then: $it" } ?: "")
                else -> "Word ${next + 1} of ${words.size}: ask the reader to say it"
            },
            "To practise" to wrong.joinToString(", ") { words[it].word }.ifEmpty { if (answered.isEmpty()) "Nothing yet" else "None" },
        ),
        text = if (show) "For the reader:\n" + words.mapIndexed { i, w -> "${i + 1}. ${w.word}" + if (w.sentence.isEmpty()) "" else " — ${w.sentence}" }.joinToString("\n") else null,
        columns = listOf("#", "Letters", "Spelt", "Result", "Right spelling"),
        rows = words.mapIndexed { i, w ->
            val t = typed[i]
            listOf("${i + 1}", "${w.word.count { it.isLetter() }}", t ?: "", when { t == null -> "—"; isRight(w, t) -> "Right!"; else -> hint(w.word, t) },
                if (t != null || show) w.word else "")
        },
        note = "The phone does not speak the words: a grown-up or friend reads each one aloud, says the sentence, then says the word again. " +
            "Capital letters are not marked. British spellings are used, and neighbor is also accepted for neighbour.",
    )
}
