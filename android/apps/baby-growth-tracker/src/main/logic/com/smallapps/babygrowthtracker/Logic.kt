package com.smallapps.babygrowthtracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.temporal.ChronoUnit
import kotlin.math.abs
import kotlin.math.exp
import kotlin.math.ln
import kotlin.math.pow
import kotlin.math.sqrt

data class Lms(val l: Double, val m: Double, val s: Double)

/*
 * WHO Child Growth Standards (2006), monthly L, M, S values for birth to 12 months
 * (weight-for-age and length-for-age tables, "expanded tables" by month). Index = completed months 0..12.
 */
val BOY_WEIGHT = listOf(
    Lms(0.3487, 3.3464, 0.14602), Lms(0.2297, 4.4709, 0.13395), Lms(0.1970, 5.5675, 0.12385), Lms(0.1738, 6.3762, 0.11727),
    Lms(0.1553, 7.0023, 0.11316), Lms(0.1395, 7.5105, 0.11080), Lms(0.1257, 7.9340, 0.10958), Lms(0.1134, 8.2970, 0.10902),
    Lms(0.1021, 8.6151, 0.10882), Lms(0.0917, 8.9014, 0.10881), Lms(0.0820, 9.1649, 0.10891), Lms(0.0730, 9.4122, 0.10906),
    Lms(0.0644, 9.6479, 0.10925),
)
val GIRL_WEIGHT = listOf(
    Lms(0.3809, 3.2322, 0.14171), Lms(0.1714, 4.1873, 0.13724), Lms(0.0962, 5.1282, 0.13000), Lms(0.0402, 5.8458, 0.12619),
    Lms(-0.0050, 6.4237, 0.12402), Lms(-0.0430, 6.8985, 0.12274), Lms(-0.0756, 7.2970, 0.12204), Lms(-0.1039, 7.6422, 0.12178),
    Lms(-0.1288, 7.9487, 0.12181), Lms(-0.1507, 8.2254, 0.12199), Lms(-0.1700, 8.4800, 0.12223), Lms(-0.1872, 8.7192, 0.12247),
    Lms(-0.2024, 8.9481, 0.12268),
)
val BOY_LENGTH = listOf(
    Lms(1.0, 49.8842, 0.03795), Lms(1.0, 54.7244, 0.03557), Lms(1.0, 58.4249, 0.03424), Lms(1.0, 61.4292, 0.03328),
    Lms(1.0, 63.8860, 0.03257), Lms(1.0, 65.9026, 0.03204), Lms(1.0, 67.6236, 0.03165), Lms(1.0, 69.1645, 0.03139),
    Lms(1.0, 70.5994, 0.03124), Lms(1.0, 71.9687, 0.03117), Lms(1.0, 73.2812, 0.03118), Lms(1.0, 74.5388, 0.03125),
    Lms(1.0, 75.7488, 0.03137),
)
val GIRL_LENGTH = listOf(
    Lms(1.0, 49.1477, 0.03790), Lms(1.0, 53.6872, 0.03640), Lms(1.0, 57.0673, 0.03568), Lms(1.0, 59.8029, 0.03520),
    Lms(1.0, 62.0899, 0.03486), Lms(1.0, 64.0301, 0.03463), Lms(1.0, 65.7311, 0.03448), Lms(1.0, 67.2873, 0.03441),
    Lms(1.0, 68.7498, 0.03440), Lms(1.0, 70.1435, 0.03444), Lms(1.0, 71.4818, 0.03452), Lms(1.0, 72.7710, 0.03464),
    Lms(1.0, 74.0150, 0.03479),
)

/** WHO's average month: 365.25 / 12 = 30.4375 days. */
const val MONTH = 30.4375

/** L, M and S at [days] old, straight-line between the monthly values. */
fun lmsAt(table: List<Lms>, days: Double): Lms {
    val m = days / MONTH
    if (m < 0 || m > 12.0 + 1e-9) fail("This app covers birth to 12 months.")
    val i = minOf(m.toInt(), 11); val t = m - i
    val a = table[i]; val b = table[i + 1]
    return Lms(a.l + (b.l - a.l) * t, a.m + (b.m - a.m) * t, a.s + (b.s - a.s) * t)
}

