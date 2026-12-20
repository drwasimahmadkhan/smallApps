package com.smallapps.periodictablemobile

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Output
import com.smallapps.common.fail

/**
 * Symbol, name and standard atomic weight (IUPAC abridged values). A weight in brackets is the mass number of the
 * longest-lived isotope of an element with no stable isotopes; for elements 104 to 118 these are approximate.
 */
private const val DATA = "H Hydrogen 1.008,He Helium 4.0026,Li Lithium 6.94,Be Beryllium 9.0122,B Boron 10.81,C Carbon 12.011,N Nitrogen 14.007," +
    "O Oxygen 15.999,F Fluorine 18.998,Ne Neon 20.180,Na Sodium 22.990,Mg Magnesium 24.305,Al Aluminium 26.982,Si Silicon 28.085," +
    "P Phosphorus 30.974,S Sulfur 32.06,Cl Chlorine 35.45,Ar Argon 39.95,K Potassium 39.098,Ca Calcium 40.078,Sc Scandium 44.956," +
    "Ti Titanium 47.867,V Vanadium 50.942,Cr Chromium 51.996,Mn Manganese 54.938,Fe Iron 55.845,Co Cobalt 58.933,Ni Nickel 58.693," +
    "Cu Copper 63.546,Zn Zinc 65.38,Ga Gallium 69.723,Ge Germanium 72.630,As Arsenic 74.922,Se Selenium 78.971,Br Bromine 79.904," +
    "Kr Krypton 83.798,Rb Rubidium 85.468,Sr Strontium 87.62,Y Yttrium 88.906,Zr Zirconium 91.224,Nb Niobium 92.906,Mo Molybdenum 95.95," +
    "Tc Technetium [97],Ru Ruthenium 101.07,Rh Rhodium 102.91,Pd Palladium 106.42,Ag Silver 107.87,Cd Cadmium 112.41,In Indium 114.82," +
    "Sn Tin 118.71,Sb Antimony 121.76,Te Tellurium 127.60,I Iodine 126.90,Xe Xenon 131.29,Cs Caesium 132.91,Ba Barium 137.33," +
    "La Lanthanum 138.91,Ce Cerium 140.12,Pr Praseodymium 140.91,Nd Neodymium 144.24,Pm Promethium [145],Sm Samarium 150.36," +
    "Eu Europium 151.96,Gd Gadolinium 157.25,Tb Terbium 158.93,Dy Dysprosium 162.50,Ho Holmium 164.93,Er Erbium 167.26,Tm Thulium 168.93," +
    "Yb Ytterbium 173.05,Lu Lutetium 174.97,Hf Hafnium 178.49,Ta Tantalum 180.95,W Tungsten 183.84,Re Rhenium 186.21,Os Osmium 190.23," +
    "Ir Iridium 192.22,Pt Platinum 195.08,Au Gold 196.97,Hg Mercury 200.59,Tl Thallium 204.38,Pb Lead 207.2,Bi Bismuth 208.98," +
    "Po Polonium [209],At Astatine [210],Rn Radon [222],Fr Francium [223],Ra Radium [226],Ac Actinium [227],Th Thorium 232.04," +
    "Pa Protactinium 231.04,U Uranium 238.03,Np Neptunium [237],Pu Plutonium [244],Am Americium [243],Cm Curium [247],Bk Berkelium [247]," +
    "Cf Californium [251],Es Einsteinium [252],Fm Fermium [257],Md Mendelevium [258],No Nobelium [259],Lr Lawrencium [266]," +
    "Rf Rutherfordium [267],Db Dubnium [268],Sg Seaborgium [269],Bh Bohrium [270],Hs Hassium [269],Mt Meitnerium [278]," +
    "Ds Darmstadtium [281],Rg Roentgenium [282],Cn Copernicium [285],Nh Nihonium [286],Fl Flerovium [289],Mc Moscovium [290]," +
    "Lv Livermorium [293],Ts Tennessine [294],Og Oganesson [294]"

