package com.smallapps.unitcirclequiz

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.sin
import kotlin.math.sqrt

val ANGLES = listOf(0, 30, 45, 60, 90, 120, 135, 150, 180, 210, 225, 240, 270, 300, 315, 330)
val RADIANS = mapOf(0 to "0", 30 to "π/6", 45 to "π/4", 60 to "π/3", 90 to "π/2", 120 to "2π/3", 135 to "3π/4", 150 to "5π/6", 180 to "π",
    210 to "7π/6", 225 to "5π/4", 240 to "4π/3", 270 to "3π/2", 300 to "5π/3", 315 to "7π/4", 330 to "11π/6")

private val EXACT = mapOf(0.0 to "0", 0.5 to "1/2", sqrt(2.0) / 2 to "√2/2", sqrt(3.0) / 2 to "√3/2", 1.0 to "1", sqrt(3.0) / 3 to "√3/3", sqrt(3.0) to "√3")

fun value(fn: String, deg: Int): Double? {
    val r = Math.toRadians(deg.toDouble())
    return when (fn) {
        "sin" -> sin(r); "cos" -> cos(r)
        else -> if (deg % 180 == 90) null else sin(r) / cos(r)
    }.let { if (it != null && abs(it) < 1e-12) 0.0 else it }
}

fun exact(x: Double?): String {
    if (x == null) return "undefined"
    val e = EXACT.entries.first { abs(it.key - abs(x)) < 1e-9 }.value
    return if (x < 0) "−$e" else e
}

/** Reads answers like "1/2", "-√3/2", "sqrt(3)/2", "1/√2", "2√3/3", "0.866" or "undefined". Null means undefined. */
fun readAnswer(s: String?): Double? {
    var t = s.orEmpty().lowercase().replace(" ", "").replace("−", "-").replace("sqrt", "√").replace("root", "√").replace("(", "").replace(")", "")
    if (t.isEmpty()) fail("Type your answer, like 1/2 or √3/2.")
    if (t in setOf("undefined", "und", "none", "infinity", "inf", "∞")) return null
    var sign = 1.0
    if (t.startsWith("-")) { sign = -1.0; t = t.substring(1) } else if (t.startsWith("+")) t = t.substring(1)
    fun term(p: String): Double {
        val m = Regex("""^(\d*\.?\d*)(?:√(\d+\.?\d*))?$""").matchEntire(p) ?: fail("I can't read \"$s\". Try forms like 1/2, √3/2 or 0.5.")
        val a = m.groupValues[1]; val r = m.groupValues[2]
        if (a.isEmpty() && r.isEmpty()) fail("I can't read \"$s\". Try forms like 1/2, √3/2 or 0.5.")
        val coef = if (a.isEmpty()) 1.0 else a.toDoubleOrNull() ?: fail("I can't read \"$s\".")
        return coef * (if (r.isEmpty()) 1.0 else sqrt(r.toDouble()))
    }
    val parts = t.split("/")
    if (parts.size > 2) fail("Use at most one / in your answer.")
    val den = if (parts.size == 2) term(parts[1]) else 1.0
    if (den == 0.0) fail("You can't divide by zero.")
    return sign * term(parts[0]) / den
}

fun buildSpec() = AppSpec(
    title = "Unit Circle Quiz",
    tagline = "Trig values practice",
    fields = listOf(
        Field("fn", "Function", FieldType.SELECT, "sin", listOf("sin", "cos", "tan")),
        Field("deg", "Angle", FieldType.SELECT, "210° (7π/6)", ANGLES.map { "$it° (${RADIANS[it]})" }),
        Field("ans", "Your answer", FieldType.TEXT, "-1/2", help = "Write √ as sqrt if your keyboard has no √. Type undefined where tan has no value."),
    ),
) { v ->
    val fn = v["fn"] ?: "sin"
    val deg = v["deg"].orEmpty().substringBefore("°").toIntOrNull() ?: fail("Pick an angle.")
    val truth = value(fn, deg)
    val mine = readAnswer(v["ans"])
    val ok = if (truth == null || mine == null) truth == mine else abs(truth - mine) < 0.005
    Output(
        items = listOf("Result" to if (ok) "Correct" else "Not quite", "$fn ${deg}°" to exact(truth),
            "Decimal" to (truth?.let { Num.fmt(it, 4) } ?: "undefined")),
        columns = listOf("Angle", "sin", "cos", "tan"),
        rows = ANGLES.map { listOf("$it° (${RADIANS[it]})", exact(value("sin", it)), exact(value("cos", it)), exact(value("tan", it))) },
        note = "Tip: in quadrant II only sin is positive, in III only tan, in IV only cos.",
    )
}
