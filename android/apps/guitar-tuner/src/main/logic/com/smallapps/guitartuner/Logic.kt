package com.smallapps.guitartuner

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import kotlin.math.abs
import kotlin.math.ceil
import kotlin.math.ln
import kotlin.math.pow
import kotlin.math.roundToInt
import kotlin.math.sqrt

// ----- Notes in equal temperament (MIDI numbers: A4 = 69, middle C = C4 = 60) -----

private val NAMES = listOf("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")

fun log2(x: Double) = ln(x) / ln(2.0)

/** Frequency of MIDI note [midi] when A4 is [a4] Hz: a4 × 2^((midi − 69) / 12). */
fun freqOf(midi: Int, a4: Double = 440.0) = a4 * 2.0.pow((midi - 69) / 12.0)

/** "E2", "C#4": the octave number changes at C, as in scientific pitch notation. */
fun noteName(midi: Int) = NAMES[Math.floorMod(midi, 12)] + (Math.floorDiv(midi, 12) - 1)

/** How far [f] is from [ref] in cents (100 cents = one semitone); positive = sharp (too high). */
fun cents(f: Double, ref: Double) = 1200 * log2(f / ref)

/** The nearest note to [f] and how many cents [f] is off it. */
fun nearestNote(f: Double, a4: Double = 440.0): Pair<Int, Double> {
    val midi = (69 + 12 * log2(f / a4)).roundToInt()
    return midi to cents(f, freqOf(midi, a4))
}

/** Tunings: open strings as MIDI numbers, in the order they lie from the top string down (string N to string 1). */
enum class Tuning(val label: String, val strings: List<Int>) {
    STANDARD("Guitar standard (E A D G B E)", listOf(40, 45, 50, 55, 59, 64)),
    DROP_D("Guitar drop D (D A D G B E)", listOf(38, 45, 50, 55, 59, 64)),
    HALF_DOWN("Guitar half step down (Eb Ab Db Gb Bb Eb)", listOf(39, 44, 49, 54, 58, 63)),
    FULL_DOWN("Guitar whole step down (D G C F A D)", listOf(38, 43, 48, 53, 57, 62)),
    OPEN_G("Guitar open G (D G D G B D)", listOf(38, 43, 50, 55, 59, 62)),
    OPEN_D("Guitar open D (D A D F# A D)", listOf(38, 45, 50, 54, 57, 62)),
    DADGAD("Guitar DADGAD", listOf(38, 45, 50, 55, 57, 62)),
    UKULELE("Ukulele standard (G C E A)", listOf(67, 60, 64, 69)),
    BASS("Bass 4-string (E A D G)", listOf(28, 33, 38, 43)),
}

data class StringPick(val number: Int, val midi: Int, val hz: Double, val cents: Double)

/** The open string (numbered 1 = the highest-sounding, last in the list) closest to [f], in cents. */
fun nearestString(f: Double, strings: List<Int>, a4: Double): StringPick =
    strings.mapIndexed { i, m -> StringPick(strings.size - i, m, freqOf(m, a4), cents(f, freqOf(m, a4))) }
        .minByOrNull { abs(it.cents) }!!

/** What to do with the tuning peg for a string [c] cents off (within ±5 cents the ear hears it as in tune). */
fun advice(c: Double): String = when {
    abs(c) <= 5 -> "In tune"
    c < 0 -> (if (c >= -20) "Tighten a little" else "Tighten") + " to raise the pitch"
    else -> (if (c <= 20) "Loosen a little" else "Loosen") + " to lower the pitch"
}

// ----- Pitch detection (YIN, de Cheveigné & Kawahara 2002) -----

/**
 * The fundamental frequency of [x] (sampled at [rate] Hz) between [minHz] and [maxHz], or null when there
 * is no clear pitch. YIN: difference function, cumulative-mean normalised difference, the first dip under
 * [threshold] (then its bottom), and a parabola through the dip for a fraction of a sample.
 */
fun detectPitch(x: DoubleArray, rate: Int, minHz: Double = 38.0, maxHz: Double = 1100.0, threshold: Double = 0.15): Double? {
    val tauMin = maxOf(2, (rate / maxHz).toInt())
    val tauMax = ceil(rate / minHz).toInt()
    val w = x.size - tauMax - 1 // every lag up to tauMax + 1 (needed for the parabola) has w full pairs
    if (w < tauMax || tauMin >= tauMax) return null
    val mean = x.average()
    val y = DoubleArray(x.size) { x[it] - mean }
    val d = DoubleArray(tauMax + 2)
    for (tau in 1..tauMax + 1) {
        var s = 0.0
        for (j in 0 until w) { val diff = y[j] - y[j + tau]; s += diff * diff }
        d[tau] = s
    }
    val cmnd = DoubleArray(tauMax + 2) { 1.0 }
    var run = 0.0
    for (tau in 1..tauMax + 1) {
        run += d[tau]
        cmnd[tau] = if (run <= 0.0) 1.0 else d[tau] * tau / run
    }
    var tau = tauMin
    while (tau <= tauMax && cmnd[tau] >= threshold) tau++
    if (tau > tauMax) return null
    while (tau + 1 <= tauMax && cmnd[tau + 1] < cmnd[tau]) tau++
    val a = cmnd[tau - 1]; val b = cmnd[tau]; val c = cmnd[tau + 1]
    val den = a - 2 * b + c
    val shift = if (den > 0) (0.5 * (a - c) / den).coerceIn(-1.0, 1.0) else 0.0
    return rate / (tau + shift)
}

