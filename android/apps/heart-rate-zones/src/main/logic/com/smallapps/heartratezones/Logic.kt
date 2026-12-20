package com.smallapps.heartratezones

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

val ZONES = listOf(
    Triple("Zone 1 – very light (recovery)", 50, 60), Triple("Zone 2 – light (endurance)", 60, 70),
    Triple("Zone 3 – moderate (aerobic)", 70, 80), Triple("Zone 4 – hard (threshold)", 80, 90),
    Triple("Zone 5 – maximum (short bursts)", 90, 100),
)

/** Tanaka formula: 208 − 0.7 × age. */
fun maxHr(age: Double): Int = Math.round(208 - 0.7 * age).toInt()

fun zones(max: Int, rest: Int?): List<Triple<String, Int, Int>> = ZONES.map { (name, a, b) ->
    fun at(p: Int) = Math.round(if (rest != null) rest + (max - rest) * p / 100.0 else max * p / 100.0).toInt()
    Triple(name, at(a), at(b))
}

/** Fox: 220 − age, the older and better-known rule of thumb. */
fun maxHrFox(age: Double): Int = Math.round(220 - age).toInt()

const val TANAKA = "Tanaka (208 − 0.7 × age)"
const val FOX = "220 − age"

fun buildSpec() = AppSpec(
    title = "Heart Rate Zones",
    tagline = "Zones from age",
    fields = listOf(
        Field("age", "Age", default = "35"),
        Field("rest", "Resting pulse (optional)", default = "", help = "Beats per minute after waking up. Uses the Karvonen method."),
        Field("max", "Tested maximum heart rate (optional)", default = ""),
        Field("formula", "Maximum heart rate formula", FieldType.SELECT, TANAKA, listOf(TANAKA, FOX), help = "Used only when no tested maximum is given."),
    ),
) { v ->
    val age = Num.parse(v["age"], "Age", min = 10.0, max = 100.0)
    val rest = v["rest"]?.takeIf { it.isNotBlank() }?.let { Num.parseInt(it, "Resting pulse", min = 30, max = 120) }
    val own = v["max"]?.takeIf { it.isNotBlank() }?.let { Num.parseInt(it, "Maximum heart rate", min = 100, max = 230) }
    val max = own ?: if (v["formula"] == FOX) maxHrFox(age) else maxHr(age)
    if (rest != null && rest >= max) fail("Resting pulse must be lower than the maximum.")
    fun pct(p: Int) = Math.round(max * p / 100.0).toInt()
    Output(
        items = listOf(
            "Maximum heart rate" to "$max bpm",
            "Maximum from" to (if (own != null) "Your tested value" else v["formula"]?.takeIf { it == FOX } ?: TANAKA),
            "Zones use" to if (rest != null) "Karvonen (heart rate reserve ${max - rest} bpm)" else "Percent of maximum",
            "Moderate activity (64–76% of max)" to "${pct(64)}–${pct(76)} bpm",
            "Vigorous activity (77–93% of max)" to "${pct(77)}–${pct(93)} bpm",
        ),
        columns = listOf("Zone", "Effort", "From", "To"),
        rows = zones(max, rest).mapIndexed { i, z -> listOf(z.first, "${ZONES[i].second}-${ZONES[i].third}%", "${z.second}", "${z.third}") },
        note = "Moderate and vigorous ranges follow the US CDC's percent-of-maximum guide. Formulas are averages and can be off by 10 or more beats, " +
            "and they are made for adults. With a heart condition or pulse-changing medicine, ask your doctor first.",
    )
}
