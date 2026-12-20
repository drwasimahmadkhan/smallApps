package com.smallapps.salarycalculator

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

/** Lines like "House rent 12000" or "Provident fund 8%". A % is taken of the basic salary. */
data class Line(val name: String, val amount: Double)

fun parseLines(text: String?, basic: Double, what: String): List<Line> =
    text.orEmpty().lines().withIndex().filter { it.value.isNotBlank() }.map { (i, raw) ->
        val line = raw.trim()
        val m = Regex("""^(.*?)\s*([\d,.]+)\s*(%?)$""").matchEntire(line) ?: fail("$what line ${i + 1}: write a name then an amount, like \"Medical 3000\" or \"Fund 8%\".")
        // "Arrears -500" would otherwise be read as a name "Arrears -" and a positive 500.
        if (m.groupValues[1].trimEnd().endsWith("-") || m.groupValues[1].trimEnd().endsWith("−"))
            fail("$what line ${i + 1}: amounts cannot be negative. Put money taken off under deductions.")
        val n = Num.parse(m.groupValues[2], "$what line ${i + 1}", min = 0.0, max = 1e10)
        Line(m.groupValues[1].trim().ifBlank { "$what ${i + 1}" }, if (m.groupValues[3] == "%") basic * n / 100 else n)
    }

fun buildSpec() = AppSpec(
    title = "Salary Calculator",
    tagline = "Net pay from gross",
    fields = listOf(
        Field("basic", "Basic salary per month", default = "80000"),
        Field("allow", "Allowances, one per line", FieldType.MULTILINE, "House rent 36000\nMedical 8000\nConveyance 6000",
            help = "A % is taken of the basic salary."),
        Field("ded", "Deductions, one per line", FieldType.MULTILINE, "Income tax 4500\nProvident fund 8%\nEOBI 400",
            help = "Copy the amounts from your payslip. A % is taken of the basic salary."),
    ),
) { v ->
    val basic = Num.parse(v["basic"], "Basic salary", min = 0.0, max = 1e10)
    val allow = parseLines(v["allow"], basic, "Allowances")
    val ded = parseLines(v["ded"], basic, "Deductions")
    val gross = basic + allow.sumOf { it.amount }
    val totalDed = ded.sumOf { it.amount }
    val net = gross - totalDed
    if (net < 0) fail("Deductions are more than the gross salary. Check the amounts.")
    Output(
        items = listOf("Gross per month" to Num.fmt(gross), "Deductions" to Num.fmt(totalDed), "Net per month" to Num.fmt(net),
            "Net per year" to Num.fmt(net * 12), "Take-home share" to if (gross > 0) Num.pct(net / gross * 100, 1) else "—"),
        columns = listOf("Item", "Monthly", "Yearly"),
        rows = listOf(listOf("Basic salary", Num.fmt(basic), Num.fmt(basic * 12))) +
            allow.map { listOf(it.name, Num.fmt(it.amount), Num.fmt(it.amount * 12)) } +
            ded.map { listOf("− ${it.name}", Num.fmt(it.amount), Num.fmt(it.amount * 12)) },
        note = "This adds up what you enter. Tax rules change each budget, so take the tax figure from your payslip or the tax office.",
    )
}