/** Quieter than this (RMS relative to full scale, about −50 dBFS) there is no string to hear. */
const val SILENCE_RMS = 0.003

/** A block of 16-bit microphone samples to a pitch, or null when it is too quiet or has no clear pitch. */
fun listen(samples: ShortArray, rate: Int): Double? {
    if (samples.isEmpty()) return null
    val x = DoubleArray(samples.size) { samples[it] / 32768.0 }
    val rms = sqrt(x.sumOf { it * it } / x.size)
    if (rms < SILENCE_RMS) return null
    return detectPitch(x, rate)
}

/** A steadier reading: glides a share [k] of the way (in cents) to [next], or jumps when the note changed (over 50 cents). */
fun smoothPitch(prev: Double?, next: Double, k: Double): Double =
    if (prev == null || abs(cents(next, prev)) > 50) next else prev * 2.0.pow(k * cents(next, prev) / 1200)

// ----- The calculator -----

data class Setup(val tuning: Tuning, val a4: Double, val capo: Int)

fun setup(v: Map<String, String>): Setup {
    val tuning = Tuning.values().firstOrNull { it.label == v["tuning"] } ?: fail("Choose a tuning.")
    val a4 = Num.parse(v["a4"], "the reference pitch A4", 400.0, 480.0)
    val capo = Num.parseInt(v["capo"], "the capo fret", 0, 12)
    return Setup(tuning, a4, capo)
}

/** The open strings with the capo on: each string sounds [Setup.capo] semitones higher. */
fun Setup.strings() = tuning.strings.map { it + capo }

fun hz(f: Double) = "${Num.fmt(f, 2)} Hz"

fun signedCents(c: Double): String {
    val r = Num.fmt(abs(c), 1)
    return when { r == "0.0" -> "0.0 cents (exact)"; c < 0 -> "−$r cents (flat)"; else -> "+$r cents (sharp)" }
}

fun buildSpec() = AppSpec(
    title = "Guitar Tuner",
    tagline = "Tune with the microphone",
    fields = listOf(
        Field("tuning", "Tuning", FieldType.SELECT, Tuning.STANDARD.label, Tuning.values().map { it.label }),
        Field("a4", "Reference pitch A4 (Hz)", default = "440", help = "440 is standard. Some bands tune to 432 or 442."),
        Field("capo", "Capo at fret", default = "0", help = "0 for no capo. With a capo the tuner expects the higher notes."),
        Field("freq", "A frequency to check (Hz)", default = "146",
            help = "For example a reading from another tuner or app. The live tuner above fills itself in from the microphone."),
    ),
) { v ->
    val s = setup(v)
    val f = Num.parse(v["freq"], "the frequency to check", 20.0, 5000.0)
    val (midi, off) = nearestNote(f, s.a4)
    val pick = nearestString(f, s.strings(), s.a4)
    val semis = Math.round(pick.cents / 100.0)
    val todo = if (abs(pick.cents) <= 50) advice(pick.cents)
    else "Not near an open string: ${abs(semis)} semitone${if (abs(semis) == 1L) "" else "s"} ${if (semis > 0) "above" else "below"} string ${pick.number}. " +
        "Pluck an open string, or check the tuning chosen."
    Output(
        items = listOf(
            "Nearest note" to "${noteName(midi)} (${hz(freqOf(midi, s.a4))})",
            "Off by" to signedCents(off),
            "Nearest open string" to "String ${pick.number}, ${noteName(pick.midi)} (${hz(pick.hz)}), ${signedCents(pick.cents)}",
            "What to do" to todo,
        ),
        columns = listOf("String", "Note", "Frequency"),
        rows = s.strings().mapIndexed { i, m -> listOf("${s.strings().size - i}", noteName(m), hz(freqOf(m, s.a4))) },
        note = "Equal temperament from A4 = ${Num.fmtSmart(s.a4)} Hz. String 1 is the highest-sounding string. Within ±5 cents is in tune for the ear. " +
            "The live tuner listens only while this screen is open; nothing is recorded or sent. Pluck one string at a time, near the phone, in a quiet room.",
    )
}
