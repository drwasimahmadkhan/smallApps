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
    "Tc" to 98.0, "Ru" to 101.07, "Rh" to 102.91, "Pd" to 106.42, "Pr" to 140.91, "Nd" to 144.24, "Pm" to 145.0, "Sm" to 150.36, "Eu" to 151.96, "Gd" to 157.25,
    "Tb" to 158.93, "Dy" to 162.50, "Ho" to 164.93, "Er" to 167.26, "Tm" to 168.93, "Yb" to 173.05, "Lu" to 174.97, "Hf" to 178.49, "Ta" to 180.95, "Re" to 186.21,
    "Os" to 190.23, "Ir" to 192.22, "Tl" to 204.38, "Po" to 209.0, "At" to 210.0, "Rn" to 222.0, "Fr" to 223.0, "Ac" to 227.0, "Th" to 232.04, "Pa" to 231.04,
    "Np" to 237.0, "Pu" to 244.0,
)

/** Parses formulas like H2O, Ca(OH)2, CuSO4·5H2O or CuSO4.5H2O into element counts. */
fun parseFormula(formula: String): Map<String, Int> {
    val total = mutableMapOf<String, Int>()
    for (part in formula.filterNot { it.isWhitespace() }.split('·', '.', '*').filter { it.isNotEmpty() }) {
        val lead = Regex("""^(\d+)""").find(part)
        val mult = lead?.value?.let { it.toIntOrNull()?.takeIf { n -> n in 1..1000 } ?: fail("The number $it in front of \"$part\" must be from 1 to 1,000.") } ?: 1
        val body = part.substring(lead?.value?.length ?: 0)
        if (body.isEmpty()) fail("\"$part\" has a number but no elements.")
        parseGroup(body).forEach { (el, n) ->
            val sum = (total[el] ?: 0) + n.toLong() * mult
            if (sum > 1_000_000) fail("The formula has more than 1,000,000 atoms of $el.")
            total[el] = sum.toInt()
        }
    }
    if (total.isEmpty()) fail("Enter a formula such as H2O.")
    return total
}

private fun parseGroup(s: String): Map<String, Int> {
    val stack = ArrayDeque<MutableMap<String, Int>>().apply { addLast(mutableMapOf()) }
    var i = 0
    fun number(): Int {
        val st = i; while (i < s.length && s[i].isDigit()) i++
        if (i == st) return 1
        val n = s.substring(st, i).toIntOrNull()?.takeIf { it in 1..1000 } ?: fail("The count ${s.substring(st, i)} in the formula must be from 1 to 1,000.")
        return n
    }
    fun add(map: MutableMap<String, Int>, el: String, k: Long) {
        val sum = (map[el] ?: 0) + k
        if (sum > 1_000_000) fail("The formula has more than 1,000,000 atoms of $el.")
        map[el] = sum.toInt()
    }
    while (i < s.length) {
        val c = s[i]
        when {
            c == '(' || c == '[' -> { stack.addLast(mutableMapOf()); i++ }
            c == ')' || c == ']' -> {
                if (stack.size < 2) fail("A closing bracket has no opening bracket.")
                i++; val n = number(); val top = stack.removeLast()
                top.forEach { (el, k) -> add(stack.last(), el, k.toLong() * n) }
            }
            c.isUpperCase() -> {
                var j = i + 1; while (j < s.length && s[j].isLowerCase()) j++
                val el = s.substring(i, j); if (el !in ELEMENTS) fail("\"$el\" is not an element this app knows. Check capital letters, e.g. Co vs CO.")
                i = j; val n = number(); add(stack.last(), el, n.toLong())
            }
            else -> fail("Unexpected \"$c\" in the formula.")
        }
    }
    if (stack.size != 1) fail("A bracket is not closed.")
    return stack.last()
}

fun molarMass(counts: Map<String, Int>) = counts.entries.sumOf { ELEMENTS[it.key]!! * it.value }

/** Avogadro constant, exact by the 2019 SI definition. */
const val AVOGADRO = 6.02214076e23

private val superscript = mapOf('-' to '⁻', '0' to '⁰', '1' to '¹', '2' to '²', '3' to '³', '4' to '⁴', '5' to '⁵', '6' to '⁶', '7' to '⁷', '8' to '⁸', '9' to '⁹')

/** 3.01107e23 -> "3.011 × 10²³" (4 significant figures). */
fun sci(n: Double): String {
    val (m, e) = String.format(java.util.Locale.US, "%.3e", n).split('e')
    return m + " × 10" + e.toInt().toString().map { superscript.getValue(it) }.joinToString("")
}

/** Phone keyboards often give H₂O or CuSO4•5H2O: subscript digits and other dots are read as plain ones. */
fun normalise(f: String): String = f.map { c -> if (c in '₀'..'₉') '0' + (c - '₀') else if (c == '•' || c == '∙' || c == '⋅') '·' else c }
    .joinToString("").filterNot { it.isWhitespace() }

fun buildSpec() = AppSpec(
    title = "Chemistry Molar Mass",
    tagline = "Molar mass from formula",
    fields = listOf(
        Field("f", "Chemical formula", FieldType.TEXT, "CuSO4·5H2O", help = "Case matters: Co is cobalt, CO is carbon monoxide. Brackets and hydrates (·5H2O or .5H2O) work."),
        Field("g", "Mass you have in grams (optional)", default = ""),
        Field("mol", "Moles you need (optional)", default = ""),
    ),
) { v ->
    val counts = parseFormula(normalise(v["f"].orEmpty()))
    val m = molarMass(counts)
    val items = mutableListOf("Molar mass" to "${Num.fmt(m, 3)} g/mol", "Atoms per formula unit" to Num.fmtSmart(counts.values.sum().toDouble()))
    v["g"]?.takeIf { it.isNotBlank() }?.let {
        val moles = Num.parse(it, "the mass in grams", positive = true, max = 1e9) / m
        items += "Moles in that mass" to Num.fmtSmart(moles, 6)
        items += "Formula units (molecules) in that mass" to sci(moles * AVOGADRO)
    }
    v["mol"]?.takeIf { it.isNotBlank() }?.let {
        items += "Grams to weigh for ${it.trim()} mol" to "${Num.fmtSmart(Num.round(Num.parse(it, "the moles you need", positive = true, max = 1e6) * m, 4), 4)} g"
    }
    Output(items = items, columns = listOf("Element", "Atoms", "Mass in formula (g/mol)", "Mass %"),
        rows = counts.entries.sortedBy { it.key }.map { listOf(it.key, "${it.value}", Num.fmt(ELEMENTS[it.key]!! * it.value, 3), Num.pct(ELEMENTS[it.key]!! * it.value / m * 100, 2)) },
        note = "Atomic weights are IUPAC standard (abridged) values; for elements with no stable isotope (Tc, Pm, Po to Ac, Np, Pu) the mass number of the longest-lived isotope is used.")
}
