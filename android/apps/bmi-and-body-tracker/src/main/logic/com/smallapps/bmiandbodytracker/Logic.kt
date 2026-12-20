package com.smallapps.bmiandbodytracker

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

/** "170", "170 cm", "5'7", "5 ft 7 in" or "5'7\"" to centimetres. */
fun parseHeight(s: String?): Double {
    val t = s.orEmpty().trim().lowercase()
    val ft = Regex("""^(\d)\s*(?:'|ft|feet|foot)\s*(?:(\d{1,2}(?:\.\d+)?)\s*(?:"|''|in|inch|inches)?)?$""").matchEntire(t)
    val cm = if (ft != null) {
        val inches = ft.groupValues[2].ifEmpty { "0" }.toDouble()
        if (inches >= 12) fail("Inches must be less than 12, like 5'7.")
        (ft.groupValues[1].toInt() * 12 + inches) * 2.54
    } else {
        val n = Regex("""^(\d+(?:\.\d+)?)\s*(?:cm)?$""").matchEntire(t)?.groupValues?.get(1)?.toDouble()
            ?: fail("Enter your height in cm (like 170) or in feet and inches (like 5'7).")
        if (n < 3) fail("Write the height in cm: ${Num.fmtSmart(n)} m is ${Num.fmtSmart(Num.round(n * 100, 1))} cm.")
        if (n < 10) fail("For feet and inches write 5'7, not ${Num.fmtSmart(n)}. Or enter the height in cm.")
        n
    }
    if (cm < 50 || cm > 250) fail("Height must be between 50 and 250 cm.")
    return cm
}

data class Weigh(val date: LocalDate, val kg: Double)

/** Lines like "2026-09-01, 84". */
fun parseLog(text: String?): List<Weigh> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.size > 3000) fail("Keep the log to 3,000 weights or fewer.")
    val out = lines.mapIndexed { i, line ->
        val p = Rows.fields(line, 2)
        if (p.size != 2) fail("Line ${i + 1}: write date, weight in kg, like \"2026-09-01, 84\".")
        Weigh(Dates.parse(p[0], "the date on line ${i + 1}"), Num.parse(p[1].removeSuffix("kg").trim(), "Weight on line ${i + 1}", min = 20.0, max = 350.0))
    }.sortedBy { it.date }
    if (out.isEmpty()) fail("Add at least one weight, like \"2026-12-15, 79.4\".")
    return out
}

/**
 * Upper limits of underweight, healthy and overweight. International: WHO adult BMI classes (18.5, 25, 30).
 * Asian: the Asia-Pacific cut-offs of WHO's Western Pacific Region (2000) (overweight from 23, obese from 25), also used in
 * South Asian guidelines; WHO's 2004 expert consultation (Lancet 363:157) likewise marks 23 as a point of raised risk for Asians.
 */
fun cutoffs(asian: Boolean) = if (asian) listOf(18.5, 23.0, 25.0) else listOf(18.5, 25.0, 30.0)

fun category(bmi: Double, asian: Boolean): String {
    val b = Num.round(bmi, 1); val c = cutoffs(asian)
    return when { b < c[0] -> "Underweight"; b < c[1] -> "Healthy"; b < c[2] -> "Overweight"; else -> "Obese" }
}

private fun signed(x: Double, dec: Int): String {
    val r = Num.round(x, dec)
    return if (r == 0.0) Num.fmt(0.0, dec) else (if (r > 0) "+" else "") + Num.fmt(r, dec)
}

