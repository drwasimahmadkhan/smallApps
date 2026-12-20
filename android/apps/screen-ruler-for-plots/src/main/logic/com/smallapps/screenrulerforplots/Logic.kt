package com.smallapps.screenrulerforplots

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import kotlin.math.abs
import kotlin.math.hypot
import kotlin.math.sqrt

const val SQFT_PER_M2 = 10.763910416709722 // 1 m = 3.28084 ft (0.3048 m per ft, exact)
const val FT_PER_M = 1 / 0.3048

val MARLA = listOf("225 sq ft (most housing societies)", "250 sq ft", "272.25 sq ft (revenue record)")
val MODES = listOf("Corner points (x, y)", "Four sides and one diagonal")
val UNITS = listOf("metres", "feet")

data class P(val x: Double, val y: Double)

private val GROUPED = Regex("""^-?\d{1,3}(,\d{3})+(\.\d+)?$""")

/** A number that is never silently misread: "1,5" is refused instead of becoming 15. */
fun num(s: String, label: String, min: Double = 0.0, max: Double = 1e6): Double {
    val t = s.trim()
    if (t.contains(",") && !GROUPED.matches(t)) fail("$label: \"$t\" is not a number. Use a dot for decimals, like 1.5.")
    return Num.parse(t, label, min = min, max = max)
}

/** "12.5, 40" per line, in the same screen units as the scale bar (pixels or mm). */
fun parsePoints(text: String?): List<P> {
    val pts = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = line.split(Regex("""\s*[,;]\s*|\s+""")).filter { it.isNotEmpty() }
        if (p.size != 2) fail("Corner ${i + 1}: write x, y like \"120, 45\" (two numbers measured on the screen).")
        P(num(p[0], "x of corner ${i + 1}"), num(p[1], "y of corner ${i + 1}"))
    }
    if (pts.size < 3) fail("Mark at least 3 corners of the plot, one per line, going round the edge in order.")
    if (pts.size > 50) fail("Use 50 corners or fewer.")
    return pts
}

/** Shoelace formula: area of a simple polygon (corners in order). */
fun polygonArea(p: List<P>): Double = abs(p.indices.sumOf { i -> val a = p[i]; val b = p[(i + 1) % p.size]; a.x * b.y - b.x * a.y }) / 2

private fun cross(o: P, a: P, b: P) = (a.x - o.x) * (b.y - o.y) - (a.y - o.y) * (b.x - o.x)

/** True if two non-neighbouring edges cross (corners were entered out of order). */
fun selfCrossing(p: List<P>): Boolean {
    val n = p.size
    for (i in 0 until n) for (j in i + 1 until n) {
        if (j == i + 1 || (i == 0 && j == n - 1)) continue
        val a = p[i]; val b = p[(i + 1) % n]; val c = p[j]; val d = p[(j + 1) % n]
        val d1 = cross(c, d, a); val d2 = cross(c, d, b); val d3 = cross(a, b, c); val d4 = cross(a, b, d)
        if (((d1 > 0 && d2 < 0) || (d1 < 0 && d2 > 0)) && ((d3 > 0 && d4 < 0) || (d3 < 0 && d4 > 0))) return true
    }
    return false
}

/** Heron's formula; fails when the three lengths cannot make a triangle. */
fun triangle(a: Double, b: Double, c: Double, which: String): Double {
    val s = (a + b + c) / 2
    val q = s * (s - a) * (s - b) * (s - c)
    if (q <= 0) fail("The sides and diagonal do not fit together ($which triangle). Check the measurements and which corners the diagonal joins.")
    return sqrt(q)
}