data class Element(val z: Int, val symbol: String, val name: String, val weight: String) {
    val period: Int get() = PERIOD_ENDS.indexOfFirst { z <= it } + 1
    /** IUPAC group 1 to 18; null for the lanthanide and actinide series (57-71, 89-103). */
    val group: Int? get() {
        val start = if (period == 1) 1 else PERIOD_ENDS[period - 2] + 1
        val pos = z - start + 1
        return when (period) {
            1 -> if (z == 1) 1 else 18
            2, 3 -> if (pos <= 2) pos else pos + 10
            4, 5 -> pos
            else -> if (pos <= 2) pos else if (pos <= 17) null else pos - 14
        }
    }
    val block: String get() = when { group == null -> "f"; z == 2 -> "s"; group!! <= 2 -> "s"; group!! <= 12 -> "d"; else -> "p" }
    val category: String get() {
        val c = when {
            z in 57..71 -> "Lanthanide"
            z in 89..103 -> "Actinide"
            z in listOf(3, 11, 19, 37, 55, 87) -> "Alkali metal"
            z in listOf(4, 12, 20, 38, 56, 88) -> "Alkaline earth metal"
            group == 18 -> "Noble gas"
            group == 17 -> "Halogen"
            z in listOf(5, 14, 32, 33, 51, 52) -> "Metalloid"
            z in listOf(1, 6, 7, 8, 15, 16, 34) -> "Nonmetal"
            group in 3..12 -> "Transition metal"
            else -> "Post-transition metal"
        }
        return if (z >= 104) "$c (predicted)" else c
    }
    /** At about 20 to 25 degrees C. */
    val state: String get() = when {
        z in listOf(1, 2, 7, 8, 9, 10, 17, 18, 36, 54, 86) -> "Gas"
        z == 35 || z == 80 -> "Liquid"
        z >= 100 -> "Unknown (made only a few atoms at a time)"
        else -> "Solid"
    }
    val radioactive: Boolean get() = weight.startsWith("[") || z >= 84 || z == 43 || z == 61
}

private val PERIOD_ENDS = listOf(2, 10, 18, 36, 54, 86, 118)

val ELEMENTS: List<Element> = DATA.split(",").mapIndexed { i, s -> val p = s.split(" "); Element(i + 1, p[0], p[1], p[2]) }

/** Subshells in filling order (Madelung rule) with their capacities. */
private val ORDER = listOf("1s", "2s", "2p", "3s", "3p", "4s", "3d", "4p", "5s", "4d", "5p", "6s", "4f", "5d", "6p", "7s", "5f", "6d", "7p")
private fun cap(sub: String) = when (sub[1]) { 's' -> 2; 'p' -> 6; 'd' -> 10; else -> 14 }

/** Measured ground states that differ from the filling rule: electrons moved from one subshell to another. */
private val EXCEPTIONS = mapOf(
    24 to listOf("4s" to -1, "3d" to 1), 29 to listOf("4s" to -1, "3d" to 1),
    41 to listOf("5s" to -1, "4d" to 1), 42 to listOf("5s" to -1, "4d" to 1), 44 to listOf("5s" to -1, "4d" to 1),
    45 to listOf("5s" to -1, "4d" to 1), 46 to listOf("5s" to -2, "4d" to 2), 47 to listOf("5s" to -1, "4d" to 1),
    57 to listOf("4f" to -1, "5d" to 1), 58 to listOf("4f" to -1, "5d" to 1), 64 to listOf("4f" to -1, "5d" to 1),
    78 to listOf("6s" to -1, "5d" to 1), 79 to listOf("6s" to -1, "5d" to 1),
    89 to listOf("5f" to -1, "6d" to 1), 90 to listOf("5f" to -2, "6d" to 2), 91 to listOf("5f" to -1, "6d" to 1),
    92 to listOf("5f" to -1, "6d" to 1), 93 to listOf("5f" to -1, "6d" to 1), 96 to listOf("5f" to -1, "6d" to 1),
    103 to listOf("6d" to -1, "7p" to 1),
)

/** Electrons in each subshell, written in order of shell then subshell (1s, 2s, 2p, 3s, 3p, 3d, 4s...). */
fun configuration(z: Int): List<Pair<String, Int>> {
    val m = LinkedHashMap<String, Int>()
    var left = z
    for (s in ORDER) { if (left == 0) break; val n = minOf(cap(s), left); m[s] = n; left -= n }
    EXCEPTIONS[z]?.forEach { (s, d) -> m[s] = (m[s] ?: 0) + d }
    return m.filter { it.value > 0 }.toList().sortedWith(compareBy({ it.first[0] }, { "spdf".indexOf(it.first[1]) }))
}

fun fullConfig(z: Int) = configuration(z).joinToString(" ") { "${it.first}${it.second}" }