fun buildSpec() = AppSpec(
    title = "BMI & Body Tracker",
    tagline = "Weight log with BMI trend",
    fields = listOf(
        Field("height", "Height (cm, or feet and inches like 5'7)", FieldType.TEXT, "5'7"),
        Field("scale", "BMI scale", FieldType.SELECT, "Asian (advised for Pakistan)", listOf("Asian (advised for Pakistan)", "International (WHO)")),
        Field("log", "Weights: date, kg", FieldType.MULTILINE, "2026-09-01, 84\n2026-09-29, 82.6\n2026-10-27, 81.5\n2026-11-24, 80.2\n2026-12-15, 79.4"),
        Field("goal", "Goal weight in kg (optional)", default = "72"),
    ),
) { v ->
    val cm = parseHeight(v["height"]); val m2 = (cm / 100) * (cm / 100)
    val asian = v["scale"]?.startsWith("Asian") != false
    val scaleName = if (asian) "Asian scale" else "international scale"
    val log = parseLog(v["log"])
    val first = log.first(); val last = log.last()
    val bmi = last.kg / m2
    val c = cutoffs(asian)
    val low = 18.5 * m2; val high = (c[1] - 0.1) * m2
    val span = ChronoUnit.DAYS.between(first.date, last.date)
    val perDay = if (span > 0) (last.kg - first.kg) / span else null
    val goal = v["goal"]?.takeIf { it.isNotBlank() }?.let { Num.parse(it, "Goal weight", min = 20.0, max = 350.0) }
    val totalIn = Math.round(cm / 2.54 * 10) / 10.0
    val goalText = goal?.let { g ->
        val gb = g / m2
        val head = "${Num.fmtSmart(g)} kg (BMI ${Num.fmt(gb, 1)})"
        when {
            Num.round(gb, 1) < 18.5 -> "$head is below a healthy BMI; please choose a goal of at least ${Num.fmt(low, 1)} kg"
            Math.abs(last.kg - g) < 0.05 || (log.size > 1 && (first.kg - g) * (last.kg - g) < 0) -> "$head reached (now ${Num.fmtSmart(last.kg)} kg)"
            perDay == null -> "$head; add weights on two different dates to estimate when"
            perDay == 0.0 || (g - last.kg) / perDay < 0 -> "$head; not getting closer at the current trend"
            Math.ceil((g - last.kg) / perDay) > 3 * 365 -> "$head; more than 3 years away at the current trend"
            else -> "$head, about ${Dates.long(last.date.plusDays(Math.ceil((g - last.kg) / perDay).toLong()))} at this pace"
        }
    }
    Output(
        items = listOfNotNull(
            "BMI now" to "${Num.fmt(bmi, 1)}, ${category(bmi, asian)} ($scaleName)",
            "Weight change" to if (log.size < 2) "Add another weight to see the change" else "${signed(last.kg - first.kg, 1)} kg since ${first.date} (BMI ${signed(bmi - first.kg / m2, 1)})",
            "Trend" to (perDay?.let { "${signed(it * 7, 2)} kg a week" } ?: "Needs weights on two different dates"),
            "Healthy weight for your height" to "${Num.fmt(low, 1)} to ${Num.fmt(high, 1)} kg",
            "To reach the healthy range" to when (category(bmi, asian)) {
                "Healthy" -> "You are in it"
                "Underweight" -> "Gain ${Num.fmt(maxOf(low - last.kg, 0.1), 1)} kg"
                else -> "Lose ${Num.fmt(maxOf(last.kg - high, 0.1), 1)} kg"
            },
            goalText?.let { "Goal" to it },
            "Height" to "${Num.fmt(cm, 1)} cm (${(totalIn / 12).toInt()} ft ${Num.fmtSmart(Num.round(totalIn % 12, 1))} in)",
        ),
        columns = listOf("Date", "Weight", "BMI", "Change", "Category"),
        rows = log.mapIndexed { i, w ->
            listOf(w.date.toString(), Num.fmtSmart(w.kg) + " kg", Num.fmt(w.kg / m2, 1), if (i == 0) "" else signed(w.kg - log[i - 1].kg, 1), category(w.kg / m2, asian))
        },
        note = "BMI does not tell fat from muscle and is not meant for children, pregnancy or bodybuilders. " +
            "Asian scale (WHO Western Pacific Region's Asia-Pacific cut-offs, 2000): healthy 18.5 to 22.9, overweight 23 to 24.9, obese 25 and above. " +
            "International (WHO): healthy 18.5 to 24.9, overweight 25 to 29.9, obese 30 and above." +
            if (perDay != null && perDay * 7 < -1) " Losing more than 1 kg a week is faster than usually advised." else "",
    )
}
