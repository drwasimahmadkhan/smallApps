package com.smallapps.metronome

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import java.util.Locale

const val MIN_BPM = 20
const val MAX_BPM = 300

/** The note that gets one beat, and how many of it make a quarter note's length (x/4 = 1, x/8 = 0.5, x/2 = 2). */
val UNITS = listOf("Quarter note (x/4)" to 4, "Eighth note (x/8)" to 8, "Half note (x/2)" to 2)
val SUBDIVISIONS = listOf("None" to 1, "Eighths (2 a beat)" to 2, "Triplets (3 a beat)" to 3, "Sixteenths (4 a beat)" to 4)

fun beatMs(bpm: Double): Double = 60_000.0 / bpm

/** A quarter note's length when [bpm] counts the note [unit] (4 quarter, 8 eighth, 2 half). */
fun quarterMs(bpm: Double, unit: Int): Double = beatMs(bpm) * unit / 4.0

fun clampBpm(bpm: Int): Int = bpm.coerceIn(MIN_BPM, MAX_BPM)

/** The usual Italian name for a tempo. Books differ by a few BPM, so the ranges are rough. */
fun tempoName(bpm: Double): String = when {
    bpm < 40 -> "Grave (below 40 BPM)"
    bpm < 60 -> "Largo (roughly 40–59 BPM)"
    bpm < 66 -> "Larghetto (roughly 60–65 BPM)"
    bpm < 76 -> "Adagio (roughly 66–75 BPM)"
    bpm < 108 -> "Andante (roughly 76–107 BPM)"
    bpm < 120 -> "Moderato (roughly 108–119 BPM)"
    bpm < 168 -> "Allegro (roughly 120–167 BPM)"
    bpm < 200 -> "Presto (roughly 168–199 BPM)"
    else -> "Prestissimo (200 BPM and up)"
}

/** How strong click [n] (counted from 0) is: 2 the first beat of a bar, 1 another beat, 0 a subdivision between beats. */
fun strength(n: Long, beatsPerBar: Int, clicksPerBeat: Int): Int = when {
    n % clicksPerBeat != 0L -> 0
    (n / clicksPerBeat) % beatsPerBar == 0L -> 2
    else -> 1
}

/** When click [n] sounds, counted from [anchorMs], so rounding never adds up into drift. */
fun clickAt(anchorMs: Long, n: Long, intervalMs: Double): Long = anchorMs + Math.round(n * intervalMs)

/**
 * Tempo from tap times in milliseconds: the taps after the last pause of over 2 seconds, at most the last 8,
 * averaged over the whole span. Null until there are two taps in a row.
 */
fun tapTempo(taps: List<Long>): Double? {
    var from = 0
    for (i in 1 until taps.size) if (taps[i] - taps[i - 1] > 2000 || taps[i] <= taps[i - 1]) from = i
    val run = taps.subList(from, taps.size).takeLast(8)
    if (run.size < 2) return null
    return 60_000.0 * (run.size - 1) / (run.last() - run.first())
}

/** 64.4 seconds -> "1:04", 3725 -> "1:02:05". */
fun clock(sec: Double): String {
    val s = Math.round(maxOf(0.0, sec))
    return if (s >= 3600) String.format(Locale.US, "%d:%02d:%02d", s / 3600, (s % 3600) / 60, s % 60)
    else String.format(Locale.US, "%d:%02d", s / 60, s % 60)
}

private fun msText(ms: Double) = Num.fmtSmart(Num.round(ms, 1), 1)

fun buildSpec() = AppSpec(
    title = "Metronome",
    tagline = "Beat keeper for music",
    fields = listOf(
        Field("bpm", "Tempo (beats a minute, BPM)", default = "120"),
        Field("beats", "Beats in a bar", default = "4"),
        Field("unit", "The note that gets one beat", FieldType.SELECT, UNITS[0].first, UNITS.map { it.first }),
        Field("bars", "Bars in the song or exercise", default = "32"),
        Field("subdiv", "Split each beat into (spacing shown below)", FieldType.SELECT, SUBDIVISIONS[0].first, SUBDIVISIONS.map { it.first }),
    ),
) { v ->
    val bpm = Num.parse(v["bpm"], "Tempo", min = MIN_BPM.toDouble(), max = MAX_BPM.toDouble())
    val beats = Num.parseInt(v["beats"], "Beats in a bar", min = 1, max = 16)
    val unit = UNITS.firstOrNull { it.first == v["unit"] }?.second ?: 4
    val bars = Num.parseInt(v["bars"], "Bars", min = 1, max = 5000)
    val sub = SUBDIVISIONS.firstOrNull { it.first == v["subdiv"] } ?: SUBDIVISIONS[0]
    val beat = beatMs(bpm)
    val q = quarterMs(bpm, unit)
    val bar = beat * beats
    val notes = listOf("Whole" to 4.0, "Half" to 2.0, "Quarter" to 1.0, "Eighth" to 0.5, "Sixteenth" to 0.25, "32nd" to 0.125)
    Output(
        items = listOf(
            "One beat" to "${msText(beat)} ms (${Num.fmtSmart(beat / 1000, 3)} s)",
            "Tempo name" to tempoName(bpm),
            "One bar of $beats/$unit" to "${Num.fmtSmart(bar / 1000, 3)} s",
            "$bars ${if (bars == 1) "bar" else "bars"}" to clock(bar * bars / 1000),
            "Note spacing" to if (sub.second == 1) "One a beat, ${msText(beat)} ms apart" else "${sub.first.substringBefore(" (")}: ${msText(beat / sub.second)} ms apart",
        ),
        columns = listOf("Note", "Straight ms", "Dotted ms", "Triplet ms"),
        rows = notes.map { (name, quarters) ->
            val ms = q * quarters
            listOf(name, msText(ms), msText(ms * 1.5), msText(ms * 2 / 3))
        },
        note = "The table gives echo and delay times for this tempo. The metronome above keeps its own tempo: set it with the buttons or by tapping. Its clicks come from the phone's tone player and can wobble by a few milliseconds.",
    )
}
