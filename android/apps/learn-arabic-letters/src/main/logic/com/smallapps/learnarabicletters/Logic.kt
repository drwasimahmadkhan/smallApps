package com.smallapps.learnarabicletters

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.util.Random

/**
 * One letter of the Arabic alphabet in the usual hija'i order (… ن ه و ي).
 * [roman] is the sound in simple romanisation, [sun] marks the 14 sun letters (al- blends into them),
 * [joins] is false for the six letters that never join the letter after them, [heavy] marks the seven
 * full-mouth letters of tajweed (خ ص ض غ ط ق ظ), and [names] are the spellings accepted in the quiz
 * (Arabic names and the Urdu names used in Pakistan), already normalised by [normName].
 */
data class Letter(
    val ch: Char, val arabicName: String, val name: String, val roman: String, val sound: String,
    val sun: Boolean, val joins: Boolean = true, val heavy: Boolean = false, val urduTip: String = "", val names: List<String>,
)

val LETTERS = listOf(
    Letter('ا', "ألف", "alif", "ā", "No sound of its own: it carries a long ā (as in father) or a hamza", false, joins = false, names = listOf("alif", "alef")),
    Letter('ب', "باء", "bāʾ", "b", "b as in ball", false, names = listOf("ba", "be")),
    Letter('ت', "تاء", "tāʾ", "t", "t with the tongue behind the top teeth, as in Urdu ت", true, names = listOf("ta", "te")),
    Letter('ث', "ثاء", "thāʾ", "th", "th as in think", true, urduTip = "Not s: put the tip of the tongue between the teeth.", names = listOf("tha", "sa", "se")),
    Letter('ج', "جيم", "jīm", "j", "j as in jam", false, names = listOf("jim")),
    Letter('ح', "حاء", "ḥāʾ", "ḥ", "A strong breathy h from the middle of the throat; no English sound", false, urduTip = "Not the light h of ه: tighten the throat.", names = listOf("ha", "barihe", "badihe")),
    Letter('خ', "خاء", "khāʾ", "kh", "kh as in Urdu خ, like ch in Scottish loch", false, heavy = true, names = listOf("kha", "khe")),
    Letter('د', "دال", "dāl", "d", "d with the tongue behind the top teeth, as in Urdu د", true, joins = false, names = listOf("dal")),
    Letter('ذ', "ذال", "dhāl", "dh", "th as in this", true, joins = false, urduTip = "Not z: put the tip of the tongue between the teeth.", names = listOf("dhal", "thal", "zal")),
    Letter('ر', "راء", "rāʾ", "r", "A tapped or rolled r", true, joins = false, names = listOf("ra", "re")),
    Letter('ز', "زاي", "zāy", "z", "z as in zoo", true, joins = false, names = listOf("zay", "zai", "zain", "ze")),
    Letter('س', "سين", "sīn", "s", "s as in sun", true, names = listOf("sin")),
    Letter('ش', "شين", "shīn", "sh", "sh as in ship", true, names = listOf("shin")),
    Letter('ص', "صاد", "ṣād", "ṣ", "A heavy s, said with the back of the tongue raised", true, heavy = true, urduTip = "Fuller than س: the mouth sounds hollow.", names = listOf("sad", "swad", "suad")),
    Letter('ض', "ضاد", "ḍād", "ḍ", "A heavy d", true, heavy = true, urduTip = "Not z: in Arabic it is a heavy d sound.", names = listOf("dad", "dwad", "duad", "zwad")),
    Letter('ط', "طاء", "ṭāʾ", "ṭ", "A heavy t", true, heavy = true, urduTip = "Fuller than ت: the mouth sounds hollow.", names = listOf("ta", "toe", "to", "tua")),
    Letter('ظ', "ظاء", "ẓāʾ", "ẓ", "A heavy th as in this", true, heavy = true, urduTip = "Not z: a heavy th with the tongue between the teeth.", names = listOf("za", "dha", "zoe", "zua")),
    Letter('ع', "عين", "ʿayn", "ʿ", "A squeezed sound from the middle of the throat; no English sound", false, urduTip = "Do not drop it: squeeze the throat, as at the start of عين.", names = listOf("ayn", "ain", "aen")),
    Letter('غ', "غين", "ghayn", "gh", "gh as in Urdu غ, like a gargle", false, heavy = true, names = listOf("ghayn", "ghain")),
    Letter('ف', "فاء", "fāʾ", "f", "f as in fish", false, names = listOf("fa", "fe")),
    Letter('ق', "قاف", "qāf", "q", "A deep k from the back of the throat", false, heavy = true, urduTip = "Not k: start it further back, near the throat.", names = listOf("qaf")),
    Letter('ك', "كاف", "kāf", "k", "k as in kite", false, names = listOf("kaf")),
    Letter('ل', "لام", "lām", "l", "l as in lamp", true, names = listOf("lam")),
    Letter('م', "ميم", "mīm", "m", "m as in moon", false, names = listOf("mim")),
    Letter('ن', "نون", "nūn", "n", "n as in nest", true, names = listOf("nun")),
    Letter('ه', "هاء", "hāʾ", "h", "A light h as in hat", false, names = listOf("ha", "he", "chotihe", "golhe")),
    Letter('و', "واو", "wāw", "w", "w as in water; also a long ū as in food", false, joins = false, names = listOf("waw", "wao", "wau", "wow")),
    Letter('ي', "ياء", "yāʾ", "y", "y as in yes; also a long ī as in see", false, names = listOf("ya", "ye")),
)