fun buildSpec() = AppSpec(
    title = "Screen Ruler for Plots",
    tagline = "Measure plot sizes on maps",
    fields = listOf(
        Field("mode", "What you measured", FieldType.SELECT, MODES[0], options = MODES),
        Field("barScreen", "Scale bar on the screen (pixels or mm)", default = "80",
            help = "Zoom the map until the plot fills the screen, then measure the map's scale bar with the same ruler or pixel counter."),
        Field("barReal", "Scale bar says", default = "20"),
        Field("unit", "Scale bar unit", FieldType.SELECT, UNITS[0], options = UNITS),
        Field("points", "Corner points (x, y), in order round the plot", FieldType.MULTILINE, "100, 100\n172, 100\n172, 280\n100, 280",
            help = "For \"corner points\": positions on a screenshot, read with any photo editor that shows the pointer position, or measured in mm from the screen's left and top edges."),
        Field("sides", "Sides AB, BC, CD, DA and diagonal AC (screen units)", FieldType.TEXT, "", help = "For \"four sides\": five lengths, like 72, 180, 72, 180, 193.8."),
        Field("marla", "Marla size", FieldType.SELECT, MARLA[0], options = MARLA),
    ),
) { v ->
    val barScreen = num(v["barScreen"].orEmpty(), "Scale bar on the screen")
    val barReal = num(v["barReal"].orEmpty(), "Scale bar distance", max = 1e5)
    if (barScreen <= 0 || barReal <= 0) fail("Enter both scale bar lengths, like 80 pixels on the screen = 20 metres.")
    val toMetres = barReal / barScreen * if (v["unit"] == "feet") 0.3048 else 1.0 // metres per screen unit
    val marla = when (v["marla"]) { MARLA[1] -> 250.0; MARLA[2] -> 272.25; else -> 225.0 }
    val sidesMode = v["mode"] == MODES[1]
    val sides: List<Pair<String, Double>>
    val areaScreen: Double
    if (sidesMode) {
        val p = v["sides"].orEmpty().split(Regex("""\s*[,;]\s*|\s+""")).filter { it.isNotEmpty() }
        if (p.size != 5) fail("Enter five lengths: sides AB, BC, CD, DA, then the diagonal AC, like 72, 180, 72, 180, 193.8.")
        val l = p.mapIndexed { i, t -> num(t, listOf("AB", "BC", "CD", "DA", "Diagonal AC")[i]) }
        if (l.any { it <= 0 }) fail("Every side and the diagonal must be longer than 0.")
        areaScreen = triangle(l[0], l[1], l[4], "ABC") + triangle(l[2], l[3], l[4], "ACD")
        sides = listOf("AB", "BC", "CD", "DA").mapIndexed { i, n -> n to l[i] }
    } else {
        val pts = parsePoints(v["points"])
        if (selfCrossing(pts)) fail("The plot's edges cross each other. List the corners in order going round the plot.")
        areaScreen = polygonArea(pts)
        sides = pts.indices.map { i -> val a = pts[i]; val b = pts[(i + 1) % pts.size]; "${i + 1}-${(i + 1) % pts.size + 1}" to hypot(b.x - a.x, b.y - a.y) }
    }
    val m2 = areaScreen * toMetres * toMetres
    if (m2 < 1e-6) fail("The corners are all in a line, so the plot has no area.")
    if (m2 > 1e8) fail("That is over 100 square km. Check the scale bar numbers.")
    val sqft = m2 * SQFT_PER_M2
    val perimeter = sides.sumOf { it.second } * toMetres
    Output(
        items = listOf(
            "Area" to "${Num.fmt(sqft, 0)} sq ft (${Num.fmt(m2, 1)} sq m)",
            "Marla" to "${Num.fmt(sqft / marla, 2)} marla of ${Num.fmtSmart(marla)} sq ft",
            "Kanal" to "${Num.fmt(sqft / marla / 20, 2)} kanal (20 marla each)",
            "Square yards" to "${Num.fmt(sqft / 9, 0)} sq yd",
            "Acres" to "${Num.fmt(sqft / 43560, 3)} acres",
            "Perimeter" to "${Num.fmt(perimeter * FT_PER_M, 0)} ft (${Num.fmt(perimeter, 1)} m)",
            "Scale" to "1 screen unit = ${Num.fmtSmart(toMetres * FT_PER_M, 3)} ft",
        ),
        columns = listOf("Side", "On screen", "Feet", "Metres"),
        rows = sides.map { (n, len) -> listOf(n, Num.fmtSmart(len, 1), Num.fmt(len * toMetres * FT_PER_M, 1), Num.fmt(len * toMetres, 2)) },
        note = "Accuracy depends on the map and your measuring: a 1 mm slip on a small screen can be a metre or more on the ground. " +
            "Satellite images can be offset or tilted. Use this to estimate; for buying, selling or boundaries, get a measurement from the patwari or a licensed surveyor.",
    )
}
