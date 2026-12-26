package com.smallapps.incometaxcalculatorpk

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

/** One tax slab: income up to [upTo] (null = everything above the last limit) is taxed at [rate] %. */
data class Slab(val upTo: Double?, val rate: Double)

/** Lines like "600000 0%" ... and a last line "above 35%". Limits are yearly and must go up. */
fun parseSlabs(text: String?): List<Slab> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add the tax slabs, like \"600000 0%\" and a last line \"above 35%\".")
    if (lines.size > 20) fail("Keep the slabs to 20 lines or fewer.")
    val out = lines.mapIndexed { i, line ->
        val p = line.split(Regex("""\s+"""))
        if (p.size != 2 || !p[1].endsWith("%")) fail("Slab line ${i + 1}: write the yearly limit and the rate, like \"1200000 1%\" (or \"above 35%\" for the last).")
        val rate = Num.parse(p[1].dropLast(1), "Rate on slab line ${i + 1}", min = 0.0, max = 100.0)
        if (p[0].lowercase() == "above") {
            if (i != lines.size - 1) fail("Slab line ${i + 1}: \"above\" must be the last line.")
            Slab(null, rate)
        } else Slab(Num.parse(p[0], "Limit on slab line ${i + 1}", positive = true, max = 1e12), rate)
    }
    if (out.last().upTo != null) fail("End the slabs with a line like \"above 35%\" for income over the last limit.")
    out.dropLast(1).zipWithNext().forEach { (a, b) -> if (b.upTo!! <= a.upTo!!) fail("Slab limits must go up: ${Num.fmt(b.upTo, 0)} comes after ${Num.fmt(a.upTo, 0)}.") }
    return out
}

/** Tax on [income] under the slabs: each part of income is taxed at its own slab's rate. Returns per-slab (from, to, part, tax). */
fun slabTax(income: Double, slabs: List<Slab>): List<List<Double>> {
    var from = 0.0
    return slabs.map { s ->
        val to = s.upTo ?: Double.MAX_VALUE
        val part = (minOf(income, to) - from).coerceAtLeast(0.0)
        val row = listOf(from, to, part, part * s.rate / 100)
        from = to
        row
    }
}

private fun rs(x: Double) = "Rs " + Num.fmt(x, 0)

fun buildSpec() = AppSpec(
    title = "Income Tax Calculator (PK)",
    tagline = "Salaried tax by slab",
    fields = listOf(
        Field("salary", "Taxable salary", default = "150000"),
        Field("period", "Salary is", FieldType.SELECT, "Per month", listOf("Per month", "Per year")),
        Field("slabs", "Yearly slabs: limit and rate (example values, edit to match FBR)", FieldType.MULTILINE,
            "600000 0%\n1200000 1%\n2200000 11%\n3200000 20%\n4100000 25%\n5600000 29%\n7000000 32%\nabove 35%",
            help = "Salaried slabs for tax year 2027 (July 2026 to June 2027), from the 2026-27 budget. Rates change every budget, so check FBR and edit."),
        Field("surcharge", "Surcharge on the tax (%)", default = "0", help = "0 for salaried people from tax year 2027. For tax year 2026 it was 9% over Rs 10 million a year."),
        Field("surchargeAbove", "Surcharge applies when yearly income is over", default = "10000000"),
        Field("deducted", "Tax already deducted this tax year", default = "0"),
        Field("monthsLeft", "Salary months left this tax year (incl. this one)", default = "12"),
    ),
) { v ->
    val entered = Num.parse(v["salary"], "Salary", min = 0.0, max = 1e10)
    val yearly = if (v["period"] == "Per year") entered else entered * 12
    val slabs = parseSlabs(v["slabs"])
    val surcharge = Num.parse(v["surcharge"], "Surcharge", min = 0.0, max = 100.0)
    val above = Num.parse(v["surchargeAbove"], "Surcharge limit", min = 0.0, max = 1e12)
    val deducted = Num.parse(v["deducted"], "Tax already deducted", min = 0.0, max = 1e11)
    val monthsLeft = Num.parseInt(v["monthsLeft"], "Months left", min = 1, max = 12)
    val rows = slabTax(yearly, slabs)
    val base = rows.sumOf { it[3] }
    val extra = if (yearly > above) base * surcharge / 100 else 0.0
    val tax = base + extra
    val top = slabs[rows.indexOfLast { it[2] > 0 }.coerceAtLeast(0)].rate
    val remaining = tax - deducted
    Output(
        items = listOf(
            "Income tax for the year" to rs(tax),
            "Tax per month" to rs(tax / 12),
            "Yearly taxable salary" to rs(yearly),
            "Effective rate" to if (yearly > 0) Num.pct(tax / yearly * 100) else "0%",
            "Highest slab reached" to Num.fmtSmart(top) + "%" + if (extra > 0) " + ${Num.fmtSmart(surcharge)}% surcharge (${rs(extra)})" else "",
            "Take-home per month after tax" to rs((yearly - tax) / 12),
            "Deduct from each remaining month" to if (remaining < -0.5) "Nothing: ${rs(-remaining)} too much deducted, claim it in your return" else rs(remaining / monthsLeft),
        ),
        columns = listOf("Slab (yearly)", "Rate", "Your income in it", "Tax"),
        rows = rows.mapIndexed { i, r ->
            listOf(if (slabs[i].upTo == null) "Over ${Num.fmt(r[0], 0)}" else "${Num.fmt(r[0], 0)} to ${Num.fmt(r[1], 0)}", Num.fmtSmart(slabs[i].rate) + "%", Num.fmt(r[2], 0), Num.fmt(r[3], 0))
        } + if (extra > 0) listOf(listOf("Surcharge", Num.fmtSmart(surcharge) + "% of tax", "", Num.fmt(extra, 0))) else emptyList(),
        note = "An estimate for salaried people. Each slab's rate applies only to the income inside that slab. The default slabs are an example, not a guarantee they are current; enter taxable salary (after exempt allowances) and check with FBR or your employer.",
    )
}
