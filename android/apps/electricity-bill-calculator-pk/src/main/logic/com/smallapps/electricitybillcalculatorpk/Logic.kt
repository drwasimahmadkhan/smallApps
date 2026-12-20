package com.smallapps.electricitybillcalculatorpk

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

/** Units up to [upTo] (null = everything above the last limit) cost [rate] rupees each. */
data class Slab(val upTo: Int?, val rate: Double)

/** Lines like "100 22.44" (units up to 100 at Rs 22.44) and a last line "above 47.69". */
fun parseSlabs(text: String?): List<Slab> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add the tariff slabs, like \"100 22.44\" and a last line \"above 47.69\".")
    if (lines.size > 20) fail("Keep the slabs to 20 lines or fewer.")
    val out = lines.mapIndexed { i, line ->
        val p = line.split(Regex("""\s+"""))
        if (p.size != 2) fail("Slab line ${i + 1}: write the units limit and the rate per unit, like \"200 28.91\" (or \"above 47.69\" for the last).")
        val rate = Num.parse(p[1].removePrefix("Rs"), "Rate on slab line ${i + 1}", min = 0.0, max = 1000.0)
        if (p[0].lowercase() == "above") {
            if (i != lines.size - 1) fail("Slab line ${i + 1}: \"above\" must be the last line.")
            Slab(null, rate)
        } else Slab(Num.parseInt(p[0], "Units limit on slab line ${i + 1}", min = 1, max = 100000), rate)
    }
    if (out.last().upTo != null) fail("End the slabs with a line like \"above 47.69\" for units over the last limit.")
    out.dropLast(1).zipWithNext().forEach { (a, b) -> if (b.upTo!! <= a.upTo!!) fail("Slab limits must go up: ${b.upTo} comes after ${a.upTo}.") }
    return out
}

const val STEP = "Each slab at its own rate"
const val SINGLE = "All units at the reached slab's rate"

/** Cost of electricity per slab as (from unit, to unit, units charged, rate, amount). */
fun energy(units: Int, slabs: List<Slab>, method: String): List<List<Double>> {
    val reached = slabs.indexOfFirst { it.upTo == null || units <= it.upTo }
    var from = 0
    return slabs.mapIndexed { i, s ->
        val to = s.upTo ?: Int.MAX_VALUE
        val part = (minOf(units, to) - from).coerceAtLeast(0)
        val row = if (method == SINGLE) {
            val u = if (i == reached) units else 0
            listOf(from + 1.0, to.toDouble(), u.toDouble(), s.rate, u * s.rate)
        } else listOf(from + 1.0, to.toDouble(), part.toDouble(), s.rate, part * s.rate)
        from = to
        row
    }
}

private fun rs(x: Double) = "Rs " + Num.fmt(x, 2)

fun buildSpec() = AppSpec(
    title = "Electricity Bill Calculator (PK)",
    tagline = "Bill estimate from units",
    fields = listOf(
        Field("prev", "Previous meter reading", default = "12450"),
        Field("curr", "Current meter reading", default = "12700"),
        Field("slabs", "Slabs: units up to, rate per unit (example rates, edit from your bill)", FieldType.MULTILINE,
            "100 22.44\n200 28.91\n300 33.10\n400 37.99\n500 40.20\n600 41.62\n700 42.76\nabove 47.69",
            help = "Example: NEPRA residential unprotected base rates from July 2024. Protected users (under 200 units for 6 months) pay lower rates such as 100 10.54, above 13.01. Copy the current rates from your bill or NEPRA."),
        Field("method", "How slabs are charged", FieldType.SELECT, STEP, listOf(STEP, SINGLE)),
        Field("fpa", "Fuel price adjustment per unit (Rs, minus for a credit)", default = "0"),
        Field("gst", "Sales tax (%)", default = "18"),
        Field("duty", "Electricity duty (% of cost of electricity)", default = "1.5"),
        Field("tv", "TV fee (Rs)", default = "35"),
    ),
) { v ->
    val prev = Num.parse(v["prev"], "Previous reading", min = 0.0, max = 1e9)
    val curr = Num.parse(v["curr"], "Current reading", min = 0.0, max = 1e9)
    if (curr < prev) fail("The current reading is lower than the previous one. Check the numbers (was the meter changed?).")
    if (prev != Math.floor(prev) || curr != Math.floor(curr)) fail("Meter readings are whole units.")
    val units = (curr - prev).toInt()
    if (units > 100000) fail("More than 100,000 units in a month looks like a typing mistake.")
    val slabs = parseSlabs(v["slabs"])
    val method = if (v["method"] == SINGLE) SINGLE else STEP
    val fpaRate = Num.parse(v["fpa"], "Fuel price adjustment", min = -100.0, max = 100.0)
    val gst = Num.parse(v["gst"], "Sales tax", min = 0.0, max = 100.0)
    val duty = Num.parse(v["duty"], "Electricity duty", min = 0.0, max = 100.0)
    val tv = Num.parse(v["tv"], "TV fee", min = 0.0, max = 10000.0)
    val rows = energy(units, slabs, method)
    val cost = rows.sumOf { it[4] }
    val fpa = fpaRate * units
    if (cost + fpa < 0) fail("The fuel adjustment credit is larger than the cost of electricity. Check the FPA rate.")
    val ed = cost * duty / 100
    val tax = (cost + fpa) * gst / 100
    val total = cost + fpa + ed + tax + tv
    val reached = slabs.indexOfFirst { it.upTo == null || units <= it.upTo }
    val nextSlab = slabs[reached].upTo?.let { lim ->
        val next = Num.fmtSmart(slabs[reached + 1].rate)
        if (method == SINGLE) "${lim - units + 1} more units would put every unit at Rs $next"
        else "${lim - units} more units stay at Rs ${Num.fmtSmart(slabs[reached].rate)}; units past $lim cost Rs $next"
    } ?: "Already in the top slab"
    Output(
        items = listOf(
            "Estimated bill" to "Rs " + Num.fmt(total, 0),
            "Units used" to "$units",
            "Cost of electricity" to rs(cost),
            "Fuel price adjustment" to rs(fpa),
            "Electricity duty" to rs(ed),
            "Sales tax" to rs(tax),
            "TV fee" to rs(tv),
            "Average per unit, all in" to if (units > 0) rs(total / units) else "—",
            "Next slab" to nextSlab,
        ),
        columns = listOf("Units", "Rate", "Units charged", "Amount"),
        rows = rows.filter { it[2] > 0 }.map { r ->
            listOf(if (r[1] >= Int.MAX_VALUE.toDouble()) "Over ${Num.fmt(r[0] - 1, 0)}" else "${Num.fmt(r[0], 0)} to ${Num.fmt(r[1], 0)}", Num.fmtSmart(r[3]), Num.fmt(r[2], 0), Num.fmt(r[4], 2))
        },
        note = "An estimate. Sales tax is worked on the cost of electricity plus FPA, and duty on the cost of electricity. Real bills can add fixed charges, quarterly adjustments, income tax on big bills, or late surcharge. Rates are examples: change them when NEPRA changes the tariff.",
    )
}
