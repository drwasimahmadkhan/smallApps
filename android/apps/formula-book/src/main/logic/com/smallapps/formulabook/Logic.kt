package com.smallapps.formulabook

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.util.Locale
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.pow
import kotlin.math.sqrt

/** One input of a formula: what it stands for and the values that make sense. */
data class Var(val meaning: String, val min: Double = -1e9, val max: Double = 1e9, val positive: Boolean = false)

/** A formula from the book: its equation, the inputs it takes (a, b, c in order), and how to solve it. */
class Formula(val subject: String, val name: String, val equation: String, val vars: List<Var>, val solve: (List<Double>) -> List<Pair<String, String>>)

/** Readable number: commas, up to 4 decimals, and scientific form for very small or very large values (so they never show as 0). */
fun show(x: Double): String {
    if (x.isNaN() || x.isInfinite()) fail("The answer is too large to show. Use smaller values.")
    if (x == 0.0) return "0"
    if (abs(x) < 1e-4 || abs(x) >= 1e12) return String.format(Locale.US, "%.4e", x).replace("e", " × 10^").replace("^+", "^").replace("^0", "^").replace("^-0", "^-")
    return Num.fmtSmart(x, 4)
}

const val G = 9.8

val BOOK: List<Formula> = listOf(
    Formula("Math", "Quadratic equation roots", "x = (−b ± √(b² − 4ac)) / 2a", listOf(Var("a: number with x²"), Var("b: number with x"), Var("c: constant"))) { (a, b, c) ->
        if (a == 0.0) {
            if (b == 0.0) fail("With a = 0 and b = 0 there is no x to find. Enter a non-zero a.")
            listOf("Answer" to "x = ${show(-c / b)}", "Note" to "a = 0, so this is the straight line bx + c = 0")
        } else {
            val d = b * b - 4 * a * c
            val roots = when {
                d > 0 -> listOf((-b + sqrt(d)) / (2 * a), (-b - sqrt(d)) / (2 * a)).sortedDescending().let { "x = ${show(it[0])} or x = ${show(it[1])}" }
                d == 0.0 -> "x = ${show(-b / (2 * a))} (one repeated root)"
                else -> "x = ${show(-b / (2 * a))} ± ${show(sqrt(-d) / abs(2 * a))}i (no real roots)"
            }
            listOf("Answer" to roots, "Discriminant b² − 4ac" to show(d))
        }
    },
    Formula("Math", "Area of a circle", "A = πr²,  C = 2πr", listOf(Var("a: radius r", min = 0.0))) { (r) ->
        listOf("Answer" to "A = ${show(PI * r * r)} square units", "Circumference" to show(2 * PI * r), "Diameter" to show(2 * r))
    },
    Formula("Math", "Hypotenuse (Pythagoras)", "c = √(a² + b²)", listOf(Var("a: one side", positive = true), Var("b: other side", positive = true))) { (a, b) ->
        listOf("Answer" to "c = ${show(sqrt(a * a + b * b))}", "a² + b²" to show(a * a + b * b))
    },
    Formula("Math", "Area of a triangle (Heron)", "s = (a + b + c) / 2,  A = √(s(s − a)(s − b)(s − c))",
        listOf(Var("a: side 1", positive = true), Var("b: side 2", positive = true), Var("c: side 3", positive = true))) { (a, b, c) ->
        if (a + b <= c || a + c <= b || b + c <= a) fail("These sides cannot make a triangle: any two sides must add up to more than the third.")
        val s = (a + b + c) / 2
        listOf("Answer" to "A = ${show(sqrt(s * (s - a) * (s - b) * (s - c)))} square units", "Half perimeter s" to show(s), "Perimeter" to show(a + b + c))
    },
    Formula("Math", "Volume of a cylinder", "V = πr²h", listOf(Var("a: radius r", min = 0.0), Var("b: height h", min = 0.0))) { (r, h) ->
        listOf("Answer" to "V = ${show(PI * r * r * h)} cubic units", "Curved surface 2πrh" to show(2 * PI * r * h), "Total surface 2πr(r + h)" to show(2 * PI * r * (r + h)))
    },
    Formula("Math", "Volume of a sphere", "V = 4/3 πr³,  S = 4πr²", listOf(Var("a: radius r", min = 0.0, max = 1e6))) { (r) ->
        listOf("Answer" to "V = ${show(4.0 / 3 * PI * r.pow(3))} cubic units", "Surface area" to show(4 * PI * r * r))
    },
    Formula("Math", "Simple interest", "SI = P × R × T / 100", listOf(Var("a: principal P (Rs)", min = 0.0), Var("b: rate R (% a year)", min = 0.0, max = 1000.0), Var("c: time T (years)", min = 0.0, max = 1000.0))) { (p, r, t) ->
        val si = p * r * t / 100
        listOf("Answer" to "SI = Rs ${show(si)}", "Amount P + SI" to "Rs ${show(p + si)}")
    },
    Formula("Math", "Compound interest (yearly)", "A = P(1 + R/100)^T", listOf(Var("a: principal P (Rs)", min = 0.0), Var("b: rate R (% a year)", min = 0.0, max = 100.0), Var("c: time T (years)", min = 0.0, max = 200.0))) { (p, r, t) ->
        val a = p * (1 + r / 100).pow(t)
        listOf("Answer" to "A = Rs ${show(a)}", "Interest earned" to "Rs ${show(a - p)}")
    },
    Formula("Physics", "Speed", "v = d / t", listOf(Var("a: distance d (m)", min = 0.0), Var("b: time t (s)", positive = true))) { (d, t) ->
        listOf("Answer" to "v = ${show(d / t)} m/s", "In km/h (× 3.6)" to show(d / t * 3.6))
    },
    Formula("Physics", "First equation of motion", "v = u + at", listOf(Var("a: initial velocity u (m/s)"), Var("b: acceleration a (m/s²)"), Var("c: time t (s)", min = 0.0))) { (u, a, t) ->
        listOf("Answer" to "v = ${show(u + a * t)} m/s", "Change in velocity at" to show(a * t))
    },
    Formula("Physics", "Second equation of motion", "s = ut + ½at²", listOf(Var("a: initial velocity u (m/s)"), Var("b: acceleration a (m/s²)"), Var("c: time t (s)", min = 0.0))) { (u, a, t) ->
        listOf("Answer" to "s = ${show(u * t + 0.5 * a * t * t)} m", "Final velocity v = u + at" to "${show(u + a * t)} m/s")
    },
    Formula("Physics", "Newton's second law", "F = ma", listOf(Var("a: mass m (kg)", min = 0.0), Var("b: acceleration a (m/s²)"))) { (m, a) ->
        listOf("Answer" to "F = ${show(m * a)} N", "Weight of this mass (mg)" to "${show(m * G)} N")
    },
    Formula("Physics", "Kinetic energy", "KE = ½mv²", listOf(Var("a: mass m (kg)", min = 0.0), Var("b: velocity v (m/s)"))) { (m, v) ->
        listOf("Answer" to "KE = ${show(0.5 * m * v * v)} J", "Momentum p = mv" to "${show(m * v)} kg·m/s")
    },
    Formula("Physics", "Potential energy", "PE = mgh  (g = 9.8 m/s²)", listOf(Var("a: mass m (kg)", min = 0.0), Var("b: height h (m)"))) { (m, h) ->
        listOf("Answer" to "PE = ${show(m * G * h)} J", "Speed if dropped from h, √(2gh)" to if (h >= 0) "${show(sqrt(2 * G * h))} m/s" else "—")
    },
    Formula("Physics", "Ohm's law and power", "V = IR,  P = VI", listOf(Var("a: current I (A)"), Var("b: resistance R (Ω)", min = 0.0))) { (i, r) ->
        val v = i * r
        listOf("Answer" to "V = ${show(v)} V", "Power P = VI" to "${show(v * i)} W")
    },
    Formula("Physics", "Density", "ρ = m / V", listOf(Var("a: mass m (kg)", min = 0.0), Var("b: volume V (m³)", positive = true))) { (m, vol) ->
        listOf("Answer" to "ρ = ${show(m / vol)} kg/m³", "Floats in water (1000 kg/m³)?" to if (m / vol < 1000) "Yes" else "No")
    },
    Formula("Physics", "Pressure", "P = F / A", listOf(Var("a: force F (N)", min = 0.0), Var("b: area A (m²)", positive = true))) { (f, a) ->
        listOf("Answer" to "P = ${show(f / a)} Pa", "In kPa" to show(f / a / 1000))
    },
)

