package com.smallapps.weddingexpensetracker

import com.smallapps.common.Dates
import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail

data class Cost(val name: String, val total: Double, val paid: Double)

fun buildSpec() = AppSpec(
    title = "Wedding Expense Tracker",
    tagline = "Track wedding spending",
    fields = listOf(
        Field("budget", "Total budget", default = "2500000"),
        Field("costs", "Items: name, total cost, paid so far", FieldType.MULTILINE,
            "Venue (barat), 650000, 200000\nVenue (walima), 550000, 150000\nCatering extra dishes, 180000, 0\nBridal dress, 320000, 320000\nJewellery, 450000, 250000\nPhotography, 150000, 50000\nCards and gifts, 90000, 30000\nDecor and lights, 120000, 0"),
        Field("date", "Wedding date (optional)", FieldType.DATE, ""),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val budget = Num.parse(v["budget"], "Budget", positive = true, max = 1e11)
    val wedding = v["date"]?.takeIf { it.isNotBlank() }?.let { Dates.parse(it, "Wedding date") }
    val today = Dates.parse(v["today"], "Today")
    val costs = v["costs"].orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.fields(line, 2..3)
        if (p.size !in 2..3) fail("Line ${i + 1}: write item, total cost, paid so far.")
        val total = Num.parse(p[1], "Cost on line ${i + 1}", min = 0.0, max = 1e11)
        val paid = p.getOrNull(2)?.takeIf { it.isNotEmpty() }?.let { Num.parse(it, "Paid on line ${i + 1}", min = 0.0, max = 1e11) } ?: 0.0
        if (paid > total) fail("Line ${i + 1}: paid is more than the cost.")
        Cost(p[0].ifEmpty { "Item ${i + 1}" }, total, paid)
    }
    if (costs.isEmpty()) fail("Add at least one item.")
    val total = costs.sumOf { it.total }; val paid = costs.sumOf { it.paid }
    Output(
        items = listOf("Planned" to "${Num.fmt(total, 0)} of ${Num.fmt(budget, 0)}", "Paid" to Num.fmt(paid, 0), "Still to pay" to Num.fmt(total - paid, 0),
            "Budget left" to if (total <= budget) Num.fmt(budget - total, 0) else "Over by ${Num.fmt(total - budget, 0)}") +
            (wedding?.let { w ->
                val days = java.time.temporal.ChronoUnit.DAYS.between(today, w)
                if (days > 0) listOf("Days to the wedding" to "$days", "To pay each week" to Num.fmt((total - paid) / Math.ceil(days / 7.0), 0))
                else listOf("Days to the wedding" to if (days == 0L) "Today" else "Already passed")
            } ?: emptyList()),
        columns = listOf("Item", "Cost", "Paid", "Due", "Share"),
        rows = costs.sortedByDescending { it.total }.map { listOf(it.name, Num.fmt(it.total, 0), Num.fmt(it.paid, 0), Num.fmt(it.total - it.paid, 0), Num.pct(it.total / total * 100, 0)) },
        note = "Keep receipts for every advance and write the balance due date next to each item.",
    )
}
