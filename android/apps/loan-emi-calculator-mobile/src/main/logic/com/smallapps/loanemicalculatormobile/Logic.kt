package com.smallapps.loanemicalculatormobile

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import kotlin.math.pow

fun emi(principal: Double, annualPct: Double, months: Int): Double {
    val r = annualPct / 1200.0
    return if (r == 0.0) principal / months else principal * r * (1 + r).pow(months) / ((1 + r).pow(months) - 1)
}

data class Row(val month: Int, val payment: Double, val principal: Double, val interest: Double, val balance: Double)

fun schedule(principal: Double, annualPct: Double, months: Int): List<Row> {
    val r = annualPct / 1200.0
    val pay = emi(principal, annualPct, months)
    var bal = principal
    return (1..months).map { m ->
        val interest = bal * r
        val princ = if (m == months) bal else pay - interest
        bal = maxOf(0.0, bal - princ)
        Row(m, princ + interest, princ, interest, bal)
    }
}

fun buildSpec() = AppSpec(
    title = "Loan EMI Calculator (mobile)",
    tagline = "Installment and schedule",
    fields = listOf(
        Field("amount", "Loan amount", default = "1000000"),
        Field("rate", "Annual interest rate (%)", default = "12"),
        Field("tenure", "Tenure", default = "5"),
        Field("unit", "Tenure in", FieldType.SELECT, "Years", listOf("Years", "Months")),
    ),
) { v ->
    val p = Num.parse(v["amount"], "Loan amount", positive = true, max = 1e12)
    val rate = Num.parse(v["rate"], "Interest rate", min = 0.0, max = 100.0)
    val t = Num.parse(v["tenure"], "Tenure", positive = true)
    val months = Math.round(if (v["unit"] == "Months") t else t * 12).toInt()
    if (months !in 1..600) fail("Tenure must be between 1 and 600 months.")
    val rows = schedule(p, rate, months)
    val total = rows.sumOf { it.payment }
    Output(
        items = listOf(
            "Monthly installment" to Num.fmt(emi(p, rate, months)),
            "Total interest" to Num.fmt(total - p),
            "Total payment" to Num.fmt(total),
            "Installments" to months.toString(),
        ),
        columns = listOf("Month", "Payment", "Interest", "Balance"),
        rows = rows.map { listOf(it.month.toString(), Num.fmt(it.payment), Num.fmt(it.interest), Num.fmt(it.balance)) },
    )
}