private val LETTERS = listOf("a", "b", "c")

fun solve(name: String, values: Map<String, String>): Pair<Formula, List<Pair<String, String>>> {
    val f = BOOK.firstOrNull { it.name == name } ?: fail("Pick a formula from the list.")
    val nums = f.vars.mapIndexed { i, v ->
        val id = LETTERS[i]
        Num.parse(values[id], "Value $id (${v.meaning.substringAfter(": ").substringBefore(" (")})", min = v.min, max = v.max, positive = v.positive)
    }
    return f to f.solve(nums)
}

fun buildSpec() = AppSpec(
    title = "Formula Book",
    tagline = "Math and physics formulas",
    fields = listOf(
        Field("f", "Formula", FieldType.SELECT, BOOK[0].name, BOOK.map { it.name }),
        Field("a", "Value a", default = "1"),
        Field("b", "Value b", default = "-5"),
        Field("c", "Value c", default = "6", help = "The result shows what a, b and c stand for in the chosen formula. Physics uses SI units."),
    ),
) { v ->
    val (f, res) = solve(v["f"].orEmpty(), v)
    val used = f.vars.mapIndexed { i, x -> "${LETTERS[i]} = ${x.meaning.substringAfter(": ")}" }
    Output(
        items = listOf("Formula" to f.equation, "Where" to used.joinToString("; ")) + res,
        columns = listOf("Subject", "Formula", "Equation", "Inputs"),
        rows = BOOK.map { listOf(it.subject, it.name, it.equation, it.vars.joinToString("; ") { x -> x.meaning }) },
        note = "Inputs not used by the chosen formula are ignored. Very small or very large answers are shown as × 10^ powers.",
    )
}
