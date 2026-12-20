package com.smallapps.islamicinheritancemobile

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

/** An exact fraction, so shares like 13/72 stay exact and always add up to the whole. */
data class Frac(val n: Long, val d: Long) : Comparable<Frac> {
    companion object {
        val ZERO = Frac(0, 1); val ONE = Frac(1, 1)
        private fun gcd(a: Long, b: Long): Long = if (b == 0L) Math.abs(a) else gcd(b, a % b)
        fun of(n: Long, d: Long): Frac { val g = gcd(n, d).coerceAtLeast(1); return Frac(n / g, d / g) }
    }
    operator fun plus(o: Frac) = of(n * o.d + o.n * d, d * o.d)
    operator fun minus(o: Frac) = of(n * o.d - o.n * d, d * o.d)
    operator fun times(o: Frac) = of(n * o.n, d * o.d)
    operator fun div(o: Frac) = of(n * o.d, d * o.n)
    operator fun times(k: Int) = of(n * k, d)
    operator fun div(k: Int) = of(n, d * k)
    override fun compareTo(other: Frac) = (n * other.d).compareTo(other.n * d)
    fun toDouble() = n.toDouble() / d
    override fun toString() = if (n == 0L) "0" else if (d == 1L) "$n" else "$n/$d"
}

fun f(n: Int, d: Int) = Frac.of(n.toLong(), d.toLong())

data class Heirs(
    val husband: Boolean = false, val wives: Int = 0, val sons: Int = 0, val daughters: Int = 0,
    val father: Boolean = false, val mother: Boolean = false,
    val brothers: Int = 0, val sisters: Int = 0, val maternal: Int = 0,
)

/** One group of heirs: [total] is the whole group's fraction of the net estate; [basis] says why. */
data class Share(val heir: String, val count: Int, val total: Frac, val basis: String) {
    val each: Frac get() = total / count
}

data class Result(val shares: List<Share>, val unassigned: Frac, val method: String)

/**
 * Sunni (Hanafi) shares for the heirs this app covers. Handles blocking (hajb), the two 'Umariyyah cases,
 * proportional reduction ('awl) when fixed shares exceed the whole, and return (radd) to blood relatives when they fall short.
 */
