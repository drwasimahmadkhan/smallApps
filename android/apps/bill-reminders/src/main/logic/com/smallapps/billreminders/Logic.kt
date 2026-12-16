package com.smallapps.billreminders

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.LocalDate
import java.time.temporal.ChronoUnit

data class Bill(val name: String, val due: LocalDate, val amount: Double?, val paid: Boolean)

/** Lines like "Electricity, 2026-12-22, 8500" and add ", paid" once paid. */
fun parseBills(text: String?): List<Bill> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }.toMutableList()
        val paid = p.last().equals("paid", true).also { if (it) p.removeAt(p.size - 1) }
        if (p.size !in 2..3) fail("Line ${i + 1}: write bill, YYYY-MM-DD, amount (and \"paid\" when paid).")
        Bill(p[0].ifEmpty { "Bill ${i + 1}" }, Dates.parse(p[1], "the due date on line ${i + 1}"), p.getOrNull(2)?.takeIf { it.isNotEmpty() }?.let { Num.parse(it, "Amount on line ${i + 1}", min = 0.0, max = 1e10) }, paid)
    }
    if (out.isEmpty()) fail("Add at least one bill.")
    return out.sortedBy { it.due }
}

fun buildSpec() = AppSpec(
    title = "Bill Reminders",
    tagline = "Utility bill due dates",
    fields = listOf(
        Field("bills", "Bills: name, due date, amount", FieldType.MULTILINE, "Electricity, 2026-12-22, 8500\nGas, 2026-12-18, 2400\nInternet, 2026-12-10, 3000, paid\nWater, 2026-12-28, 900\nMobile postpaid, 2026-12-14, 1500"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val bills = parseBills(v["bills"]); val open = bills.filter { !it.paid }
    val late = open.filter { it.due.isBefore(today) }
    Output(
        items = listOf("Unpaid" to "${open.size} bills, ${Num.fmt(open.sumOf { it.amount ?: 0.0 })}",
            "Overdue" to if (late.isEmpty()) "None" else late.joinToString { it.name },
            "Overdue amount" to Num.fmt(late.sumOf { it.amount ?: 0.0 }),
            "Due in the next 7 days" to Num.fmt(open.filter { ChronoUnit.DAYS.between(today, it.due) in 0..7 }.sumOf { it.amount ?: 0.0 }),
            "Next due" to (open.firstOrNull { !it.due.isBefore(today) }?.let { "${it.name}, ${Dates.long(it.due)}" } ?: "Nothing ahead")),
        columns = listOf("Bill", "Due", "Status", "Amount"),
        rows = bills.map { b ->
            val d = ChronoUnit.DAYS.between(today, b.due)
            listOf(b.name, b.due.toString(), when { b.paid -> "Paid"; d < 0 -> "${-d} days late"; d == 0L -> "Due today"; else -> "in $d days" }, b.amount?.let { Num.fmt(it) } ?: "")
        },
        note = "Paying after the due date usually adds a late payment surcharge on the next bill.",
    )
}
