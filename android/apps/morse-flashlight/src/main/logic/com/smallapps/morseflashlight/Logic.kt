package com.smallapps.morseflashlight

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

/** International Morse code, as in Recommendation ITU-R M.1677-1 (letters, figures and its punctuation marks). */
val MORSE: Map<Char, String> = mapOf(
    'A' to ".-", 'B' to "-...", 'C' to "-.-.", 'D' to "-..", 'E' to ".", 'F' to "..-.", 'G' to "--.", 'H' to "....",
    'I' to "..", 'J' to ".---", 'K' to "-.-", 'L' to ".-..", 'M' to "--", 'N' to "-.", 'O' to "---", 'P' to ".--.",
    'Q' to "--.-", 'R' to ".-.", 'S' to "...", 'T' to "-", 'U' to "..-", 'V' to "...-", 'W' to ".--", 'X' to "-..-",
    'Y' to "-.--", 'Z' to "--..",
    '1' to ".----", '2' to "..---", '3' to "...--", '4' to "....-", '5' to ".....",
    '6' to "-....", '7' to "--...", '8' to "---..", '9' to "----.", '0' to "-----",
    '.' to ".-.-.-", ',' to "--..--", ':' to "---...", '?' to "..--..", '\'' to ".----.", '-' to "-....-",
    '/' to "-..-.", '(' to "-.--.", ')' to "-.--.-", '"' to ".-..-.", '=' to "-...-", '+' to ".-.-.", '@' to ".--.-.",
)

private val FROM_MORSE: Map<String, Char> = MORSE.entries.associate { (k, v) -> v to k }

const val MAX_CHARS = 200

/** Text to words of letters; anything that has no Morse code is refused with its position. */
fun lettersOf(text: String?): List<String> {
    val t = text.orEmpty().trim().uppercase()
    if (t.isEmpty()) fail("Type a message to send.")
    if (t.length > MAX_CHARS) fail("Keep the message to $MAX_CHARS characters (it has ${t.length}).")
    t.forEachIndexed { i, c ->
        if (!c.isWhitespace() && c !in MORSE) fail("\"$c\" (character ${i + 1}) has no Morse code. Use letters, numbers and . , : ? ' - / ( ) \" = + @")
    }
    return t.split(Regex("\\s+"))
}

/** "... --- ..." style code to text: letters split by spaces, words by " / ". Unknown codes are refused. */
fun decode(code: String?): String {
    val t = code.orEmpty().trim()
    if (t.isEmpty()) fail("Type Morse code to read, like \"... --- ...\".")
    if (t.length > MAX_CHARS * 7) fail("That is too long to read at once.")
    val bad = t.firstOrNull { it !in ".-/ " && !it.isWhitespace() }
    if (bad != null) fail("Morse code uses only dots (.), dashes (-), spaces between letters and / between words; \"$bad\" is not one of them.")
    return t.split(Regex("\\s*/\\s*")).filter { it.isNotBlank() }.joinToString(" ") { word ->
        word.trim().split(Regex("\\s+")).joinToString("") { c -> (FROM_MORSE[c] ?: fail("\"$c\" is not a Morse letter.")).toString() }
    }
}

/** The code of words as text: letters split by spaces, words by " / ". */
fun codeOf(words: List<String>) = words.joinToString(" / ") { w -> w.map { MORSE.getValue(it) }.joinToString(" ") }

/** One step of the light: on or off for [ms], while sending letter number [letter] (0-based, spaces not counted). */
data class Step(val on: Boolean, val ms: Long, val letter: Int)

/**
 * The light pattern by ITU timing: dot 1 unit, dash 3 units, 1 unit between the signals of a letter,
 * 3 between letters and 7 between words. The pattern ends with a 7-unit gap, so it can repeat.
 */
fun timeline(words: List<String>, unitMs: Long): List<Step> {
    val out = ArrayList<Step>()
    var letter = 0
    words.forEachIndexed { wi, w ->
        w.forEachIndexed { li, c ->
            val code = MORSE.getValue(c)
            code.forEachIndexed { si, s ->
                out += Step(true, (if (s == '.') 1 else 3) * unitMs, letter)
                val gap = when {
                    si < code.lastIndex -> 1
                    li < w.lastIndex -> 3
                    else -> 7 // end of a word, and the pause before a repeat
                }
                out += Step(false, gap * unitMs, letter)
            }
            letter++
        }
    }
    return out
}