fun distribute(h: Heirs): Result {
    if (h.husband && h.wives > 0) fail("The deceased cannot leave both a husband and a wife. Tick husband for a woman who died, or enter wives for a man.")
    val children = h.sons + h.daughters > 0
    val siblings = h.brothers + h.sisters + h.maternal
    val fixed = ArrayList<Share>()
    val spouseShare = when {
        h.husband -> if (children) f(1, 4) else f(1, 2)
        h.wives > 0 -> if (children) f(1, 8) else f(1, 4)
        else -> Frac.ZERO
    }
    if (h.husband) fixed += Share("Husband", 1, spouseShare, if (children) "1/4, there are children" else "1/2, no children")
    if (h.wives > 0) fixed += Share(if (h.wives == 1) "Wife" else "Wives", h.wives, spouseShare, (if (children) "1/8" else "1/4") + if (h.wives > 1) ", shared equally" else "")
    if (h.mother) fixed += when {
        children || siblings >= 2 -> Share("Mother", 1, f(1, 6), if (children) "1/6, there are children" else "1/6, two or more siblings")
        h.father && spouseShare > Frac.ZERO -> Share("Mother", 1, (Frac.ONE - spouseShare) / 3, "1/3 of what is left after the spouse ('Umariyyah)")
        else -> Share("Mother", 1, f(1, 3), "1/3")
    }
    if (h.father && children) fixed += Share("Father", 1, f(1, 6), if (h.sons > 0) "1/6, there is a son" else "1/6 plus any residue")
    if (h.daughters > 0 && h.sons == 0) fixed += Share(if (h.daughters == 1) "Daughter" else "Daughters", h.daughters,
        if (h.daughters == 1) f(1, 2) else f(2, 3), if (h.daughters == 1) "1/2, only daughter" else "2/3, shared equally")
    val siblingsBlocked = h.sons > 0 || h.father
    if (!siblingsBlocked && h.brothers == 0 && h.sisters > 0 && h.daughters == 0)
        fixed += Share(if (h.sisters == 1) "Full sister" else "Full sisters", h.sisters, if (h.sisters == 1) f(1, 2) else f(2, 3), if (h.sisters == 1) "1/2" else "2/3, shared equally")
    if (h.maternal > 0 && !children && !h.father)
        fixed += Share("Maternal half-siblings", h.maternal, if (h.maternal == 1) f(1, 6) else f(1, 3), (if (h.maternal == 1) "1/6" else "1/3") + ", men and women equal")

    val sum = fixed.fold(Frac.ZERO) { a, s -> a + s.total }
    // Residuary heirs ('asabah), strongest first; each group shares the residue men 2 : women 1.
    val residue = ArrayList<Triple<String, Int, Int>>() // heir, count, units per person
    var resBasis = ""
    when {
        h.sons > 0 -> { residue += Triple(if (h.sons == 1) "Son" else "Sons", h.sons, 2); if (h.daughters > 0) residue += Triple(if (h.daughters == 1) "Daughter" else "Daughters", h.daughters, 1); resBasis = "residue, son 2 : daughter 1" }
        h.father -> { residue += Triple("Father", 1, 1); resBasis = "residue" }
        h.brothers > 0 -> { residue += Triple(if (h.brothers == 1) "Full brother" else "Full brothers", h.brothers, 2); if (h.sisters > 0) residue += Triple(if (h.sisters == 1) "Full sister" else "Full sisters", h.sisters, 1); resBasis = "residue, brother 2 : sister 1" }
        h.sisters > 0 && h.daughters > 0 -> { residue += Triple(if (h.sisters == 1) "Full sister" else "Full sisters", h.sisters, 1); resBasis = "residue, with daughters" }
    }
    if (fixed.isEmpty() && residue.isEmpty()) fail("Add at least one heir.")

    return when {
        sum > Frac.ONE -> Result(fixed.map { it.copy(total = it.total / sum, basis = it.basis + ", reduced by 'awl") } +
            residue.filter { r -> fixed.none { it.heir == r.first } }.map { Share(it.first, it.second, Frac.ZERO, "nothing left after fixed shares") }, Frac.ZERO,
            "'Awl: fixed shares add up to $sum, so each is reduced in proportion")
        residue.isNotEmpty() -> {
            val left = Frac.ONE - sum
            val units = residue.sumOf { it.second * it.third }
            val res = residue.map { (name, count, u) -> Share(name, count, left * (count * u) / units, resBasis) }
            // A father with daughters takes 1/6 and the residue: show him once.
            val merged = (fixed + res).groupBy { it.heir }.map { (_, g) -> if (g.size == 1) g[0] else Share(g[0].heir, g[0].count, g.fold(Frac.ZERO) { a, s -> a + s.total }, "1/6 plus the residue") }
            Result(merged, Frac.ZERO, if (left == Frac.ZERO) "Fixed shares take the whole estate" else "Fixed shares first, then the residue to the nearest male relative's group")
        }
        sum == Frac.ONE -> Result(fixed, Frac.ZERO, "Fixed shares take the whole estate")
        else -> {
            val left = Frac.ONE - sum
            val blood = fixed.filter { it.heir != "Husband" && it.heir != "Wife" && it.heir != "Wives" }
            if (blood.isEmpty()) Result(fixed, left, "Only a spouse: the rest is not settled by this app")
            else {
                val base = blood.fold(Frac.ZERO) { a, s -> a + s.total }
                Result(fixed.map { s -> if (s in blood) s.copy(total = s.total + left * s.total / base, basis = s.basis + ", plus radd") else s }, Frac.ZERO,
                    "Radd: the remaining $left returns to the relatives in proportion (not to the spouse)")
            }
        }
    }
}

private val GROUPED = Regex("""^-?\d{1,3}((,\d{3})+|(,\d{2})*,\d{3})(\.\d+)?$""")

