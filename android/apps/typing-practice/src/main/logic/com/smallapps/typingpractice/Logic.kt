package com.smallapps.typingpractice

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

val DRILLS = listOf(
    "Short words" to "the and for you are was can see out day get has him his how man new now old our two way who boy did let put say she too use",
    "Pangram" to "The quick brown fox jumps over the lazy dog.",
    "Sentences" to "Please call me when you reach home. The meeting starts at ten in the morning, so do not be late.",
    "Numbers" to "Order 4417 costs Rs 2,350 and arrives on 18 December at 3:30 pm.",
    "Email and symbols" to "Send the file to ali.khan@example.com by 5 pm (before Friday) and copy #accounts.",
    "Roman Urdu" to "Main thori dair mein pohanch raha hoon. Khana tayyar rakhna aur chai bhi bana lena.",
    "My own text" to "",
)

/** Levenshtein distance: the fewest single-letter inserts, deletes or changes that turn a into b. */
fun <T> distance(a: List<T>, b: List<T>): Int {
    var prev = IntArray(b.size + 1) { it }
    for (i in 1..a.size) {
        val cur = IntArray(b.size + 1); cur[0] = i
        for (j in 1..b.size) cur[j] = minOf(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + if (a[i - 1] == b[j - 1]) 0 else 1)
        prev = cur
    }
    return prev[b.size]
}

fun charErrors(target: String, typed: String) = distance(target.toList(), typed.toList())

/** Lines up the words of the drill and what was typed, and returns the pairs that differ ("" = missing or extra). */
fun wordMistakes(target: String, typed: String): List<Pair<String, String>> {
    val a = target.split(Regex("\\s+")).filter { it.isNotEmpty() }
    val b = typed.split(Regex("\\s+")).filter { it.isNotEmpty() }
    val d = Array(a.size + 1) { i -> IntArray(b.size + 1) { j -> if (i == 0) j else if (j == 0) i else 0 } }
    for (i in 1..a.size) for (j in 1..b.size) d[i][j] = minOf(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + if (a[i - 1] == b[j - 1]) 0 else 1)
    val out = ArrayList<Pair<String, String>>()
    var i = a.size; var j = b.size
    while (i > 0 || j > 0) {
        when {
            i > 0 && j > 0 && d[i][j] == d[i - 1][j - 1] + (if (a[i - 1] == b[j - 1]) 0 else 1) -> { if (a[i - 1] != b[j - 1]) out.add(a[i - 1] to b[j - 1]); i--; j-- }
            i > 0 && d[i][j] == d[i - 1][j] + 1 -> { out.add(a[i - 1] to ""); i-- }
            else -> { out.add("" to b[j - 1]); j-- }
        }
    }
    return out.reversed()
}

fun buildSpec() = AppSpec(
    title = "Typing Practice",
    tagline = "Typing drills on phone",
    fields = listOf(
        Field("drill", "Drill", FieldType.SELECT, DRILLS[1].first, DRILLS.map { it.first }),
        Field("own", "My own text (for the My own text drill)", FieldType.MULTILINE, ""),
        Field("typed", "Type the drill here", FieldType.MULTILINE, "", help = "The drill text is shown in the result below. Type it exactly, with capitals and punctuation."),
        Field("seconds", "Seconds it took (from your phone's stopwatch)", FieldType.TEXT, "", help = "Leave empty to check accuracy only."),
    ),
) { v ->
    val name = v["drill"] ?: DRILLS[1].first
    val target = (DRILLS.firstOrNull { it.first == name }?.second ?: DRILLS[1].second).ifEmpty {
        v["own"].orEmpty().trim().replace(Regex("\\s+"), " ").ifEmpty { fail("Write or paste your own practice text in the My own text box first.") }
    }
    if (target.length > 2000) fail("Keep your own text to 2,000 characters or fewer.")
    val typed = v["typed"].orEmpty().trim().replace(Regex("\\s+"), " ")
    if (typed.length > 4000) fail("What you typed is much longer than the drill. Clear the box and start again.")
    val secsText = v["seconds"].orEmpty().trim()
    if (secsText.contains(',')) fail("Write the seconds without commas, like 45 or 12.5.")
    val secs = if (secsText.isEmpty()) null else Num.parse(secsText, "Seconds", min = 1.0, max = 3600.0)
    if (typed.isEmpty()) {
        Output(
            items = listOf("Ready" to "Type the drill below in the box above", "Drill" to "$name, ${target.length} characters, ${target.split(" ").size} words",
                "Tip" to "Start your stopwatch, type, stop it, then enter the seconds"),
            text = target,
        )
    } else {
        val errors = charErrors(target, typed)
        val accuracy = maxOf(0.0, 100.0 * (1 - errors.toDouble() / maxOf(target.length, typed.length)))
        val words = wordMistakes(target, typed)
        val minutes = secs?.let { it / 60 }
        val gross = minutes?.let { typed.length / 5.0 / it }
        val net = minutes?.let { maxOf(0.0, gross!! - errors / it) }
        Output(
            items = listOf(
                "Speed" to (net?.let { "${Num.fmt(it, 1)} words a minute (after mistakes)" } ?: "Not timed"),
                "Accuracy" to "${Num.fmt(accuracy, 1)}%",
                "Mistakes" to "$errors letters (missing, extra or wrong)",
                "Raw speed" to (gross?.let { "${Num.fmt(it, 1)} words a minute" } ?: "Not timed"),
                "Words to practise" to words.filter { it.first.isNotEmpty() }.joinToString(", ") { it.first }.ifEmpty { if (words.isEmpty()) "None, perfect!" else "None (only extra words)" },
            ),
            text = target,
            columns = listOf("Drill word", "You typed"),
            rows = words.map { (a, b) -> listOf(a.ifEmpty { "(nothing)" }, b.ifEmpty { "(missed)" }) },
            note = "A word is 5 characters, including spaces. Speed after mistakes = raw speed minus mistakes per minute. Spaces are compared as single spaces. This app cannot time you itself.",
        )
    }
}
