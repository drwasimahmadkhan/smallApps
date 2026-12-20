package com.smallapps.orderbook

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.temporal.ChronoUnit

data class Order(val customer: String, val item: String, val amount: Double, val advance: Double, val date: LocalDate,
                 val delivered: Boolean, val paid: Boolean, val cancelled: Boolean) {
    val balance get() = if (paid || cancelled) 0.0 else amount - advance
    val pending get() = !delivered && !cancelled
}

/** Lines like "Sana, Birthday cake 2 kg, 6500, 2000, 2026-12-18" then optional words: delivered, paid, cancelled. */
fun parseOrders(text: String?): List<Order> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.fields(line)
        if (p.size < 5 || p[0].isEmpty()) fail("Line ${i + 1}: write customer, item, amount, advance, delivery date, like \"Sana, Cake 2 kg, 6500, 2000, 2026-12-18\".")
        val words = p.drop(5).filter { it.isNotEmpty() }.map { it.lowercase() }
        words.firstOrNull { it !in setOf("delivered", "paid", "cancelled") }?.let { fail("Line ${i + 1}: \"$it\" is not understood. After the date use only delivered, paid or cancelled.") }
        val amount = Num.parse(p[2], "Amount on line ${i + 1}", positive = true, max = 1e10)
        val adv = Num.parse(p[3], "Advance on line ${i + 1}", min = 0.0, max = 1e10)
        if (adv > amount) fail("Line ${i + 1}: the advance is more than the order amount.")
        Order(p[0], p[1].ifEmpty { "Order ${i + 1}" }, amount, adv, Dates.parse(p[4], "the delivery date on line ${i + 1}"),
            "delivered" in words, "paid" in words, "cancelled" in words)
    }
    if (out.isEmpty()) fail("Add at least one order.")
    return out
}

fun status(o: Order, today: LocalDate): String {
    if (o.cancelled) return "Cancelled"
    if (o.delivered) return if (o.balance > 0.005) "Delivered, collect ${Num.fmt(o.balance, 0)}" else "Done"
    val d = ChronoUnit.DAYS.between(today, o.date)
    return when { d < 0 -> "${-d} day${if (d == -1L) "" else "s"} late"; d == 0L -> "Today"; d == 1L -> "Tomorrow"; else -> "in $d days" }
}

fun buildSpec() = AppSpec(
    title = "Order Book",
    tagline = "Customer orders and delivery",
    fields = listOf(
        Field("orders", "Orders: customer, item, amount, advance, delivery date", FieldType.MULTILINE,
            "Sana, Birthday cake 2 kg, 6500, 2000, 2026-12-18\nMrs Rizvi, 50 chicken patties, 4000, 4000, 2026-12-16\nKamran, Wedding mithai 10 kg, 18000, 5000, 2026-12-15\n" +
                "Hina, Cupcakes x24, 3600, 1000, 2026-12-12, delivered\nUsman, Brownies x12, 1800, 0, 2026-12-10, delivered, paid\nAyesha, Cake 1 kg, 3000, 1000, 2026-12-22\nBilal, Cookies, 1200, 0, 2026-12-14, cancelled",
            help = "Add \"delivered\" when it goes out and \"paid\" when the rest of the money is in."),
        Field("window", "Coming up within (days)", default = "3"),
        Field("showDone", "Show delivered and cancelled orders", FieldType.CHECK, "true"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val orders = parseOrders(v["orders"])
    val window = Num.parseInt(v["window"], "Days ahead", min = 1, max = 365)
    val today = Dates.parse(v["today"], "Today")
    val live = orders.filter { !it.cancelled }
    val pending = orders.filter { it.pending }
    fun days(o: Order) = ChronoUnit.DAYS.between(today, o.date)
    val shown = (pending.sortedBy { it.date } + orders.filter { !it.pending }.sortedBy { it.date }.sortedBy { it.cancelled })
        .filter { it.pending || v["showDone"] != "false" }
    Output(
        items = listOf(
            "Orders to deliver" to "${pending.size}",
            "Due today" to pending.filter { days(it) == 0L }.joinToString(", ") { it.customer }.ifEmpty { "None" },
            "Late" to pending.filter { days(it) < 0 }.joinToString(", ") { it.customer }.ifEmpty { "None" },
            "Coming in the next $window days" to "${pending.count { days(it) in 1..window }}",
            "Balance to collect" to Num.fmt(live.sumOf { it.balance }, 0),
            "Advance received" to Num.fmt(live.sumOf { it.advance }, 0),
            "Total order value" to Num.fmt(live.sumOf { it.amount }, 0)),
        columns = listOf("Customer", "Item", "Delivery", "Status", "Balance"),
        rows = shown.map { listOf(it.customer, it.item, it.date.toString(), status(it, today), if (it.cancelled) "—" else Num.fmt(it.balance, 0)) },
        note = "Cancelled orders are left out of the totals. If you returned an advance, note it outside this book.",
    )
}