/** The measurement at z-score [z]: M(1 + L S z)^(1/L). */
fun valueAt(p: Lms, z: Double) = if (abs(p.l) < 1e-9) p.m * exp(p.s * z) else p.m * (1 + p.l * p.s * z).pow(1 / p.l)

/**
 * WHO z-score. Beyond +/-3 SD the WHO "restricted application" rule is used: distances are measured in the SD between 2 and 3,
 * so very small or very large babies are not given exaggerated scores.
 */
fun zScore(p: Lms, y: Double): Double {
    val z = if (abs(p.l) < 1e-9) ln(y / p.m) / p.s else ((y / p.m).pow(p.l) - 1) / (p.l * p.s)
    if (z > 3) { val sd3 = valueAt(p, 3.0); val sd23 = sd3 - valueAt(p, 2.0); return 3 + (y - sd3) / sd23 }
    if (z < -3) { val sd3 = valueAt(p, -3.0); val sd23 = valueAt(p, -2.0) - sd3; return -3 + (y - sd3) / sd23 }
    return z
}

/** Standard normal cumulative probability (Abramowitz and Stegun 7.1.26, error below 1.5e-7). */
fun normalCdf(z: Double): Double {
    val x = abs(z) / sqrt(2.0)
    val t = 1 / (1 + 0.3275911 * x)
    val erf = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * exp(-x * x)
    return if (z >= 0) 0.5 * (1 + erf) else 0.5 * (1 - erf)
}

fun percentile(z: Double): String {
    val p = normalCdf(z) * 100
    return when { p < 0.1 -> "below 0.1"; p > 99.9 -> "above 99.9"; p < 3 || p > 97 -> Num.fmt(p, 1); else -> Num.fmt(p, 0) }
}

fun zText(z: Double) = Num.fmt(z, 2).let { if (it == "-0.00") "0.00" else it }

fun weightFlag(z: Double) = when { z < -3 -> "severely underweight"; z < -2 -> "underweight"; z > 2 -> "above +2 SD, ask your doctor"; else -> "normal range" }
fun lengthFlag(z: Double) = when { z < -3 -> "severely short"; z < -2 -> "short for age"; z > 3 -> "very tall"; else -> "normal range" }

data class Visit(val date: LocalDate, val weight: Double, val length: Double?)

/** "2026-08-01, 6.2, 61" (date, weight kg, length cm); length is optional. */
fun parseVisits(text: String?): List<Visit> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.size > 60) fail("Keep 60 measurements or fewer.")
    val out = lines.mapIndexed { i, line ->
        val p = Rows.fields(line, 2..3)
        if (p.size !in 2..3) fail("Line ${i + 1}: write date, weight in kg, length in cm, like \"2026-08-01, 6.2, 61\".")
        val kg = Num.parse(p[1], "Weight on line ${i + 1}", min = 0.5)
        if (kg >= 500 && kg <= 25_000) fail("Line ${i + 1}: write the weight in kg, like ${Num.fmtSmart(kg / 1000, 3)} for ${Num.fmtSmart(kg)} grams.")
        if (kg > 25) fail("Weight on line ${i + 1} must be at most 25 kg.")
        Visit(Dates.parse(p[0], "the date on line ${i + 1}"), kg,
            p.getOrNull(2)?.takeIf { it.isNotEmpty() }?.let { Num.parse(it, "Length on line ${i + 1}", min = 35.0, max = 100.0) })
    }.sortedBy { it.date }
    if (out.isEmpty()) fail("Add at least one weighing: date, weight in kg, length in cm.")
    if (out.size > 60) fail("Keep 60 measurements or fewer.")
    out.zipWithNext().firstOrNull { it.first.date == it.second.date }?.let { fail("${it.first.date} is listed twice. Keep one measurement per day.") }
    return out
}

