package com.smallapps.rentaltracker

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

data class Rental(val item: String, val customer: String, val qty: Int, val rate: Double, val out: LocalDate, val due: LocalDate,
                  val deposit: Double, val returned: LocalDate?, val paid: Boolean)

/**
 * Lines like "Generator 5 kVA, Akram, 1, 3000, 2026-12-13, 2026-12-15, 5000": item, customer, quantity, rent per day for one,
 * out date, due back, deposit; then the return date once it comes back and "paid" once the account is settled.
 */
fun parseRentals(text: String?, today: LocalDate): List<Rental> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.fields(line, 7..9)
        val n = i + 1
        if (p.size !in 7..9 || p[0].isEmpty() || p[1].isEmpty())
            fail("Line $n: write item, customer, quantity, rent per day, out date, due back, deposit, like \"Chairs, Rizwan, 100, 15, 2026-12-12, 2026-12-14, 3000\".")
        val outDate = Dates.parse(p[4], "the out date on line $n")
        val due = Dates.parse(p[5], "the due-back date on line $n")
        if (outDate.isAfter(today)) fail("Line $n: the out date is after today. Add the rental when it goes out.")
        if (due.isBefore(outDate)) fail("Line $n: the due-back date is before the out date.")
        var returned: LocalDate? = null; var paid = false
        p.drop(7).filter { it.isNotEmpty() }.forEach { w ->
            when {
                w.equals("paid", true) -> paid = true
                Regex("""^\d{4}-\d{2}-\d{2}$""").matches(w) -> returned = Dates.parse(w, "the return date on line $n")
                else -> fail("Line $n: after the deposit write only the return date and \"paid\".")
            }
        }
        returned?.let { r ->
            if (r.isBefore(outDate)) fail("Line $n: the return date is before the out date.")
            if (r.isAfter(today)) fail("Line $n: the return date is after today.")
        }
        Rental(p[0], p[1], Num.parseInt(p[2], "Quantity on line $n", min = 1, max = 100000), Num.parse(p[3], "Rent per day on line $n", positive = true, max = 1e8),
            outDate, due, Num.parse(p[6], "Deposit on line $n", min = 0.0, max = 1e10), returned, paid)
    }
    if (out.isEmpty()) fail("Add at least one rental.")
    return out
}

/** Days charged: from the out date to the return date (or today), at least one day. */
fun daysCharged(r: Rental, today: LocalDate): Long = maxOf(1L, ChronoUnit.DAYS.between(r.out, r.returned ?: today))
fun lateDays(r: Rental, today: LocalDate): Long = maxOf(0L, ChronoUnit.DAYS.between(r.due, r.returned ?: today))
fun charge(r: Rental, today: LocalDate, fine: Double): Double = r.qty * (r.rate * daysCharged(r, today) + fine * lateDays(r, today))

private fun d(n: Long) = "$n day" + if (n == 1L) "" else "s"

fun buildSpec() = AppSpec(
    title = "Rental Tracker",
    tagline = "Items rented out",
    fields = listOf(
        Field("rentals", "Rentals: item, customer, qty, rent per day, out, due back, deposit, returned, paid", FieldType.MULTILINE,
            "Chairs, Rizwan, 100, 15, 2026-12-12, 2026-12-14, 3000, 2026-12-14\nShamiana 20x40, Rizwan, 1, 2500, 2026-12-12, 2026-12-14, 0, 2026-12-15\n" +
                "Generator 5 kVA, Akram, 1, 3000, 2026-12-13, 2026-12-15, 5000\nTables, Faisal, 20, 50, 2026-12-15, 2026-12-18, 1000\n" +
                "Crockery set, Akram, 2, 800, 2026-12-10, 2026-12-12, 0\nSound system, Nadeem, 1, 4000, 2026-12-05, 2026-12-06, 2000, 2026-12-06, paid",
            help = "Add the return date when it comes back, and \"paid\" when the account is settled."),
        Field("fine", "Late fine per item per day (on top of rent)", default = "0"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val list = parseRentals(v["rentals"], today)
    val fine = Num.parse(v["fine"], "Late fine", min = 0.0, max = 1e7)
    fun bal(r: Rental) = if (r.paid) 0.0 else charge(r, today, fine) - r.deposit
    val out = list.filter { it.returned == null }
    val overdue = out.filter { it.due.isBefore(today) }.sortedByDescending { lateDays(it, today) }
    val owed = list.filter { bal(it) > 0.005 }.groupBy { it.customer.lowercase() }.values
        .map { g -> g[0].customer to g.sumOf { bal(it) } }.sortedByDescending { it.second }
    Output(
        items = listOf(
            "Out now" to if (out.isEmpty()) "Nothing" else "${out.size}: ${out.joinToString(", ") { it.item }}",
            "Overdue" to overdue.joinToString(", ") { "${it.item}, ${it.customer} (${d(lateDays(it, today))})" }.ifEmpty { "None" },
            "Due back today" to out.filter { it.due == today }.joinToString(", ") { "${it.item}, ${it.customer}" }.ifEmpty { "None" },
            "To collect" to Num.fmt(owed.sumOf { it.second }, 0) + if (owed.isEmpty()) "" else " (" + owed.joinToString(", ") { "${it.first} ${Num.fmt(it.second, 0)}" } + ")",
            "Deposit to give back" to Num.fmt(list.filter { it.returned != null }.sumOf { maxOf(0.0, -bal(it)) }, 0),
            "Deposits held on items out" to Num.fmt(out.sumOf { it.deposit }, 0),
            "Rent earned (all rentals)" to Num.fmt(list.sumOf { charge(it, today, fine) }, 0),
        ),
        columns = listOf("Item", "Customer", "Qty", "Out", "Due back", "Days", "Charge", "Balance", "Status"),
        rows = (out.sortedBy { it.due } + list.filter { it.returned != null }.sortedBy { it.returned }).map { r ->
            val b = bal(r)
            val status = when {
                r.returned == null && r.due.isBefore(today) -> "Out, ${d(lateDays(r, today))} late"
                r.returned == null -> if (r.due == today) "Out, due today" else "Out, due in ${d(ChronoUnit.DAYS.between(today, r.due))}"
                r.paid -> "Closed"
                else -> "Returned" + if (lateDays(r, today) > 0) " ${d(lateDays(r, today))} late" else ""
            }
            listOf(r.item, r.customer, "${r.qty}", r.out.toString(), r.due.toString(), "${daysCharged(r, today)}", Num.fmt(charge(r, today, fine), 0),
                if (r.paid) "Settled" else if (b > 0.005) "Collect ${Num.fmt(b, 0)}" else if (b < -0.005) (if (r.returned == null) "Deposit covers it" else "Give back ${Num.fmt(-b, 0)}") else "Square", status)
        },
        note = "Rent counts whole days from the out date to the return date (today for items still out), at least one day. " +
            "Balance = rent so far + late fine − deposit. Items still out keep adding rent each day.",
    )
}
