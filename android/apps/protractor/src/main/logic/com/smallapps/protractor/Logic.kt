package com.smallapps.protractor

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import kotlin.math.abs
import kotlin.math.acos
import kotlin.math.atan2
import kotlin.math.sqrt

/**
 * Direction of an arm from the vertex (vx, vy) to the point (px, py) on the screen, in degrees
 * counter-clockwise from pointing right, 0 <= a < 360 (screen y grows downwards, so it is flipped).
 */
fun armAngle(vx: Double, vy: Double, px: Double, py: Double): Double {
    val a = Math.toDegrees(atan2(vy - py, px - vx))
    return if (a < 0) a + 360.0 else a
}

/** The smaller angle between two arm directions, 0 to 180°. */
fun between(a: Double, b: Double): Double {
    val d = abs(a - b) % 360.0
    return if (d > 180.0) 360.0 - d else d
}

/** Which arm a touch at direction [touch] should move: 0 for the arm at [a], 1 for the arm at [b]. */
fun nearerArm(a: Double, b: Double, touch: Double): Int = if (between(a, touch) <= between(b, touch)) 0 else 1

/**
 * Angle of the phone's long edge from level, for measuring a real slope by laying the edge on it
 * (accelerometer x/y in m/s², screen facing you). 0 = level, 90 = upright. Null while shaking.
 */
fun edgeAngle(ax: Double, ay: Double, az: Double): Double? {
    val g = sqrt(ax * ax + ay * ay + az * az)
    if (g < 4.0 || g > 20.0) return null
    val inPlane = sqrt(ax * ax + ay * ay)
    if (inPlane < 0.5 * g) return null // lying flat: the screen's edge is not against anything
    return Math.toDegrees(atan2(abs(ay), abs(ax)))
}

data class Corner(val c: Double, val a: Double, val b: Double)

/** Angles of a triangle from its three sides (law of cosines); [c] is the angle opposite side c. */
fun angles(a: Double, b: Double, c: Double): Corner {
    if (a + b <= c || a + c <= b || b + c <= a) fail("These three lengths cannot make a triangle: each side must be shorter than the other two together.")
    fun ang(opp: Double, s1: Double, s2: Double) = Math.toDegrees(acos(((s1 * s1 + s2 * s2 - opp * opp) / (2 * s1 * s2)).coerceIn(-1.0, 1.0)))
    return Corner(ang(c, a, b), ang(a, b, c), ang(b, a, c))
}

fun buildSpec() = AppSpec(
    title = "Protractor",
    tagline = "Measure angles on screen",
    fields = listOf(
        Field("a", "Side A: along one wall from the corner", default = "1.2", help = "Any unit, the same for all three (m, ft, inches)."),
        Field("b", "Side B: along the other wall from the corner", default = "1.6"),
        Field("c", "Diagonal C: from the end of A to the end of B", default = "2.05"),
        Field("tol", "Counts as square within (°)", default = "0.5"),
    ),
) { v ->
    val a = Num.parse(v["a"], "side A", positive = true, max = 1e6)
    val b = Num.parse(v["b"], "side B", positive = true, max = 1e6)
    val c = Num.parse(v["c"], "diagonal C", positive = true, max = 1e6)
    val tol = Num.parse(v["tol"], "the tolerance", 0.0, 10.0)
    val k = angles(a, b, c)
    val square = sqrt(a * a + b * b)
    val off = k.c - 90.0
    val verdict = when {
        abs(off) <= tol -> "Square (within ${Num.fmtSmart(tol)}°)"
        off > 0 -> "Wider than square by ${Num.fmt(off, 2)}°"
        else -> "Tighter than square by ${Num.fmt(-off, 2)}°"
    }
    Output(
        items = listOf(
            "Corner angle (between A and B)" to "${Num.fmt(k.c, 2)}°",
            "Check" to verdict,
            "Diagonal for an exact 90°" to Num.fmtSmart(Num.round(square, 3)),
            "Your diagonal is" to (if (abs(c - square) < 0.0005) "The 90° length" else if (c > square) "${Num.fmtSmart(Num.round(c - square, 3))} longer" else "${Num.fmtSmart(Num.round(square - c, 3))} shorter"),
            "Other two angles" to "${Num.fmt(k.a, 2)}° (at the end of B) and ${Num.fmt(k.b, 2)}° (at the end of A)",
        ),
        note = "For tiles, walls and frames: measure A and B from the corner, then the diagonal between their ends. " +
            "3, 4 and 5 (or 0.9, 1.2 and 1.5 m) make exactly 90°. The on-screen protractor above measures small objects laid on the screen; " +
            "\"Phone edge\" mode reads a slope you lay the phone's edge against.",
    )
}
