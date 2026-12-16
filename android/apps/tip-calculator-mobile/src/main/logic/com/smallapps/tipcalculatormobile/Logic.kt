package com.smallapps.tipcalculatormobile

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

data class Tip(val tip: Double, val total: Double, val each: Double)

fun tip(bill: Double, pct: Double, people: Int, roundTo: Double): Tip {
    val t = bill * pct / 100
    var each = (bill + t) / people
    if (roundTo > 0) each = Math.ceil(each / roundTo - 1e-9) * roundTo
    return Tip(t, bill + t, each)
}

fun buildSpec() = AppSpec(
    title = "Tip Calculator (mobile)",
    tagline = "Tip and split",
    fields = listOf(
        Field("bill", "Bill amount", default = "4850"),
        Field("pct", "Tip (%)", default = "10"),
        Field("people", "People", default = "3"),
        Field("round", "Round each share up to", FieldType.SELECT, "10", listOf("0", "1", "10", "50", "100")),
    ),
) { v ->
    val r = tip(
        Num.parse(v["bill"], "Bill", positive = true, max = 1e10), Num.parse(v["pct"], "Tip", min = 0.0, max = 100.0),
        Num.parseInt(v["people"], "People", min = 1, max = 1000), v["round"]?.toDoubleOrNull() ?: 0.0,
    )
    val people = Num.parseInt(v["people"], "People", min = 1, max = 1000)
    val collected = r.each * people; val bill = r.total - r.tip
    Output(items = listOf("Each person pays" to Num.fmt(r.each), "Tip" to Num.fmt(r.tip), "Total with tip" to Num.fmt(r.total),
        "Collected after rounding" to Num.fmt(collected), "Actual tip" to "${Num.fmt(collected - bill)} (${Num.pct((collected - bill) / bill * 100, 1)})"))
}
