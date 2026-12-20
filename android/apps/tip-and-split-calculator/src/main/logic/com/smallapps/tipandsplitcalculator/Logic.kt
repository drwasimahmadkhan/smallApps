package com.smallapps.tipandsplitcalculator

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import kotlin.math.ceil

fun buildSpec() = AppSpec(
    title = "Tip & Split Calculator",
    tagline = "Split a bill quickly",
    fields = listOf(
        Field("bill", "Bill amount", default = "4850"),
        Field("tax", "Tax or service charge % (if not in the bill)", default = "0"),
        Field("tip", "Tip %", default = "10"),
        Field("people", "Number of people", default = "4"),
        Field("round", "Round each share up to", FieldType.SELECT, "10", listOf("No rounding", "1", "10", "50", "100")),
    ),
) { v ->
    val bill = Num.parse(v["bill"], "Bill", positive = true, max = 1e10)
    val tax = bill * Num.parse(v["tax"], "Tax %", min = 0.0, max = 100.0) / 100
    val tip = bill * Num.parse(v["tip"], "Tip %", min = 0.0, max = 100.0) / 100
    val n = Num.parseInt(v["people"], "Number of people", min = 1, max = 1000)
    val total = bill + tax + tip
    val step = v["round"]?.toDoubleOrNull()
    val share = total / n
    val paid = if (step == null) share else ceil(share / step - 1e-9) * step
    Output(
        items = listOf("Total with tax and tip" to Num.fmt(total), "Each person pays" to Num.fmt(paid), "Tip" to Num.fmt(tip)) +
            (if (step != null && paid * n - total > 0.005) listOf("Extra from rounding" to Num.fmt(paid * n - total)) else emptyList()),
        columns = listOf("Part", "Amount"), rows = listOf(listOf("Bill", Num.fmt(bill)), listOf("Tax / service", Num.fmt(tax)), listOf("Tip", Num.fmt(tip)), listOf("Exact share", Num.fmt(share)),
            listOf("Collected", Num.fmt(paid * n))),
        note = "Tax and tip are both worked out on the bill before tax.",
    )
}
