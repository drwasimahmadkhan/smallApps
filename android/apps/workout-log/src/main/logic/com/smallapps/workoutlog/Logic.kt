package com.smallapps.workoutlog

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

data class Lift(val exercise: String, val sets: Int, val reps: Int, val kg: Double)

/** Lines like "Bench press, 3x8, 60" (exercise, sets x reps, kg; use 0 kg for body weight). */
fun parseSets(text: String?, box: String = "Today's workout", maxWeight: Double = 1000.0): List<Lift> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        val m = Regex("""^(\d+)\s*[xX×]\s*(\d+)$""").matchEntire(p.getOrNull(1) ?: "")
        if (p.size !in 2..3 || m == null) fail("$box, line ${i + 1}: write exercise, sets x reps, kg, like \"Squat, 4x6, 80\".")
        Lift(p[0].ifEmpty { "Exercise ${i + 1}" }, Num.parseInt(m.groupValues[1], "$box: sets on line ${i + 1}", min = 1, max = 50),
            Num.parseInt(m.groupValues[2], "$box: reps on line ${i + 1}", min = 1, max = 500), p.getOrNull(2)?.let { Num.parse(it, "$box: weight on line ${i + 1}", min = 0.0, max = maxWeight) } ?: 0.0)
    }
    if (out.isEmpty()) fail("Add at least one exercise to $box.")
    return out
}

/** Change in total volume, rounded to 0.1 of the unit; a change that rounds to nothing is "Same volume". */
fun versus(diff: Double, unit: String = "kg"): String {
    val d = Num.round(diff, 1)
    return when { d > 0 -> "+${Num.fmtSmart(d)} $unit"; d < 0 -> "−${Num.fmtSmart(-d)} $unit"; else -> "Same volume" }
}

/** Epley estimate of a one-rep max; only meaningful up to about 10 reps. */
fun oneRepMax(kg: Double, reps: Int) = if (reps == 1) kg else kg * (1 + reps / 30.0)

fun buildSpec() = AppSpec(
    title = "Workout Log",
    tagline = "Sets, reps and weights by exercise",
    fields = listOf(
        Field("today", "Today's workout", FieldType.MULTILINE, "Squat, 4x6, 80\nBench press, 3x8, 60\nBent-over row, 3x10, 50\nPush-ups, 3x15, 0"),
        Field("last", "Last time (same format, optional)", FieldType.MULTILINE, "Squat, 4x6, 77.5\nBench press, 3x8, 60\nBent-over row, 3x10, 47.5"),
        Field("unit", "Weights are in", FieldType.SELECT, "kg", options = listOf("kg", "lb"), help = "Many gyms label dumbbells and plates in lb."),
    ),
) { v ->
    val u = if (v["unit"] == "lb") "lb" else "kg"
    val maxW = if (u == "lb") 2200.0 else 1000.0
    val today = parseSets(v["today"], maxWeight = maxW)
    val last = if (v["last"].isNullOrBlank()) emptyList() else parseSets(v["last"], "Last time", maxW)
    val volume = today.sumOf { it.sets * it.reps * it.kg }
    Output(
        items = listOf("Total volume" to "${Num.fmt(volume, 0)} $u", "Sets" to "${today.sumOf { it.sets }}",
            "Exercises" to "${today.size}") +
            (if (last.isNotEmpty()) listOf("Versus last time" to versus(volume - last.sumOf { it.sets * it.reps * it.kg }, u)) else emptyList()),
        columns = listOf("Exercise", "Sets", u, "Est. 1RM", "Change"),
        rows = today.map { s ->
            val prev = last.firstOrNull { it.exercise.equals(s.exercise, true) }
            listOf(s.exercise, "${s.sets}×${s.reps}", Num.fmtSmart(s.kg, 2), if (s.kg > 0 && s.reps <= 10) Num.fmt(oneRepMax(s.kg, s.reps), 1) else "—",
                when { prev == null -> "New"; s.kg > prev.kg -> "+${Num.fmtSmart(s.kg - prev.kg, 2)} $u"; s.kg < prev.kg -> "−${Num.fmtSmart(prev.kg - s.kg, 2)} $u"; s.reps > prev.reps -> "+${s.reps - prev.reps} reps"; s.reps < prev.reps -> "−${prev.reps - s.reps} reps"
                    s.sets > prev.sets -> "+${s.sets - prev.sets} sets"; s.sets < prev.sets -> "−${prev.sets - s.sets} sets"; else -> "Same" })
        },
        note = "Est. 1RM uses the Epley formula and is shown only for sets of 10 reps or fewer. Add weight in small steps once every set reaches the target reps with good form.",
    )
}
