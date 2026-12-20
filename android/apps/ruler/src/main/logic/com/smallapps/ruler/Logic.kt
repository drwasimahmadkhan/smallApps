package com.smallapps.ruler

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

const val MM_PER_INCH = 25.4

/** A Pakistani CNIC, like a bank card, is ISO/IEC 7810 ID-1 size: 85.60 × 53.98 mm. */
const val CARD_MM = 85.60

/**
 * Screen pixels per millimetre along the screen's height. Phones report their real pixel density as
 * ydpi; a few report a made-up value, so anything outside 100 to 1,000 dpi falls back to the rounded
 * density class ([densityDpi]). [scale] is the user's calibration (1.0 = as reported).
 */
fun pxPerMm(ydpi: Double, densityDpi: Int, scale: Double): Double {
    val dpi = if (ydpi in 100.0..1000.0) ydpi else densityDpi.toDouble().coerceIn(100.0, 1000.0)
    return dpi / MM_PER_INCH * scale
}

/** One calibration step: [step] = +1 makes the ruler 0.25% longer, -1 shorter; kept within 50% to 200%. */
fun adjustScale(scale: Double, step: Int) = Num.round((scale * (1 + 0.0025 * step)).coerceIn(0.5, 2.0), 5)

/** A tick: its distance from the zero line in px, its length class (3 longest) and its label or "". */
data class Tick(val at: Double, val size: Int, val label: String)

/** Millimetre ticks that fit in [lengthPx]: every 10 mm long and labelled in cm, every 5 mm medium. */
fun mmTicks(lengthPx: Double, pxPerMm: Double): List<Tick> {
    if (pxPerMm <= 0) return emptyList()
    val n = Math.floor(lengthPx / pxPerMm + 1e-9).toInt().coerceAtMost(5000)
    return (0..n).map { i ->
        when {
            i % 10 == 0 -> Tick(i * pxPerMm, 3, "${i / 10}")
            i % 5 == 0 -> Tick(i * pxPerMm, 2, "")
            else -> Tick(i * pxPerMm, 1, "")
        }
    }
}

/** Sixteenth-inch ticks: whole inches longest and labelled, then halves, quarters, eighths, sixteenths. */
fun inchTicks(lengthPx: Double, pxPerMm: Double): List<Tick> {
    if (pxPerMm <= 0) return emptyList()
    val step = pxPerMm * MM_PER_INCH / 16
    val n = Math.floor(lengthPx / step + 1e-9).toInt().coerceAtMost(5000)
    return (0..n).map { i ->
        when {
            i % 16 == 0 -> Tick(i * step, 4, "${i / 16}")
            i % 8 == 0 -> Tick(i * step, 3, "")
            i % 4 == 0 -> Tick(i * step, 2, "")
            i % 2 == 0 -> Tick(i * step, 1, "")
            else -> Tick(i * step, 0, "")
        }
    }
}

private tailrec fun gcd(a: Long, b: Long): Long = if (b == 0L) a else gcd(b, a % b)

/** Inches as a whole number and a reduced fraction of [den]ths: 39.37 with 16 -> "39 3/8". */
fun fracInches(inches: Double, den: Int): String {
    val total = Math.round(inches * den)
    val whole = total / den
    val rem = total % den
    if (rem == 0L) return "$whole"
    val g = gcd(rem, den.toLong())
    val f = "${rem / g}/${den / g}"
    return if (whole == 0L) f else "$whole $f"
}

/** Feet and inches with a fraction: 39.37 in with 16 -> "3 ft 3 3/8 in". */
fun feetInches(inches: Double, den: Int): String {
    val total = Math.round(inches * den)
    val feet = total / (12L * den)
    val rest = (total - feet * 12 * den).toDouble() / den
    val inch = fracInches(rest, den)
    return when {
        feet == 0L -> "$inch in"
        inch == "0" -> "$feet ft"
        else -> "$feet ft $inch in"
    }
}

val UNITS = listOf("mm", "cm", "m", "inches", "feet", "gaz / yards (36 in)")
private val MM = listOf(1.0, 10.0, 1000.0, MM_PER_INCH, 12 * MM_PER_INCH, 36 * MM_PER_INCH)
val ROUND = listOf("1/8 inch", "1/16 inch", "1/32 inch")

fun buildSpec() = AppSpec(
    title = "Ruler",
    tagline = "On-screen ruler in cm and inches",
    fields = listOf(
        Field("value", "Length", default = "100", help = "Read it off the ruler above, or type any length to convert."),
        Field("unit", "Unit", FieldType.SELECT, UNITS[1], options = UNITS),
        Field("round", "Show inch fractions to the nearest", FieldType.SELECT, ROUND[1], options = ROUND),
    ),
) { v ->
    val i = UNITS.indexOf(v["unit"])
    if (i < 0) fail("Choose a unit.")
    val value = Num.parse(v["value"], "the length", 0.0, 1_000_000.0)
    val mm = value * MM[i]
    val den = when (v["round"]) { ROUND[0] -> 8; ROUND[2] -> 32; else -> 16 }
    val inches = mm / MM_PER_INCH
    Output(
        items = listOf(
            "Centimetres" to "${Num.fmtSmart(Num.round(mm / 10, 3))} cm",
            "Inches" to "${Num.fmt(inches, 3)} in",
            "Inches (to 1/$den)" to "${fracInches(inches, den)} in",
            "Feet and inches" to feetInches(inches, den),
            "Millimetres" to "${Num.fmtSmart(Num.round(mm, 2))} mm",
            "Metres" to "${Num.fmtSmart(Num.round(mm / 1000, 4))} m",
            "Gaz / yards" to Num.fmtSmart(Num.round(inches / 36, 3)),
        ),
        note = "1 inch = 25.4 mm exactly; 1 gaz (yard) = 36 inches = 91.44 cm. The on-screen ruler uses the size your phone reports; " +
            "check it with a CNIC or bank card (85.60 mm long) and adjust with Shorter/Longer if it is off.",
    )
}