/** Like Num.parse, but "1,5" is refused instead of being read as 15; 1,500 and 24,00,000 are fine. */
fun num(s: String?, label: String, min: Double? = null, max: Double? = null): Double {
    val t = s.orEmpty().trim()
    if (t.contains(",") && !GROUPED.matches(t)) fail("$label: \"$t\" is not a number. Use a dot for decimals, like 1.5.")
    return Num.parse(t, label, min = min, max = max)
}

private fun count(v: Map<String, String>, id: String, label: String, max: Int) = Num.parseInt(v[id]?.ifBlank { "0" }, label, min = 0, max = max)
private fun rs(x: Double) = "Rs " + Num.fmt(x, 0)

fun buildSpec() = AppSpec(
    title = "Islamic Inheritance (mobile)",
    tagline = "Shares of heirs",
    fields = listOf(
        Field("estate", "Total estate (Rs)", default = "2400000", help = "Everything the deceased owned: cash, property value, gold, savings."),
        Field("debts", "Debts, unpaid mahr and funeral costs (Rs)", default = "0"),
        Field("bequest", "Bequest / wasiyyat to non-heirs (Rs)", default = "0", help = "At most one third of what is left after debts."),
        Field("husband", "Husband is alive", FieldType.CHECK, "false"),
        Field("wives", "Wives alive", default = "1"),
        Field("sons", "Sons", default = "1"),
        Field("daughters", "Daughters", default = "1"),
        Field("father", "Father is alive", FieldType.CHECK, "true"),
        Field("mother", "Mother is alive", FieldType.CHECK, "true"),
        Field("brothers", "Full brothers", default = "0"),
        Field("sisters", "Full sisters", default = "0"),
        Field("maternal", "Maternal half-brothers and sisters", default = "0", help = "Same mother, different father."),
    ),
) { v ->
    val estate = num(v["estate"], "Total estate", min = 0.0, max = 1e13)
    val debts = num(v["debts"]?.ifBlank { "0" }, "Debts and funeral costs", min = 0.0, max = 1e13)
    val bequest = num(v["bequest"]?.ifBlank { "0" }, "Bequest", min = 0.0, max = 1e13)
    if (estate <= 0) fail("Enter the total estate in rupees.")
    if (debts >= estate) fail("Debts and costs take the whole estate, so nothing is left to inherit.")
    val afterDebts = estate - debts
    val paidBequest = minOf(bequest, afterDebts / 3)
    val net = afterDebts - paidBequest
    val heirs = Heirs(v["husband"] == "true", count(v, "wives", "Wives", 4), count(v, "sons", "Sons", 50), count(v, "daughters", "Daughters", 50),
        v["father"] == "true", v["mother"] == "true", count(v, "brothers", "Full brothers", 50), count(v, "sisters", "Full sisters", 50), count(v, "maternal", "Maternal half-siblings", 50))
    val r = distribute(heirs)
    Output(
        items = listOf(
            "Estate to divide" to rs(net),
            "Paid first" to "${rs(debts)} debts and costs, ${rs(paidBequest)} bequest" + if (bequest > paidBequest + 0.5) " (capped at one third; more needs the heirs' consent)" else "",
            "How it was divided" to r.method,
            "Not settled here" to if (r.unassigned == Frac.ZERO) "Nothing" else "${r.unassigned} (${rs(net * r.unassigned.toDouble())}): goes to more distant relatives or as a court or scholar decides",
        ),
        columns = listOf("Heir", "Count", "Share", "Percent", "Amount", "Each", "Why"),
        rows = r.shares.map { s ->
            listOf(s.heir, "${s.count}", s.total.toString(), Num.pct(s.total.toDouble() * 100), rs(net * s.total.toDouble()), if (s.count > 1) "${s.each} = ${rs(net * s.each.toDouble())}" else "—", s.basis)
        },
        note = "Hanafi fiqh, the school most followed in Pakistan, for spouse, children, parents and siblings only. Grandparents, grandchildren, half-brothers through the father, " +
            "and cases with a missing or unborn heir are not covered: ask a qualified mufti, and see section 4 of the Muslim Family Laws Ordinance 1961 for orphaned grandchildren in Pakistan. " +
            "A bequest cannot go to an heir without the other heirs' consent. This is a guide, not a fatwa.",
    )
}
