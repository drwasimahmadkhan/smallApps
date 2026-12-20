package com.smallapps.schoolfeetracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail

data class Child(val name: String, val fee: Double, val paidMonths: Int)

fun buildSpec() = AppSpec(
    title = "School Fee Tracker",
    tagline = "Fees per child",
    fields = listOf(
        Field("kids", "Children: name, monthly fee, months paid", FieldType.MULTILINE, "Ali, 12500, 5\nFatima, 9800, 6\nHassan, 7500, 4"),
        Field("months", "Months of the school year so far", default = "6"),
        Field("year", "Months in the school year", default = "12"),
        Field("annual", "Yearly charges per child (books, exam, etc.)", default = "8000"),
    ),
) { v ->
    val kids = v["kids"].orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.fields(line, 3)
        if (p.size != 3) fail("Line ${i + 1}: write name, monthly fee, months paid, like \"Ali, 12500, 5\" (no commas inside the fee).")
        Child(p[0].ifEmpty { "Child ${i + 1}" }, Num.parse(p[1], "Fee on line ${i + 1}", min = 0.0, max = 1e9), Num.parseInt(p[2], "Months paid on line ${i + 1}", min = 0, max = 24))
    }
    if (kids.isEmpty()) fail("Add at least one child.")
    val sofar = Num.parseInt(v["months"], "Months so far", min = 0, max = 24)
    val year = Num.parseInt(v["year"], "Months in the year", min = 1, max = 24)
    if (sofar > year) fail("Months so far cannot be more than the months in the school year.")
    val annual = Num.parse(v["annual"], "Yearly charges", min = 0.0, max = 1e9)
    kids.firstOrNull { it.paidMonths > year }?.let { fail("${it.name} has ${it.paidMonths} months paid, more than the $year months in the school year.") }
    val paidSoFar = kids.sumOf { minOf(it.paidMonths, year) * it.fee }
    val leftYear = kids.sumOf { (year - it.paidMonths).coerceAtLeast(0) * it.fee }
    val ahead = kids.filter { it.paidMonths > sofar }
    val due = kids.sumOf { (sofar - it.paidMonths).coerceAtLeast(0) * it.fee }
    Output(
        items = listOf("Due now" to Num.fmt(due, 0), "Per month for all" to Num.fmt(kids.sumOf { it.fee }, 0),
            "Whole year for all" to Num.fmt(kids.sumOf { it.fee * year + annual }, 0),
            "Monthly fees paid so far" to Num.fmt(paidSoFar, 0), "Monthly fees left this year" to Num.fmt(leftYear, 0),
            "Paid ahead" to if (ahead.isEmpty()) "No one" else ahead.joinToString { "${it.name} (${it.paidMonths - sofar} month${if (it.paidMonths - sofar == 1) "" else "s"})" }),
        columns = listOf("Child", "Paid up to", "Months due", "Amount due"),
        rows = kids.map { listOf(it.name, if (it.paidMonths == 0) "Nothing yet" else "Month ${it.paidMonths}", "${(sofar - it.paidMonths).coerceAtLeast(0)}", Num.fmt((sofar - it.paidMonths).coerceAtLeast(0) * it.fee, 0)) },
        note = "Many schools add a fine after the 10th. Keep the paid fee vouchers until the year ends.",
    )
}
