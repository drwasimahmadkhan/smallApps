package com.smallapps.flashlightwithsos

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

/** One step of a light pattern: the light on or off for [ms] milliseconds. */
data class Step(val on: Boolean, val ms: Long)

/**
 * SOS in Morse code, sent as one signal (· · · − − − · · ·) with no gaps between the letters, as the
 * distress signal is defined (ITU-R M.1677-1). A dot is 1 unit on, a dash 3 units on, the gap between
 * signals 1 unit off, and the pause before the next SOS a word gap of 7 units: 30 units in all.
 */
fun sosPattern(unitMs: Long): List<Step> {
    val out = ArrayList<Step>()
    val signs = "...---..."
    signs.forEachIndexed { i, c ->
        out += Step(true, if (c == '.') unitMs else 3 * unitMs)
        out += Step(false, if (i == signs.lastIndex) 7 * unitMs else unitMs)
    }
    return out
}

/** A strobe of [perSecond] flashes a second, the light on for [onPercent] % of each flash cycle. */
fun strobePattern(perSecond: Double, onPercent: Double): List<Step> {
    val cycle = Math.round(1000.0 / perSecond)
    val on = Math.round(cycle * onPercent / 100).coerceIn(1L, cycle - 1)
    return listOf(Step(true, on), Step(false, cycle - on))
}

fun totalMs(p: List<Step>) = p.sumOf { it.ms }
fun onMs(p: List<Step>) = p.filter { it.on }.sumOf { it.ms }

data class Position(val index: Int, val on: Boolean, val msLeft: Long)

/** Where a repeating [pattern] is [tMs] after it started: the step, whether the light is on, and ms until the next change. */
fun positionAt(pattern: List<Step>, tMs: Long): Position {
    require(pattern.isNotEmpty() && pattern.all { it.ms > 0 }) { "empty pattern" }
    var t = Math.floorMod(tMs, totalMs(pattern))
    pattern.forEachIndexed { i, s ->
        if (t < s.ms) return Position(i, s.on, s.ms - t)
        t -= s.ms
    }
    return Position(0, pattern[0].on, pattern[0].ms) // not reached
}

/** Morse speed in words per minute by the PARIS standard (50 units a word): 1,200 / unit in ms. */
fun wpm(unitMs: Long) = 1200.0 / unitMs

data class LightSettings(val unitMs: Long, val perSecond: Double, val onPercent: Double)

fun lightSettings(v: Map<String, String>) = LightSettings(
    Num.parseInt(v["unit"], "the Morse unit", 50, 2000).toLong(),
    Num.parse(v["rate"], "the strobe flashes per second", 0.5, 10.0),
    Num.parse(v["duty"], "the light-on share", 10.0, 90.0),
)

fun seconds(ms: Long): String = Num.fmtSmart(Num.round(ms / 1000.0, 2)) + " s"

fun buildSpec() = AppSpec(
    title = "Flashlight with SOS",
    tagline = "Torch with strobe and SOS",
    fields = listOf(
        Field("unit", "Morse unit: length of a dot (ms)", default = "250",
            help = "Slower is easier to read from far away. 250 ms is a calm 4.8 words a minute."),
        Field("rate", "Strobe flashes per second", default = "2", help = "0.5 to 10. Flashing faster than 3 a second can trigger seizures in people with photosensitive epilepsy."),
        Field("duty", "Strobe light-on share (%)", default = "50"),
        Field("minutes", "Signal for (minutes)", default = "10", help = "To plan how many SOS signals and how much light-on time that gives."),
    ),
) { v ->
    val s = lightSettings(v)
    val minutes = Num.parse(v["minutes"], "the signalling time", positive = true, max = 600.0)
    val sos = sosPattern(s.unitMs)
    val strobe = strobePattern(s.perSecond, s.onPercent)
    val cycle = totalMs(sos)
    val share = onMs(sos).toDouble() / cycle
    val count = Math.floor(minutes * 60_000 / cycle).toLong()
    if (count < 1) fail("One SOS takes ${seconds(cycle)}. Signal for longer, or use a shorter Morse unit.")
    val signs = "...---..."
    Output(
        items = listOf(
            "One SOS, with the pause before the next" to "${seconds(cycle)} (30 units)",
            "SOS signals in ${Num.fmtSmart(minutes)} min" to "$count",
            "Light on during SOS" to "${Num.fmt(share * 100, 0)}% of the time",
            "Morse speed" to "${Num.fmt(wpm(s.unitMs), 1)} words a minute (PARIS standard)",
            "Strobe" to "${Num.fmtSmart(s.perSecond)} a second: ${strobe[0].ms} ms on, ${strobe[1].ms} ms off",
        ),
        columns = listOf("Signal", "Letter", "Light on", "Then off"),
        rows = signs.mapIndexed { i, c ->
            listOf(if (c == '.') "dot ·" else "dash −", if (i < 3 || i > 5) "S" else "O", "${sos[2 * i].ms} ms", "${sos[2 * i + 1].ms} ms")
        },
        note = "Timing as in international Morse code: dash = 3 dots, 1 dot between signals, 7 dots before the SOS repeats. " +
            "Three of anything (flashes, whistles) is also understood as a call for help. The light runs only while this screen is open, " +
            "and a phone flash left on drains the battery and can get hot. Phones without a flash can use the screen as a light instead.",
    )
}