fun totalMs(p: List<Step>) = p.sumOf { it.ms }

data class Position(val index: Int, val on: Boolean, val msLeft: Long)

/** Where a repeating [pattern] is [tMs] after it started: the step, whether the light is on, and ms until the next change. */
fun positionAt(pattern: List<Step>, tMs: Long): Position {
    require(pattern.isNotEmpty() && pattern.all { it.ms > 0 }) { "empty pattern" }
    var t = Math.floorMod(tMs, totalMs(pattern))
    pattern.forEachIndexed { i, s ->
        if (t < s.ms) return Position(i, s.on, s.ms - t)
        t -= s.ms
    }
    return Position(0, pattern[0].on, pattern[0].ms)
}

/** PARIS standard: a word is 50 units, so a unit is 1,200 / WPM milliseconds. */
fun unitMs(wpm: Double): Long = Math.round(1200.0 / wpm)

enum class Mode(val label: String) { TEXT("Text to Morse"), CODE("Morse to text") }

data class Message(val words: List<String>, val unitMs: Long, val repeats: Int)

fun message(v: Map<String, String>): Message {
    val mode = Mode.values().firstOrNull { it.label == v["mode"] } ?: fail("Choose what you are typing.")
    val wpm = Num.parse(v["wpm"], "the speed", 1.0, 25.0)
    val repeats = Num.parseInt(v["repeat"], "the number of times", 1, 50)
    val text = if (mode == Mode.CODE) decode(v["text"]) else v["text"]
    return Message(lettersOf(text), unitMs(wpm), repeats)
}

fun seconds(ms: Long): String = Num.fmtSmart(Num.round(ms / 1000.0, 1)) + " s"

fun buildSpec() = AppSpec(
    title = "Morse Flashlight",
    tagline = "Send Morse with the flash",
    fields = listOf(
        Field("mode", "You are typing", FieldType.SELECT, Mode.TEXT.label, Mode.values().map { it.label }),
        Field("text", "Message", FieldType.TEXT, "Help at camp 3",
            help = "Letters, numbers and . , : ? ' - / ( ) \" = + @. For Morse, put spaces between letters and / between words."),
        Field("wpm", "Speed (words per minute)", default = "6", help = "Flash signals are usually slow: 5 to 8 is easy to read by eye."),
        Field("repeat", "Send it (times)", default = "3"),
    ),
) { v ->
    val m = message(v)
    val p = timeline(m.words, m.unitMs)
    val units = totalMs(p) / m.unitMs - 7 // the message itself, without the pause after it
    val oneMs = units * m.unitMs
    val allMs = m.repeats * oneMs + (m.repeats - 1) * 7 * m.unitMs
    val on = p.filter { it.on }.sumOf { it.ms }
    val letters = m.words.flatMap { it.toList() }
    Output(
        items = listOf(
            "Morse code" to codeOf(m.words),
            "Text" to m.words.joinToString(" "),
            "Dot length (1 unit)" to "${m.unitMs} ms",
            "One send takes" to "${seconds(oneMs)} ($units units)",
            "Sent ${m.repeats} time${if (m.repeats == 1) "" else "s"}, with word gaps between" to seconds(allMs),
            "Light on" to "${Num.fmt(on * 100.0 / oneMs, 0)}% of each send",
        ),
        columns = listOf("Letter", "Morse", "Units"),
        rows = letters.distinct().map { c ->
            val code = MORSE.getValue(c)
            listOf(c.toString(), code.map { if (it == '.') "·" else "−" }.joinToString(" "),
                "${code.sumOf { if (it == '.') 1L else 3L } + code.length - 1}")
        },
        note = "Timing by the ITU standard: dash = 3 dots, 1 dot between signals, 3 between letters, 7 between words; " +
            "speed by the PARIS word (50 units). The flash flashes only while this screen is open. Phones without a flash " +
            "can use the screen as the light. Morse has no lower case: letters are sent as capitals.",
    )
}
