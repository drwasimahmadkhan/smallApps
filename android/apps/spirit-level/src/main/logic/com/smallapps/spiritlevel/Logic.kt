package com.smallapps.spiritlevel

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import kotlin.math.abs
import kotlin.math.atan
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.sqrt
import kotlin.math.tan

/**
 * Tilt of a phone from its accelerometer reading (x right, y up the screen, z out of the screen; at rest the
 * reading points up, about 9.81 m/s²). Angles in degrees.
 *  - [x]: left-right tilt, positive when the left side is lower (the bubble moves right, to the high side).
 *  - [y]: front-back tilt, positive when the bottom edge is lower.
 *  - [edge]: for a phone standing on an edge, how far that edge is from level (the nearest of 0/90/180/270°).
 *  - [flat]: true while the screen faces more up than sideways (use x/y), false when standing on an edge.
 */
data class Tilt(val x: Double, val y: Double, val edge: Double, val flat: Boolean, val fromFlat: Double)

fun tilt(ax: Double, ay: Double, az: Double): Tilt? {
    val g = sqrt(ax * ax + ay * ay + az * az)
    if (g < 4.0 || g > 20.0) return null // shaking or in free fall: no steady reading
    val x = Math.toDegrees(atan2(ax, sqrt(ay * ay + az * az)))
    val y = Math.toDegrees(atan2(ay, sqrt(ax * ax + az * az)))
    val roll = Math.toDegrees(atan2(ax, ay)) // 0 when standing upright in portrait
    val edge = roll - 90.0 * Math.round(roll / 90.0)
    val fromFlat = Math.toDegrees(Math.acos((az / g).coerceIn(-1.0, 1.0)))
    return Tilt(x, y, edge, abs(az) >= g * cos(Math.toRadians(45.0)), fromFlat)
}

/** Sensor offset from a reading [a] and a second reading [b] taken after turning the phone 180° on the same spot. */
fun calibrate(a: Double, b: Double) = (a + b) / 2.0

/**
 * Where to draw the bubble inside a circle of [radius] px: it goes to the high side, [fullScale]° of tilt
 * reaching the rim, and never leaves the circle. Screen y grows downwards.
 */
fun bubble(xDeg: Double, yDeg: Double, fullScale: Double, radius: Double): Pair<Double, Double> {
    var dx = xDeg / fullScale * radius
    var dy = -yDeg / fullScale * radius // bottom edge low -> bubble goes up the screen
    val d = sqrt(dx * dx + dy * dy)
    if (d > radius) { dx *= radius / d; dy *= radius / d }
    return dx to dy
}

/** "Level" when within [tolerance]°, otherwise which side is lower. */
fun verdict(xDeg: Double, yDeg: Double, tolerance: Double): String = when {
    abs(xDeg) <= tolerance && abs(yDeg) <= tolerance -> "Level"
    abs(xDeg) >= abs(yDeg) -> "${if (xDeg > 0) "Left" else "Right"} side low by ${Num.fmt(abs(xDeg), 1)}°"
    else -> "${if (yDeg > 0) "Bottom" else "Top"} edge low by ${Num.fmt(abs(yDeg), 1)}°"
}

/** For a phone standing on an edge: rotating it clockwise (as you look at the screen) lowers the right end. */
fun edgeVerdict(edge: Double, tolerance: Double): String =
    if (abs(edge) <= tolerance) "Level" else "${if (edge < 0) "Right" else "Left"} end low by ${Num.fmt(abs(edge), 1)}°"

val UNITS = listOf("Degrees", "Percent (rise per 100)", "1 in N (run per 1 rise)", "mm per metre")

/** A slope typed in any of [UNITS], as degrees. */
fun toDegrees(value: Double, unit: String): Double = when (unit) {
    UNITS[0] -> value
    UNITS[1] -> Math.toDegrees(atan(value / 100.0))
    UNITS[2] -> if (value == 0.0) fail("\"1 in 0\" is not a slope; for a flat surface type 0 degrees.") else Math.toDegrees(atan(1.0 / value))
    UNITS[3] -> Math.toDegrees(atan(value / 1000.0))
    else -> fail("Choose how the slope is given.")
}

fun buildSpec() = AppSpec(
    title = "Spirit Level",
    tagline = "Bubble level using sensors",
    fields = listOf(
        Field("value", "Slope", default = "2", help = "Use the level above, then \"Copy tilt to the slope box\", or type a slope from a plan."),
        Field("unit", "Slope is given as", FieldType.SELECT, UNITS[1], options = UNITS),
        Field("run", "Length along the slope's run (m)", default = "3", help = "For example the length of a drain pipe, a ramp or a floor."),
    ),
) { v ->
    val unit = v["unit"] ?: UNITS[0]
    val value = when (unit) {
        UNITS[0] -> Num.parse(v["value"], "the slope", 0.0, 89.9)
        UNITS[1] -> Num.parse(v["value"], "the slope", 0.0, 10_000.0)
        UNITS[2] -> Num.parse(v["value"], "N in \"1 in N\"", 0.0, 100_000.0)
        else -> Num.parse(v["value"], "the slope", 0.0, 1_000_000.0)
    }
    val run = Num.parse(v["run"], "the run length", 0.0, 10_000.0)
    val deg = toDegrees(value, unit)
    val t = tan(Math.toRadians(deg))
    val rise = run * t
    val slopeLen = sqrt(run * run + rise * rise)
    fun len(m: Double) = if (m < 1) "${Num.fmt(m * 100, 1)} cm" else "${Num.fmt(m, 3)} m"
    Output(
        items = listOf(
            "Angle" to "${Num.fmt(deg, 2)}°",
            "Grade" to Num.pct(t * 100, 2),
            "Ratio" to if (t == 0.0) "Level (no slope)" else "1 in ${Num.fmtSmart(Num.round(1 / t, 1))}",
            "Fall per metre" to "${Num.fmt(t * 1000, 1)} mm",
            "Rise over ${Num.fmtSmart(run)} m of run" to len(rise),
            "Length along the slope" to len(slopeLen),
        ),
        note = "Rise = run × tan(angle). For reference, a wheelchair ramp is usually limited to 1 in 12 (8.33%, 4.76°). " +
            "Phone sensors are good to about 0.1 to 0.5°; calibrate the level on a flat surface first, and check important work with a real spirit level.",
    )
}