const val TATWEEL = 'ـ'
const val FATHA = 'َ'
const val KASRA = 'ِ'
const val DAMMA = 'ُ'

/** Alone, at the start, in the middle and at the end of a word. A letter that does not join takes its end shape in the middle. */
fun forms(l: Letter): List<String> {
    val c = l.ch.toString()
    return if (l.joins) listOf(c, "$c$TATWEEL", "$TATWEEL$c$TATWEEL", "$TATWEEL$c") else listOf(c, c, "$TATWEEL$c", "$TATWEEL$c")
}

/** The letter with the three short vowels: بَ ba, بِ bi, بُ bu. Alif takes them on a hamza (أَ إِ أُ). */
fun withVowels(l: Letter): String =
    if (l.ch == 'ا') "أ$FATHA a  إ$KASRA i  أ$DAMMA u"
    else "${l.ch}$FATHA ${l.roman}a  ${l.ch}$KASRA ${l.roman}i  ${l.ch}$DAMMA ${l.roman}u"

/** Lower case, letters only, ee -> i and oo -> u, doubled letters once: "Jeem" -> "jim", "Qaaf" -> "qaf". */
fun normName(s: String): String =
    s.lowercase().filter { it in 'a'..'z' }.replace("ee", "i").replace("oo", "u").replace(Regex("(.)\\1+"), "$1")

/** Urdu-keyboard and hamza forms read as the plain Arabic letter: ک -> ك, ہ/ھ -> ه, ی/ى -> ي, أ/إ/آ -> ا. */
fun plainLetter(c: Char): Char = when (c) { 'ک' -> 'ك'; 'ہ', 'ھ', 'ۃ' -> 'ه'; 'ی', 'ى', 'ے' -> 'ي'; 'أ', 'إ', 'آ' -> 'ا'; else -> c }

val GROUPS = listOf("All 28 letters", "Sun letters (14)", "Moon letters (14)", "Letters that do not join (6)", "Full-mouth heavy letters (7)", "Hard for Urdu speakers")
val GAMES = listOf("Learn the letters", "Name the letter", "Sun or moon letter?", "Does it join the next letter?")

fun inGroup(l: Letter, g: Int) = when (g) { 1 -> l.sun; 2 -> !l.sun; 3 -> !l.joins; 4 -> l.heavy; 5 -> l.urduTip.isNotEmpty(); else -> true }

data class Q(val prompt: String, val letter: Letter, val shown: String = "")

fun makeQuestions(game: Int, pool: List<Letter>, round: Int, count: Int = 5): List<Q> {
    val r = Random(round * 6151L + game * 389L + pool.size)
    val picked = ArrayList<Letter>()
    while (picked.size < count) picked += pool.shuffled(r).take(count - picked.size)
    return picked.map { l ->
        when (game) {
            1 -> { val k = r.nextInt(4); val f = forms(l)[k]; Q("Which letter is $f (${listOf("alone", "at the start", "in the middle", "at the end")[k]})?", l, f) }
            2 -> Q("${l.ch}: sun or moon letter?", l)
            else -> Q("${l.ch}: does it join the letter after it?", l)
        }
    }
}

/** True, false, or null when the answer is not one the game understands (the caller refuses it). */
fun check(game: Int, q: Q, a: String): Boolean? = when (game) {
    1 -> {
        val t = a.trim()
        if (t.length == 1 && t[0] in '؀'..'ۿ') plainLetter(t[0]) == q.letter.ch
        else if (t.any { it.isLetter() } && t.all { it in 'a'..'z' || it in 'A'..'Z' || it == '-' || it == '\'' || it == 'ʿ' || it == 'ʾ' }) normName(t) in q.letter.names
        else null
    }
    2 -> when (a.trim().lowercase()) { "s", "sun" -> q.letter.sun; "m", "moon" -> !q.letter.sun; else -> null }
    else -> when (a.trim().lowercase()) { "y", "yes" -> q.letter.joins; "n", "no" -> !q.letter.joins; else -> null }
}

fun parseAnswers(text: String?, count: Int): List<String?> {
    val parts = text.orEmpty().split(Regex("[,،\\s]+")).filter { it.isNotEmpty() }
    if (parts.size > count) fail("There are only $count questions, but ${parts.size} answers. Put one answer for each question.")
    return parts.map { if (it == "?") null else it } + List(count - parts.size) { null }
}

