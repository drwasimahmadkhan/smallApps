package com.smallapps.shopkhata

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.temporal.ChronoUnit

data class KhataEntry(val date: java.time.LocalDate, val customer: String, val amount: Double, val line: Int = 0)

/** Lines like "2026-11-05, Rashid, +3200": + is goods given on credit, - is a payment received. */
fun parseKhata(text: String?): List<KhataEntry> =
    text.orEmpty().lines().withIndex().filter { it.value.isNotBlank() }.map { (i, line) ->
        val p = Rows.fields(line.trim(), 3)
        if (p.size != 3 || p[1].isEmpty() || (!p[2].startsWith("+") && !p[2].startsWith("-")))
            fail("Line ${i + 1}: write date, customer, +credit or -payment, like \"2026-11-05, Rashid, +3200\".")
        val n = Num.parse(p[2].drop(1), "Amount on line ${i + 1}", positive = true, max = 1e12)
        KhataEntry(Dates.parse(p[0], "the date on line ${i + 1}"), p[1], if (p[2].startsWith("-")) -n else n, i + 1)
    }

fun buildSpec() = AppSpec(
    title = "Shop Khata",
    tagline = "Customer credit ledger",
    fields = listOf(
        Field("list", "Entries: date, customer, +credit / -payment", FieldType.MULTILINE,
            "2026-10-03, Rashid, +3200\n2026-10-20, Rashid, +1800\n2026-11-01, Rashid, -3000\n2026-09-15, Naseem Bibi, +6500\n2026-11-25, Haji Sahib, +2400\n2026-12-05, Haji Sahib, -2400\n2026-12-10, Kamran, +950"),
        Field("limit", "Credit limit per customer", default = "5000"),
        Field("days", "Flag if no payment for (days)", default = "30"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val list = parseKhata(v["list"]); if (list.isEmpty()) fail("Add at least one entry.")
    val limit = Num.parse(v["limit"], "Credit limit", positive = true, max = 1e12)
    val days = Num.parseInt(v["days"], "Days", min = 1, max = 3650)
    val today = Dates.parse(v["today"], "today")
    list.firstOrNull { it.date.isAfter(today) }?.let { fail("The date on line ${it.line} (${it.date}) is after today. Check the date or today's date.") }
    val rows = list.groupBy { it.customer.lowercase() }.map { (_, e) ->
        val bal = e.sumOf { it.amount }
        val lastPay = e.filter { it.amount < 0 }.maxOfOrNull { it.date }
        val since = lastPay ?: e.minOf { it.date }
        val quiet = ChronoUnit.DAYS.between(since, today)
        val flags = listOfNotNull(if (bal > limit) "over limit" else null, if (bal > 0.005 && quiet >= days) "no payment in $quiet days" else null)
        listOf(e[0].customer, Num.fmt(bal, 0), lastPay?.toString() ?: "Never", if (bal < -0.005) "Paid in advance" else if (bal <= 0.005) "Clear" else if (flags.isEmpty()) "OK" else flags.joinToString(", ").replaceFirstChar { it.uppercase() })
    }.sortedByDescending { it[1].replace(",", "").toDouble() }
    val due = rows.sumOf { maxOf(0.0, it[1].replace(",", "").toDouble()) }
    Output(
        items = listOf("Total to collect" to Num.fmt(due, 0), "Customers owing" to "${rows.count { it[1].replace(",", "").toDouble() > 0.005 }}",
            "Need a reminder" to "${rows.count { it[3] != "OK" && it[3] != "Clear" && it[3] != "Paid in advance" }}",
            "Credit given in total" to Num.fmt(list.filter { it.amount > 0 }.sumOf { it.amount }, 0),
            "Payments received" to Num.fmt(-list.filter { it.amount < 0 }.sumOf { it.amount }, 0),
            "Advance held for customers" to Num.fmt(rows.sumOf { maxOf(0.0, -it[1].replace(",", "").toDouble()) }, 0)),
        columns = listOf("Customer", "Balance", "Last payment", "Status"), rows = rows,
    )
}
