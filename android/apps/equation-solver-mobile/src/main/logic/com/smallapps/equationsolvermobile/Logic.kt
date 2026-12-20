package com.smallapps.equationsolvermobile

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output

import kotlin.math.abs
import kotlin.math.sqrt

private fun n(x: Double) = Num.fmtSmart(x, 8)

/** "x² − 5x + 6 = 0" from the coefficients, highest power first, leaving out zero terms and 1s. */
fun equation(coefs: List<Double>): String {
    val syms = listOf("x²", "x", "").takeLast(coefs.size)
    val sb = StringBuilder()
    coefs.forEachIndexed { i, c ->
        if (c == 0.0) return@forEachIndexed
        val mag = if (abs(c) == 1.0 && syms[i].isNotEmpty()) "" else n(abs(c))
        sb.append(if (sb.isEmpty()) (if (c < 0) "−" else "") else (if (c < 0) " − " else " + ")).append(mag).append(syms[i])
    }
    return (if (sb.isEmpty()) "0" else sb.toString()) + " = 0"
}

private fun paren(x: Double) = if (x < 0) "(−${n(-x)})" else n(x)

fun linear(a: Double, b: Double): String = when {
    a != 0.0 -> "x = " + n(-b / a)
    b == 0.0 -> "Every x is a solution"
    else -> "No solution"
}

/** b² − 4ac, set to exactly 0 when it is only rounding noise (|D| within 1e-12 of the size of b² and 4ac). */
fun discriminant(a: Double, b: Double, c: Double): Double {
    val d = b * b - 4 * a * c
    return if (abs(d) <= 1e-12 * maxOf(b * b, abs(4 * a * c))) 0.0 else d
}

/** Roots of ax² + bx + c = 0, with complex roots shown as p ± qi. */
fun quadratic(a: Double, b: Double, c: Double): List<String> {
    if (a == 0.0) return listOf(linear(b, c))
    val d = discriminant(a, b, c)
    return when {
        // Numerically stable form: q = -(b + sign(b)·√D) / 2, roots q / a and c / q.
        d > 0 -> { val s = sqrt(d); val q = -0.5 * (b + Math.copySign(s, b)); listOf(q / a, c / q).sorted().map { "x = " + n(it) } }
        d == 0.0 -> listOf("x = " + n(-b / (2 * a)) + " (double root)")
        else -> { val p = -b / (2 * a); val q = sqrt(-d) / (2 * abs(a)); listOf("x = ${n(p)} ± ${n(q)}i") }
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
    if (v["type"] == "ax + b = 0") {
        val items = mutableListOf("Answer" to linear(a, b), "Equation" to equation(listOf(a, b)))
        if (a != 0.0) items += "Check" to "${n(a)} × ${paren(-b / a)} ${if (b < 0) "−" else "+"} ${n(abs(b))} = 0"
        else items += "Why" to if (b == 0.0) "0 = 0 is true whatever x is" else "${n(b)} = 0 is never true"
        Output(items = items)
    } else {
        val c = Num.parse(v["c"], "c", min = -1e12, max = 1e12); val d = discriminant(a, b, c)
        val items = quadratic(a, b, c).mapIndexed { i, r -> (if (i == 0) "Answer" else "and") to r }.toMutableList()
        items += "Equation" to equation(listOf(a, b, c))
        if (a != 0.0) {
            items += "Discriminant (b² − 4ac)" to n(d) + when { d > 0 -> ", two real roots"; d == 0.0 -> ", one repeated root"; else -> ", no real roots (complex pair)" }
            items += "Vertex" to "(${Num.fmtSmart(-b / (2 * a), 6)}, ${Num.fmtSmart(c - b * b / (4 * a), 6)})"
            items += "Parabola opens" to if (a > 0) "Upward (vertex is the lowest point)" else "Downward (vertex is the highest point)"
            items += "Sum and product of roots" to "${Num.fmtSmart(-b / a, 6)} and ${Num.fmtSmart(c / a, 6)}"
        } else items += "Note" to "a is 0, so this is the linear equation bx + c = 0"
        Output(items = items)
    }
}