fun buildSpec() = AppSpec(
    title = "Learn Arabic Letters",
    tagline = "Letters with sounds",
    fields = listOf(
        Field("game", "Mode", FieldType.SELECT, GAMES[0], GAMES),
        Field("group", "Letters", FieldType.SELECT, GROUPS[0], GROUPS),
        Field("from", "From letter number (1 = ا)", default = "1"),
        Field("to", "To letter number (28 = ي)", default = "28"),
        Field("round", "Quiz round (change it for new questions)", default = "1"),
        Field("answers", "Quiz answers, in order", FieldType.TEXT, "",
            help = "Name the letter: its name (ba, jim, ayn; Urdu names like se or zal work too) or the letter itself. Sun or moon: s or m. Joins: y or n. ? skips."),
        Field("reveal", "Show the right answers", FieldType.CHECK, "false"),
    ),
) { v ->
    val game = GAMES.indexOf(v["game"]).coerceAtLeast(0)
    val group = GROUPS.indexOf(v["group"]).coerceAtLeast(0)
    val from = Num.parseInt(v["from"], "From letter number", min = 1, max = 28)
    val to = Num.parseInt(v["to"], "To letter number", min = 1, max = 28)
    if (to < from) fail("To letter number should be the same as or after From letter number.")
    val pool = LETTERS.subList(from - 1, to).filter { inGroup(it, group) }
    if (pool.isEmpty()) fail("None of letters $from to $to are in the group \"${GROUPS[group]}\". Widen the letter numbers.")
    val note = "Sounds follow Modern Standard Arabic and Qur'an recitation, written in simple romanisation; the phone does not play audio, so listen to a teacher or qari for each sound. " +
        "Order is the usual hija'i order (… ن ه و ي); many Noorani Qaida books in Pakistan put و before ه and list hamza (ء, a catch in the throat as in uh-oh) separately. " +
        "Sun letters make the l of al- silent: الشَّمْس ash-shams; moon letters keep it: القَمَر al-qamar."
    if (game == 0) {
        return@AppSpec Output(
            items = listOf(
                "Letters shown" to "${pool.size}: " + pool.joinToString(" ") { it.ch.toString() },
                "Sun / moon" to "${pool.count { it.sun }} sun, ${pool.count { !it.sun }} moon",
                "Do not join the next letter" to pool.filter { !it.joins }.joinToString(" ") { it.ch.toString() }.ifEmpty { "None here" },
                "Tips for Urdu speakers" to pool.filter { it.urduTip.isNotEmpty() }.joinToString("; ") { "${it.ch} ${it.urduTip}" }.ifEmpty { "None here" },
            ),
            columns = listOf("#", "Letter", "Name", "Sound", "Alone · start · middle · end", "With vowels", "Group"),
            rows = pool.map { l ->
                listOf("${LETTERS.indexOf(l) + 1}", l.ch.toString(), "${l.arabicName} ${l.name}", "${l.roman}: ${l.sound}", forms(l).joinToString("  "),
                    withVowels(l), (if (l.sun) "Sun" else "Moon") + (if (!l.joins) ", does not join" else "") + (if (l.heavy) ", heavy" else ""))
            },
            note = note,
        )
    }
    val round = Num.parseInt(v["round"], "Quiz round", min = 1, max = 9999)
    val qs = makeQuestions(game, pool, round)
    val raw = parseAnswers(v["answers"], qs.size)
    val marks = qs.mapIndexed { i, q ->
        raw[i]?.let { a -> check(game, q, a) ?: fail("Answer ${i + 1}: \"$a\" is not understood. " + when (game) { 1 -> "Type the letter's name, like jim, or the letter itself."; 2 -> "Type s for sun or m for moon."; else -> "Type y for yes or n for no." }) }
    }
    val right = marks.count { it == true }
    val next = qs.indices.firstOrNull { raw[it] == null }
    fun answerOf(q: Q) = when (game) { 1 -> "${q.letter.ch} ${q.letter.name}"; 2 -> if (q.letter.sun) "Sun" else "Moon"; else -> if (q.letter.joins) "Yes" else "No" }
    Output(
        items = listOf(
            "Score" to "$right of ${qs.size} " + "⭐".repeat(right) + "☆".repeat(qs.size - right),
            "Answered" to "${marks.count { it != null }} of ${qs.size}",
            "Now" to when {
                next != null -> "Question ${next + 1}: ${qs[next].prompt}"
                right == qs.size -> "All right, well done! Change the quiz round to play again."
                else -> "Fix the ones marked Try again, or tick Show the right answers."
            },
        ),
        columns = listOf("#", "Question", "Your answer", "Result") + if (v["reveal"] == "true") listOf("Right answer") else emptyList(),
        rows = qs.mapIndexed { i, q ->
            listOf("${i + 1}", q.prompt, raw[i] ?: "", when (marks[i]) { null -> "—"; true -> "Right!"; else -> "Try again" }) +
                if (v["reveal"] == "true") listOf(answerOf(q)) else emptyList()
        },
        note = note + if (game == 1) " Plain spellings shared by two letters (ha for ح and ه, ta for ت and ط) count for both; type the letter itself to be exact." else "",
    )
}
