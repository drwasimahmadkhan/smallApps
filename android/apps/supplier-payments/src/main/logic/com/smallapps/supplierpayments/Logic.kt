package com.smallapps.supplierpayments

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.temporal.ChronoUnit

data class Bill(val supplier: String, val amount: Double, val paid: Double, val due: java.time.LocalDate)

/** Lines like "Ahmed Traders, 85000, 50000, 2026-12-10" (supplier, bill amount, paid so far, due date). */
fun parseBills(text: String?): List<Bill> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.fields(line, 4)
        if (p.size != 4 || p[0].isEmpty()) fail("Line ${i + 1}: write supplier, bill, paid, due date, like \"Ahmed Traders, 85000, 50000, 2026-12-10\".")
        val amt = Num.parse(p[1], "Bill on line ${i + 1}", positive = true, max = 1e12)
        val paid = Num.parse(p[2], "Paid on line ${i + 1}", min = 0.0, max = 1e12)
        if (paid > amt + 0.005) fail("Line ${i + 1}: paid is more than the bill.")
        Bill(p[0], amt, paid, Dates.parse(p[3], "the due date on line ${i + 1}"))
    }
    if (out.isEmpty()) fail("Add at least one bill.")
    return out
}

fun days(n: Long) = if (n == 1L) "1 day" else "$n days"

fun buildSpec() = AppSpec(
    title = "Supplier Payments",
    tagline = "Dues to suppliers",
    fields = listOf(
        Field("bills", "Bills: supplier, amount, paid, due date", FieldType.MULTILINE,
            "Ahmed Traders, 85000, 50000, 2026-12-10\nAl-Noor Oil Mills, 120000, 120000, 2026-12-05\nKhan Dairy, 36000, 0, 2026-12-20\nAhmed Traders, 40000, 0, 2026-12-31\nCity Packaging, 18500, 8500, 2026-12-01"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
        Field("soon", "Show as due soon within (days)", default = "7"),
    ),
) { v ->
    val bills = parseBills(v["bills"]); val today = Dates.parse(v["today"], "today")
    val soon = Num.parseInt(v["soon"], "Days", min = 0, max = 365)
    val open = bills.filter { it.amount - it.paid > 0.005 }.sortedBy { it.due }
    fun left(b: Bill) = b.amount - b.paid
    val overdue = open.filter { it.due.isBefore(today) }
    val dueSoon = open.filter { !it.due.isBefore(today) && ChronoUnit.DAYS.between(today, it.due) <= soon }
    val bySupplier = open.groupBy { it.supplier.lowercase() }.map { (_, b) -> b[0].supplier to b.sumOf { left(it) } }.sortedByDescending { it.second }
    Output(
        items = listOf("Total still to pay" to Num.fmt(open.sumOf { left(it) }, 0), "Overdue" to "${Num.fmt(overdue.sumOf { left(it) }, 0)} on ${overdue.size} bill${if (overdue.size == 1) "" else "s"}",
            "Due in the next $soon days" to Num.fmt(dueSoon.sumOf { left(it) }, 0), "Owe most to" to (bySupplier.firstOrNull()?.let { "${it.first} (${Num.fmt(it.second, 0)})" } ?: "Nobody"),
            "Paid so far on these bills" to "${Num.fmt(bills.sumOf { it.paid }, 0)} of ${Num.fmt(bills.sumOf { it.amount }, 0)}",
            "Bills fully paid" to "${bills.size - open.size} of ${bills.size}"),
        columns = listOf("Supplier", "Left to pay", "Due", "Status"),
        rows = open.map { b ->
            val d = ChronoUnit.DAYS.between(today, b.due)
            listOf(b.supplier, Num.fmt(left(b), 0), b.due.toString(), when { d < 0 -> "${days(-d)} late"; d == 0L -> "Due today"; else -> "In ${days(d)}" })
        },
        note = "Fully paid bills are left out of the list.",
    )
}
