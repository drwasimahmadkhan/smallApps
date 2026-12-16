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

fun buildSpec() = AppSpec(
    title = "Heart Rate Zones",
    tagline = "Zones from age",
    fields = listOf(
        Field("age", "Age", default = "35"),
        Field("rest", "Resting pulse (optional)", default = "", help = "Beats per minute after waking up. Uses the Karvonen method."),
        Field("max", "Tested maximum heart rate (optional)", default = ""),
    ),
) { v ->
    val age = Num.parse(v["age"], "Age", min = 10.0, max = 100.0)
    val rest = v["rest"]?.takeIf { it.isNotBlank() }?.let { Num.parseInt(it, "Resting pulse", min = 30, max = 120) }
    val own = v["max"]?.takeIf { it.isNotBlank() }?.let { Num.parseInt(it, "Maximum heart rate", min = 100, max = 230) }
    val max = own ?: maxHr(age)
    if (rest != null && rest >= max) fail("Resting pulse must be lower than the maximum.")
    Output(
        items = listOf("Maximum heart rate" to "$max bpm", "Method" to if (rest != null) "Karvonen (uses resting pulse)" else "Percent of maximum"),
        columns = listOf("Zone", "Effort", "From", "To"),
        rows = zones(max, rest).mapIndexed { i, z -> listOf(z.first, "${ZONES[i].second}-${ZONES[i].third}%", "${z.second}", "${z.third}") },
        note = "Formulas are averages and can be off by 10 or more beats. With a heart condition or pulse-changing medicine, ask your doctor first.",
    )
}