fun buildSpec() = AppSpec(
    title = "Baby Growth Tracker",
    tagline = "Height and weight percentiles",
    fields = listOf(
        Field("sex", "Baby", FieldType.SELECT, "Girl", options = listOf("Girl", "Boy")),
        Field("born", "Date of birth", FieldType.DATE, "2026-06-01"),
        Field("early", "Weeks born early (0 if full term)", default = "0", help = "For a baby born before 37 weeks, enter 40 minus the weeks of pregnancy to use the corrected age."),
        Field("visits", "Measurements: date, weight kg, length cm", FieldType.MULTILINE,
            "2026-06-01, 3.2, 49.1\n2026-07-01, 4.2, 53.7\n2026-09-01, 5.8, 59.8\n2026-12-01, 7.3, 65.7",
            help = "Length (lying down) is optional. Use the clinic or health card readings."),
    ),
) { v ->
    val boy = v["sex"] == "Boy"
    val born = Dates.parse(v["born"], "Date of birth")
    val early = Num.parseInt(v["early"]?.ifBlank { "0" }, "Weeks born early", min = 0, max = 16)
    val visits = parseVisits(v["visits"])
    val wt = if (boy) BOY_WEIGHT else GIRL_WEIGHT
    val lt = if (boy) BOY_LENGTH else GIRL_LENGTH
    data class Row(val v: Visit, val days: Long, val wz: Double, val lz: Double?)
    val rows = visits.map { x ->
        if (x.date.isBefore(born)) fail("${x.date} is before the date of birth.")
        val days = ChronoUnit.DAYS.between(born, x.date) - early * 7L
        if (days < 0) fail("On ${x.date} the baby had not reached the due date yet. WHO charts start at term: use measurements from the due date on.")
        if (days / MONTH > 12.0) fail("${x.date} is past 12 months of ${if (early > 0) "corrected " else ""}age. This app covers the first year.")
        Row(x, days, zScore(lmsAt(wt, days.toDouble()), x.weight), x.length?.let { zScore(lmsAt(lt, days.toDouble()), it) })
    }
    fun age(d: Long) = "${d / 7} weeks" + if (d >= 61) " (${Num.fmt(d / MONTH, 1)} months)" else ""
    val last = rows.last()
    val lastLen = rows.lastOrNull { it.lz != null }
    val gain = if (rows.size >= 2) rows[rows.size - 2].let { p -> (last.v.weight - p.v.weight) * 1000 / ChronoUnit.DAYS.between(p.v.date, last.v.date) } else null
    Output(
        items = listOf(
            "Latest weight" to "${Num.fmtSmart(last.v.weight, 2)} kg at ${age(last.days)}: percentile ${percentile(last.wz)}, ${weightFlag(last.wz)}",
            "Latest length" to (lastLen?.let { "${Num.fmtSmart(it.v.length!!, 1)} cm at ${age(it.days)}: percentile ${percentile(it.lz!!)}, ${lengthFlag(it.lz)}" } ?: "No length entered"),
            "Weight gain since the visit before" to (gain?.let { "${Num.fmt(it, 0)} g a day" } ?: "Add a second weighing"),
            "WHO median weight at the latest visit's age" to "${Num.fmt(lmsAt(wt, last.days.toDouble()).m, 2)} kg",
        ),
        columns = listOf("Date", "Age", "Weight kg", "Weight pct", "Weight z", "Length cm", "Length pct", "Length z"),
        rows = rows.map { r ->
            listOf(r.v.date.toString(), age(r.days), Num.fmtSmart(r.v.weight, 2), percentile(r.wz), zText(r.wz),
                r.v.length?.let { Num.fmtSmart(it, 1) } ?: "—", r.lz?.let { percentile(it) } ?: "—", r.lz?.let { zText(it) } ?: "—")
        },
        note = "WHO Child Growth Standards (2006), birth to 12 months, ${if (boy) "boys" else "girls"}; ages between whole months use straight-line steps between WHO's monthly values. " +
            "Between the 3rd and 97th percentile (z from -2 to +2) is the usual range. One reading means little: the trend over several visits matters. " +
            "This is not a diagnosis; ask your doctor or Lady Health Worker about any worry." + if (early > 0) " Ages are corrected for $early weeks early." else "",
    )
}
