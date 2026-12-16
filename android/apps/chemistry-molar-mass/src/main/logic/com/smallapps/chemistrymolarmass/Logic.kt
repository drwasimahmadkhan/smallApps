package com.smallapps.chemistrymolarmass

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

/** Standard atomic weights (IUPAC, conventional values), g/mol. */
val ELEMENTS = mapOf(
    "H" to 1.008, "He" to 4.0026, "Li" to 6.94, "Be" to 9.0122, "B" to 10.81, "C" to 12.011, "N" to 14.007, "O" to 15.999, "F" to 18.998, "Ne" to 20.180,
    "Na" to 22.990, "Mg" to 24.305, "Al" to 26.982, "Si" to 28.085, "P" to 30.974, "S" to 32.06, "Cl" to 35.45, "Ar" to 39.95, "K" to 39.098, "Ca" to 40.078,
    "Sc" to 44.956, "Ti" to 47.867, "V" to 50.942, "Cr" to 51.996, "Mn" to 54.938, "Fe" to 55.845, "Co" to 58.933, "Ni" to 58.693, "Cu" to 63.546, "Zn" to 65.38,
    "Ga" to 69.723, "Ge" to 72.630, "As" to 74.922, "Se" to 78.971, "Br" to 79.904, "Kr" to 83.798, "Rb" to 85.468, "Sr" to 87.62, "Y" to 88.906, "Zr" to 91.224,
    "Nb" to 92.906, "Mo" to 95.95, "Ag" to 107.87, "Cd" to 112.41, "In" to 114.82, "Sn" to 118.71, "Sb" to 121.76, "Te" to 127.60, "I" to 126.90, "Xe" to 131.29,
    "Cs" to 132.91, "Ba" to 137.33, "La" to 138.91, "Ce" to 140.12, "W" to 183.84, "Pt" to 195.08, "Au" to 196.97, "Hg" to 200.59, "Pb" to 207.2, "Bi" to 208.98,
    "Ra" to 226.0, "U" to 238.03,
)

/** Parses formulas like H2O, Ca(OH)2, CuSO4·5H2O or CuSO4.5H2O into element counts. */
fun parseFormula(formula: String): Map<String, Int> {
    val total = mutableMapOf<String, Int>()
    for (part in formula.replace(" ", "").split('·', '.', '*').filter { it.isNotEmpty() }) {
        val lead = Regex("""^(\d+)""").find(part)
        val mult = lead?.value?.toInt() ?: 1
        val body = part.substring(lead?.value?.length ?: 0)
        if (body.isEmpty()) fail("\"$part\" has a number but no elements.")
        parseGroup(body).forEach { (el, n) -> total[el] = (total[el] ?: 0) + n * mult }
    }
    if (total.isEmpty()) fail("Enter a formula such as H2O.")
    return total
}

private fun parseGroup(s: String): Map<String, Int> {
    val stack = ArrayDeque<MutableMap<String, Int>>().apply { addLast(mutableMapOf()) }
    var i = 0
    fun number(): Int { val st = i; while (i < s.length && s[i].isDigit()) i++; return if (i > st) s.substring(st, i).toInt() else 1 }
    while (i < s.length) {
        val c = s[i]
        when {
            c == '(' || c == '[' -> { stack.addLast(mutableMapOf()); i++ }
            c == ')' || c == ']' -> {
                if (stack.size < 2) fail("A closing bracket has no opening bracket.")
                i++; val n = number(); val top = stack.removeLast()
                top.forEach { (el, k) -> stack.last()[el] = (stack.last()[el] ?: 0) + k * n }
            }
            c.isUpperCase() -> {
                var j = i + 1; while (j < s.length && s[j].isLowerCase()) j++
                val el = s.substring(i, j); if (el !in ELEMENTS) fail("\"$el\" is not an element this app knows. Check capital letters, e.g. Co vs CO.")
                i = j; val n = number(); stack.last()[el] = (stack.last()[el] ?: 0) + n
            }
            else -> fail("Unexpected \"$c\" in the formula.")
        }
    }
    if (stack.size != 1) fail("A bracket is not closed.")
    return stack.last()
}

fun molarMass(counts: Map<String, Int>) = counts.entries.sumOf { ELEMENTS[it.key]!! * it.value }

fun buildSpec() = AppSpec(
    title = "Chemistry Molar Mass",
    tagline = "Molar mass from formula",
    fields = listOf(
        Field("f", "Chemical formula", FieldType.TEXT, "CuSO4·5H2O", help = "Case matters: Co is cobalt, CO is carbon monoxide."),
        Field("g", "Mass you have in grams (optional)", default = ""),
    ),
) { v ->
    val counts = parseFormula(v["f"].orEmpty())
    val m = molarMass(counts)
    val items = mutableListOf("Molar mass" to "${Num.fmt(m, 3)} g/mol")
    v["g"]?.takeIf { it.isNotBlank() }?.let { items += "Moles" to Num.fmtSmart(Num.parse(it, "Mass", positive = true) / m, 6) }
    Output(items = items, columns = listOf("Element", "Atoms", "Mass %"),
        rows = counts.entries.sortedBy { it.key }.map { listOf(it.key, "${it.value}", Num.pct(ELEMENTS[it.key]!! * it.value / m * 100, 2)) })
}
