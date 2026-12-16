package com.smallapps.recurringdepositcalculator

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

/** Maturity of a recurring deposit: monthly deposits, interest compounded quarterly (bank convention). */
fun rdMaturity(monthly: Double, annualPct: Double, months: Int): Double {
    val r = annualPct / 400.0
    var total = 0.0
    for (k in 1..months) total += monthly * Math.pow(1 + r, k / 3.0)
    return total
}

fun buildSpec() = AppSpec(
    title = "Recurring Deposit Calculator",
    tagline = "RD maturity value",
    fields = listOf(
        Field("monthly", "Monthly deposit", default = "10000"),
        Field("rate", "Annual interest / profit rate (%)", default = "10"),
        Field("months", "Period (months)", default = "24"),
    ),
) { v ->
    val m = Num.parse(v["monthly"], "Monthly deposit", positive = true, max = 1e9)
    val rate = Num.parse(v["rate"], "Rate", min = 0.0, max = 50.0)
    val n = Num.parseInt(v["months"], "Months", min = 1, max = 600)
    val mat = rdMaturity(m, rate, n)
    Output(
        items = listOf("Maturity value" to Num.fmt(mat), "Total deposited" to Num.fmt(m * n), "Interest earned" to Num.fmt(mat - m * n),
            "Interest share" to Num.pct((mat - m * n) / mat * 100, 1)),
        // Value at the end of each year (or the last month): deposits so far, each grown for the months it has been in.
        columns = listOf("After month", "Deposited", "Worth"),
        rows = ((12..n step 12).toList() + n).distinct().map { t ->
            val worth = (1..t).sumOf { k -> m * Math.pow(1 + rate / 400.0, (t - k + 1) / 3.0) }
            listOf("$t", Num.fmt(m * t), Num.fmt(worth))
        },
        note = "Assumes quarterly compounding as most banks use. Check your bank's terms and any tax deducted.",
    )
}
