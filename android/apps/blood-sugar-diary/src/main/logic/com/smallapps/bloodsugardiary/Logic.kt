package com.smallapps.bloodsugardiary

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.LocalDate

data class Sugar(val date: LocalDate, val mg: Double, val tag: String)

fun buildSpec() = AppSpec(
    title = "Blood Sugar Diary",
    tagline = "Glucose readings and averages",
    fields = listOf(
        Field("unit", "Your meter shows", FieldType.SELECT, "mg/dL", listOf("mg/dL", "mmol/L")),
        Field("log", "Readings: date, value, fasting / after meal / random", FieldType.MULTILINE,
            "2026-12-10, 104, fasting\n2026-12-10, 162, after meal\n2026-12-11, 98, fasting\n2026-12-11, 188, after meal\n2026-12-12, 66, random\n2026-12-13, 101, fasting"),
        Field("low", "Low below (mg/dL, or mmol/L if under 35)", default = "70"),
        Field("high", "High above (mg/dL, or mmol/L if under 35)", default = "180"),
    ),
) { v ->
    val mmol = v["unit"] == "mmol/L"
    val tags = listOf("fasting", "after meal", "random", "before meal", "bedtime")
    val log = v["log"].orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        if (p.size !in 2..3) fail("Line ${i + 1}: write date, value, and when (fasting, after meal…).")
        val x = Num.parse(p[1], "Reading on line ${i + 1}", positive = true, max = if (mmol) 40.0 else 700.0)
        val tag = p.getOrNull(2)?.lowercase()?.ifEmpty { null } ?: "random"
        if (tag !in tags) fail("Line ${i + 1}: write when as one of ${tags.joinToString()}.")
        Sugar(Dates.parse(p[0], "the date on line ${i + 1}"), if (mmol) x * 18.0 else x, tag)
    }
    if (log.isEmpty()) fail("Add at least one reading.")
    // A limit under 35 can only be mmol/L (35 mg/dL would be a dangerous low), so it is converted.
    fun limit(id: String, label: String) = Num.parse(v[id], label, positive = true, max = 700.0).let { if (it < 35) it * 18.0 else it }
    val low = limit("low", "Low limit"); val high = limit("high", "High limit")
    if (low >= high) fail("The low limit must be below the high limit.")
    fun show(mg: Double) = if (mmol) Num.fmt(mg / 18.0, 1) else Num.fmt(mg, 0)
    val unit = v["unit"] ?: "mg/dL"
    val groups = tags.mapNotNull { t -> log.filter { it.tag == t }.takeIf { it.isNotEmpty() }?.let { t to it } }
    val lows = log.count { it.mg < low }; val highs = log.count { it.mg > high }
    Output(
        items = listOf("Average" to "${show(log.map { it.mg }.average())} $unit", "In range" to Num.pct((log.size - lows - highs) * 100.0 / log.size, 0),
            "Lows" to "$lows", "Highs" to "$highs",
            "Estimated A1c" to Num.pct((log.map { it.mg }.average() + 46.7) / 28.7, 1),
            "Readings" to log.map { it.date }.let { d -> "${log.size} over ${java.time.temporal.ChronoUnit.DAYS.between(d.min(), d.max()) + 1} days (${d.min()} to ${d.max()})" }),
        columns = listOf("When", "Readings", "Average", "Lowest", "Highest"),
        rows = groups.map { (t, l) -> listOf(t, "${l.size}", show(l.map { it.mg }.average()), show(l.minOf { it.mg }), show(l.maxOf { it.mg })) },
        note = "Estimated A1c uses the ADAG formula and means little until you have about 3 months of readings. Targets differ from person to person; set the limits your doctor gave you. If a low reading comes with shaking, sweating or confusion, take sugar right away and get help.",
    )
}