/** Short form from the noble gas before it, like [Ar] 3d6 4s2. */
fun shortConfig(z: Int): String {
    val core = listOf(86, 54, 36, 18, 10, 2).firstOrNull { it < z } ?: return fullConfig(z)
    val inner = configuration(core).toMap()
    val rest = configuration(z).mapNotNull { (s, n) -> val k = n - (inner[s] ?: 0); if (k > 0) "$s$k" else null }
    return "[${ELEMENTS[core - 1].symbol}] " + rest.joinToString(" ")
}

/** Electrons in each shell K, L, M, N... */
fun shells(z: Int): List<Int> = configuration(z).groupBy { it.first[0] }.toSortedMap().values.map { l -> l.sumOf { it.second } }

private val ALIASES = mapOf("aluminum" to "aluminium", "sulphur" to "sulfur", "cesium" to "caesium")

/** By atomic number, symbol (any case) or name; a unique start of a name also works ("magne"). */
fun find(query: String?): Element {
    val q = query.orEmpty().trim()
    if (q.isEmpty()) fail("Type an element: a name (iron), a symbol (Fe) or a number (26).")
    if (q.all { it.isDigit() }) {
        val n = q.toIntOrNull() ?: fail("Atomic numbers go from 1 to 118.")
        if (n !in 1..118) fail("Atomic numbers go from 1 to 118.")
        return ELEMENTS[n - 1]
    }
    val low = ALIASES[q.lowercase()] ?: q.lowercase()
    ELEMENTS.firstOrNull { it.symbol.lowercase() == low || it.name.lowercase() == low }?.let { return it }
    val starts = ELEMENTS.filter { it.name.lowercase().startsWith(low) }
    if (starts.size == 1) return starts[0]
    if (starts.size > 1) fail("\"$q\" could be ${starts.joinToString(", ") { it.name }}. Type more letters.")
    fail("No element is called \"$q\". Try a name like iron, a symbol like Fe or a number like 26.")
}

val LISTS = listOf("Same group", "Same period", "Same category", "All 118 elements")

fun buildSpec() = AppSpec(
    title = "Periodic Table (mobile)",
    tagline = "Elements reference",
    fields = listOf(
        Field("q", "Element: name, symbol or atomic number", FieldType.TEXT, "Iron"),
        Field("list", "List below", FieldType.SELECT, "Same group", LISTS),
        Field("full", "Write the electron configuration in full", FieldType.CHECK, "false"),
    ),
) { v ->
    val e = find(v["q"])
    val sh = shells(e.z)
    val list = when (v["list"]) {
        "Same period" -> ELEMENTS.filter { it.period == e.period }
        "Same category" -> ELEMENTS.filter { it.category == e.category }
        "All 118 elements" -> ELEMENTS
        else -> if (e.group == null) ELEMENTS.filter { it.group == null && it.period == e.period } else ELEMENTS.filter { it.group == e.group }
    }
    val valence = e.group?.let { g -> if (e.block == "s" || e.block == "p") (if (g <= 2) g else if (e.z == 2) 2 else g - 10) else null }
    Output(
        items = listOf(
            "${e.name} (${e.symbol})" to "Atomic number ${e.z}",
            "Atomic mass" to if (e.weight.startsWith("[")) "${e.weight} (mass number of its longest-lived isotope)" else "${e.weight} u (g/mol)",
            "Place in the table" to "Period ${e.period}, " + (e.group?.let { "group $it" } ?: if (e.z <= 71) "lanthanide series" else "actinide series") + ", ${e.block}-block",
            "Type" to e.category + if (e.radioactive) ", radioactive" else "",
            "State at room temperature" to e.state,
            "Electron configuration" to (if (v["full"] == "true") fullConfig(e.z) else shortConfig(e.z)) + if (e.z >= 104) " (predicted)" else "",
            "Electrons per shell" to sh.joinToString(", ") + (if (sh.size <= 7) " (" + "KLMNOPQ".take(sh.size).toList().joinToString(", ") + ")" else ""),
            "Protons and electrons" to "${e.z} each" + (valence?.let { ", $it valence ${if (it == 1) "electron" else "electrons"}" } ?: ""),
        ),
        columns = listOf("#", "Symbol", "Name", "Mass", "Group", "Period", "Type"),
        rows = list.map { listOf("${it.z}", it.symbol, it.name, it.weight, it.group?.toString() ?: "—", "${it.period}", it.category) },
        note = "Masses are IUPAC standard atomic weights, rounded. Lanthanides and actinides are shown without a group number; some tables put La and Ac (or Lu and Lr) in group 3. " +
            "Gallium and caesium melt just above room temperature.",
    )
}
