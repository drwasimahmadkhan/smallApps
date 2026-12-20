package com.smallapps.breathingcoach

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.FieldType
import com.smallapps.common.fail
import java.util.Locale

enum class Step(val say: String) { IN("Breathe in"), HOLD_IN("Hold"), OUT("Breathe out"), HOLD_OUT("Hold") }

/** One breath, in milliseconds: in, hold with full lungs, out, hold with empty lungs. */
data class Pattern(val inMs: Int, val holdInMs: Int, val outMs: Int, val holdOutMs: Int) {
    val cycleMs: Int get() = inMs + holdInMs + outMs + holdOutMs
}

data class Preset(val label: String, val pattern: Pattern?)

val PRESETS = listOf(
    Preset("Box breathing 4-4-4-4", Pattern(4000, 4000, 4000, 4000)),
    Preset("Relaxing breath 4-7-8", Pattern(4000, 7000, 8000, 0)),
    Preset("Calm breath 4-6 (longer out)", Pattern(4000, 0, 6000, 0)),
    Preset("Even breath 5.5-5.5", Pattern(5500, 0, 5500, 0)),
    Preset("My own seconds below", null),
)

/** The pattern chosen in the form: a preset, or the four custom times (also used by the coach on the screen). */
fun pattern(v: Map<String, String>): Pattern {
    PRESETS.firstOrNull { it.label == v["preset"] }?.pattern?.let { return it }
    fun ms(id: String, label: String, min: Double) = Math.round(Num.parse(v[id], label, min = min, max = 30.0) * 1000).toInt()
    val p = Pattern(ms("inhale", "Breathe-in seconds", 1.0), ms("hold1", "Hold-after-in seconds", 0.0),
        ms("exhale", "Breathe-out seconds", 1.0), ms("hold2", "Hold-after-out seconds", 0.0))
    if (p.cycleMs > 60_000) fail("One breath of ${secs(p.cycleMs)} s is too long. Keep a whole breath to 60 seconds or less.")
    return p
}

/** Where the breath is [tMs] after Start: the step, the breath number (from 1), whole seconds left in the step, and how full the lungs are (0 to 1). */
data class Moment(val step: Step, val breath: Int, val secondsLeft: Int, val fill: Double)

fun momentAt(p: Pattern, tMs: Long): Moment {
    val t = maxOf(0L, tMs)
    val breath = (t / p.cycleMs).toInt() + 1
    val r = (t % p.cycleMs).toInt()
    fun left(end: Int) = (end - r + 999) / 1000
    val a = p.inMs; val b = a + p.holdInMs; val c = b + p.outMs
    return when {
        r < a -> Moment(Step.IN, breath, left(a), r.toDouble() / p.inMs)
        r < b -> Moment(Step.HOLD_IN, breath, left(b), 1.0)
        r < c -> Moment(Step.OUT, breath, left(c), 1.0 - (r - b).toDouble() / p.outMs)
        else -> Moment(Step.HOLD_OUT, breath, left(p.cycleMs), 0.0)
    }
}

fun breathsPerMinute(p: Pattern): Double = 60_000.0 / p.cycleMs

/** Whole breaths that fit in [minutes]; at least 1, so a short session still has a breath. */
fun breathsIn(p: Pattern, minutes: Int): Int = maxOf(1, (minutes * 60_000L / p.cycleMs).toInt())

/** 5500 -> "5.5", 4000 -> "4". */
fun secs(ms: Int): String = Num.fmtSmart(ms / 1000.0, 1)

/** 171 seconds -> "2 min 51 s", 45 -> "45 s", 120 -> "2 min". */
fun ms(totalSec: Long): String = when {
    totalSec < 60 -> "$totalSec s"
    totalSec % 60 == 0L -> "${totalSec / 60} min"
    else -> "${totalSec / 60} min ${totalSec % 60} s"
}

fun buildSpec() = AppSpec(
    title = "Breathing Coach",
    tagline = "Guided breathing patterns",
    fields = listOf(
        Field("preset", "Pattern", FieldType.SELECT, PRESETS[0].label, PRESETS.map { it.label }),
        Field("inhale", "Breathe in (seconds, own pattern)", default = "4"),
        Field("hold1", "Hold after breathing in (seconds, own pattern)", default = "0"),
        Field("exhale", "Breathe out (seconds, own pattern)", default = "6"),
        Field("hold2", "Hold after breathing out (seconds, own pattern)", default = "0"),
        Field("minutes", "Session length (minutes)", default = "3"),
    ),
) { v ->
    val p = pattern(v)
    val minutes = Num.parseInt(v["minutes"], "Session length", min = 1, max = 60)
    val n = breathsIn(p, minutes)
    val parts = listOf(Step.IN to p.inMs, Step.HOLD_IN to p.holdInMs, Step.OUT to p.outMs, Step.HOLD_OUT to p.holdOutMs).filter { it.second > 0 }
    val hold = (p.holdInMs + p.holdOutMs).toLong() * n / 1000
    Output(
        items = listOf(
            "One breath" to "${secs(p.cycleMs)} s (" + parts.joinToString(", ") { (s, t) -> "${secs(t)} ${s.say.lowercase().removePrefix("breathe ")}" } + ")",
            "Breaths a minute" to String.format(Locale.US, "%.1f", breathsPerMinute(p)),
            "In $minutes ${if (minutes == 1) "minute" else "minutes"}" to "$n full ${if (n == 1) "breath" else "breaths"}, ${ms(p.cycleMs.toLong() * n / 1000)} in all",
            "Time breathing in / holding / out" to "${ms(p.inMs.toLong() * n / 1000)} / ${ms(hold)} / ${ms(p.outMs.toLong() * n / 1000)}",
        ),
        columns = listOf("Step", "Seconds", "What to do"),
        rows = parts.map { (s, t) ->
            listOf(s.say, secs(t), when (s) {
                Step.IN -> "Slowly and gently; the circle grows"
                Step.HOLD_IN -> "Keep the air in, shoulders loose"
                Step.OUT -> "Slowly and gently; the circle shrinks"
                Step.HOLD_OUT -> "Rest with empty lungs"
            })
        },
        note = "Breathe gently and never force a hold. If you feel dizzy or short of breath, stop and breathe normally. The coach above only runs while this app is open.",
    )
}
