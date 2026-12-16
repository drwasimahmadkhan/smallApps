package com.smallapps.equationsolvermobile

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import kotlin.math.sqrt

fun linear(a: Double, b: Double): String = when {
    a != 0.0 -> "x = " + Num.fmtSmart(-b / a, 8)
    b == 0.0 -> "Every x is a solution"
    else -> "No solution"
}

/** Roots of ax² + bx + c = 0, with complex roots shown as p ± qi. */
fun quadratic(a: Double, b: Double, c: Double): List<String> {
    if (a == 0.0) return listOf(linear(b, c))
    val d = b * b - 4 * a * c
    return when {
        d > 0 -> { val s = sqrt(d); val q = -0.5 * (b + Math.copySign(s, b)); listOf(q / a, c / q).sorted().map { "x = " + Num.fmtSmart(it, 8) } }
        d == 0.0 -> listOf("x = " + Num.fmtSmart(-b / (2 * a), 8) + " (double root)")
        else -> { val p = -b / (2 * a); val q = sqrt(-d) / (2 * Math.abs(a)); listOf("x = ${Num.fmtSmart(p, 8)} ± ${Num.fmtSmart(q, 8)}i") }
    }
}

fun buildSpec() = AppSpec(
    title = "Equation Solver (mobile)",
    tagline = "Linear and quadratic",
    fields = listOf(
        Field("type", "Equation", FieldType.SELECT, "ax² + bx + c = 0", listOf("ax² + bx + c = 0", "ax + b = 0")),
        Field("a", "a", default = "1"), Field("b", "b", default = "-5"), Field("c", "c (quadratic only)", default = "6"),
    ),
) { v ->
    val a = Num.parse(v["a"], "a", min = -1e12, max = 1e12); val b = Num.parse(v["b"], "b", min = -1e12, max = 1e12)
    if (v["type"] == "ax + b = 0") Output(items = listOf(
        "Answer" to linear(a, b),
        "Equation" to "${Num.fmtSmart(a, 8)}x + ${Num.fmtSmart(b, 8)} = 0",
        "Check" to if (a != 0.0) "${Num.fmtSmart(a, 8)} × ${Num.fmtSmart(-b / a, 8)} + ${Num.fmtSmart(b, 8)} = 0" else "—",
    ))
    else {
        val c = Num.parse(v["c"], "c", min = -1e12, max = 1e12); val d = b * b - 4 * a * c
        val items = quadratic(a, b, c).mapIndexed { i, r -> (if (i == 0) "Answer" else "and") to r }.toMutableList()
        if (a != 0.0) {
            items += "Discriminant (b² − 4ac)" to Num.fmtSmart(d, 8)
            items += "Vertex" to "(${Num.fmtSmart(-b / (2 * a), 6)}, ${Num.fmtSmart(c - b * b / (4 * a), 6)})"
            items += "Parabola opens" to if (a > 0) "Upward (vertex is the lowest point)" else "Downward (vertex is the highest point)"
            items += "Sum and product of roots" to "${Num.fmtSmart(-b / a, 6)} and ${Num.fmtSmart(c / a, 6)}"
        }
        Output(items = items)
    }
}
