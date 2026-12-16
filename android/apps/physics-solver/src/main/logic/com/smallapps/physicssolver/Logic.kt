package com.smallapps.physicssolver

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import kotlin.math.abs
import kotlin.math.pow

data class Sym(val name: String, val meaning: String, val unit: String)

/** result = c * product(x_i ^ e_i). syms[0] is the result. */
class Formula(val title: String, val c: Double, val syms: List<Sym>, val exps: List<Double>) {
    fun solve(known: Map<String, Double>): Pair<Sym, Double> {
        val missing = syms.filter { it.name !in known }
        if (missing.size != 1) fail(if (missing.isEmpty()) "Leave one quantity out so it can be worked out." else "Give all but one of: ${syms.joinToString { it.name }}. Missing: ${missing.joinToString { it.name }}.")
        val u = missing[0]
        if (u == syms[0]) return u to c * syms.drop(1).mapIndexed { i, s -> known[s.name]!!.pow(exps[i]) }.fold(1.0) { a, b -> a * b }
        val j = syms.indexOf(u) - 1
        val rest = syms.drop(1).mapIndexed { i, s -> if (i == j) 1.0 else known[s.name]!!.pow(exps[i]) }.fold(1.0) { a, b -> a * b }
        return u to (known[syms[0].name]!! / (c * rest)).pow(1 / exps[j])
    }
}

val FORMULAS = listOf(
    Formula("Ohm's law: V = I × R", 1.0, listOf(Sym("V", "voltage", "V"), Sym("I", "current", "A"), Sym("R", "resistance", "Ω")), listOf(1.0, 1.0)),
    Formula("Electric power: P = V × I", 1.0, listOf(Sym("P", "power", "W"), Sym("V", "voltage", "V"), Sym("I", "current", "A")), listOf(1.0, 1.0)),
    Formula("Newton's 2nd law: F = m × a", 1.0, listOf(Sym("F", "force", "N"), Sym("m", "mass", "kg"), Sym("a", "acceleration", "m/s²")), listOf(1.0, 1.0)),
    Formula("Speed: v = d ÷ t", 1.0, listOf(Sym("v", "speed", "m/s"), Sym("d", "distance", "m"), Sym("t", "time", "s")), listOf(1.0, -1.0)),
    Formula("Density: ρ = m ÷ V", 1.0, listOf(Sym("rho", "density", "kg/m³"), Sym("m", "mass", "kg"), Sym("V", "volume", "m³")), listOf(1.0, -1.0)),
    Formula("Pressure: P = F ÷ A", 1.0, listOf(Sym("P", "pressure", "Pa"), Sym("F", "force", "N"), Sym("A", "area", "m²")), listOf(1.0, -1.0)),
    Formula("Work: W = F × d", 1.0, listOf(Sym("W", "work", "J"), Sym("F", "force", "N"), Sym("d", "distance", "m")), listOf(1.0, 1.0)),
    Formula("Power: P = W ÷ t", 1.0, listOf(Sym("P", "power", "W"), Sym("W", "work", "J"), Sym("t", "time", "s")), listOf(1.0, -1.0)),
    Formula("Kinetic energy: KE = ½ m v²", 0.5, listOf(Sym("KE", "kinetic energy", "J"), Sym("m", "mass", "kg"), Sym("v", "speed", "m/s")), listOf(1.0, 2.0)),
    Formula("Potential energy: PE = m g h (g = 9.81)", 9.81, listOf(Sym("PE", "potential energy", "J"), Sym("m", "mass", "kg"), Sym("h", "height", "m")), listOf(1.0, 1.0)),
    Formula("Momentum: p = m × v", 1.0, listOf(Sym("p", "momentum", "kg·m/s"), Sym("m", "mass", "kg"), Sym("v", "velocity", "m/s")), listOf(1.0, 1.0)),
    Formula("Waves: v = f × λ", 1.0, listOf(Sym("v", "wave speed", "m/s"), Sym("f", "frequency", "Hz"), Sym("lambda", "wavelength", "m")), listOf(1.0, 1.0)),
    Formula("Weight: W = m × g (g = 9.81)", 9.81, listOf(Sym("W", "weight", "N"), Sym("m", "mass", "kg")), listOf(1.0)),
    Formula("Charge: Q = I × t", 1.0, listOf(Sym("Q", "charge", "C"), Sym("I", "current", "A"), Sym("t", "time", "s")), listOf(1.0, 1.0)),
    Formula("Frequency: f = 1 ÷ T", 1.0, listOf(Sym("f", "frequency", "Hz"), Sym("T", "period", "s")), listOf(-1.0)),
)

/** "m = 2, a = 9.8" -> map, matching names to the formula's symbols (case-insensitive when unambiguous). */
fun parseKnown(text: String?, f: Formula): Map<String, Double> {
    val out = linkedMapOf<String, Double>()
    text.orEmpty().split(",", ";", "\n").map { it.trim() }.filter { it.isNotEmpty() }.forEach { part ->
        val p = part.split("=").map { it.trim() }
        if (p.size != 2 || p[0].isEmpty()) fail("Write values like \"m = 2, a = 9.8\".")
        val s = f.syms.firstOrNull { it.name == p[0] } ?: f.syms.filter { it.name.equals(p[0], true) }.singleOrNull()
            ?: fail("\"${p[0]}\" is not in this formula. Use: ${f.syms.joinToString { it.name }}.")
        if (s.name in out) fail("${s.name} is given twice.")
        out[s.name] = Num.parse(p[1], s.meaning, positive = true, max = 1e100)
    }
    return out
}

fun buildSpec() = AppSpec(
    title = "Physics Solver",
    tagline = "Basic physics formulas solved",
    fields = listOf(
        Field("f", "Formula", FieldType.SELECT, FORMULAS[2].title, FORMULAS.map { it.title }),
        Field("known", "Values you know (SI units)", FieldType.TEXT, "m = 12, a = 2.5", help = "Leave out the one you want. Separate with commas."),
    ),
) { v ->
    val f = FORMULAS.firstOrNull { it.title == v["f"] } ?: FORMULAS[0]
    val known = parseKnown(v["known"], f)
    val (u, x) = f.solve(known)
    if (x.isNaN() || x.isInfinite() || abs(x) > 1e300) fail("These values don't give a real answer.")
    val all = known + (u.name to x)
    val check = f.c * f.syms.drop(1).mapIndexed { i, s -> all[s.name]!!.pow(f.exps[i]) }.fold(1.0) { a, b -> a * b }
    Output(
        items = listOf(
            "${u.name} (${u.meaning})" to "${Num.fmtSmart(x, 6)} ${u.unit}",
            "Formula used" to f.title,
            "Check: ${f.syms[0].name} from all values" to "${Num.fmtSmart(check, 6)} ${f.syms[0].unit}",
        ),
        columns = listOf("Symbol", "Meaning", "Value", "Unit"),
        rows = f.syms.map { s -> listOf(s.name, s.meaning, Num.fmtSmart(known[s.name] ?: x, 6), s.unit) },
    )
}
