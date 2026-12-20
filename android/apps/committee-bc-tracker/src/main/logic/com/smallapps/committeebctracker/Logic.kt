package com.smallapps.committeebctracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.YearMonth

private val ymPattern = Regex("""^(\d{4})-(\d{2})$""")

fun yearMonth(s: String?, label: String): YearMonth {
    val m = ymPattern.matchEntire(s?.trim() ?: "") ?: fail("Enter $label as YYYY-MM, like 2026-10.")
    val y = m.groupValues[1].toInt(); val mo = m.groupValues[2].toInt()
    if (y !in 1900..2200) fail("${label.replaceFirstChar { it.uppercase() }} must be between the years 1900 and 2200.")
    if (mo !in 1..12) fail("The month in $label must be from 01 to 12.")
    return YearMonth.of(y, mo)
}

private fun months(n: Int) = if (n == 1) "1 month" else "$n months"

fun buildSpec() = AppSpec(
    title = "Committee (BC) Tracker",
    tagline = "Rotating savings committee records",
    fields = listOf(
        Field("members", "Members in payout order, one per line", FieldType.MULTILINE, "Ayesha\nBilal\nYou\nFatima\nHamza\nSana",
            help = "Someone holding two shares is written twice, once at each of their payout months."),
        Field("amount", "Each share pays per month", default = "10000"),
        Field("start", "First month (YYYY-MM)", FieldType.TEXT, "2026-10"),
        Field("me", "Your name in the list", FieldType.TEXT, "You"),
        Field("now", "This month (YYYY-MM)", FieldType.TEXT, Dates.today().substring(0, 7)),
        Field("paid", "Paid this month, one name per line (optional)", FieldType.MULTILINE, "Ayesha\nBilal\nYou\nSana"),
    ),
) { v ->
    val members = v["members"].orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (members.size < 2) fail("Add at least two members.")
    if (members.size > 120) fail("A committee of more than 120 shares is not supported.")
    val start = yearMonth(v["start"], "the first month"); val now = yearMonth(v["now"], "this month")
    val amount = Num.parse(v["amount"], "the amount each share pays", positive = true, max = 1e10)
    val n = members.size
    val pot = amount * n
    val idx = (now.year - start.year) * 12 + now.monthValue - start.monthValue
    val me = v["me"].orEmpty().trim()
    val myTurns = members.indices.filter { members[it].equals(me, ignoreCase = true) }
    val shares = myTurns.size
    val monthsPaid = (idx + 1).coerceIn(0, n)
    val running = idx in 0 until n

    // Who has paid this month: every share of a listed name counts as paid.
    val paidNames = v["paid"].orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    paidNames.forEachIndexed { i, p -> if (members.none { it.equals(p, true) }) fail("\"$p\" on paid line ${i + 1} is not in the members list.") }
    val owing = members.filter { m -> paidNames.none { it.equals(m, true) } }

    val items = mutableListOf("Pot each month" to Num.fmt(pot, 0),
        "This month goes to" to when { idx < 0 -> "Not started (starts $start)"; idx >= n -> "Committee finished"; else -> members[idx] },
        "Your turn" + (if (shares > 1) "s ($shares shares)" else "") to if (shares == 0) "Name not in list" else myTurns.joinToString(", ") { start.plusMonths(it.toLong()).toString() },
        "You have paid, this month included" to if (shares == 0) "—" else "${Num.fmt(monthsPaid * amount * shares, 0)} of ${Num.fmt(n * amount * shares, 0)}",
        "Your pot" to when {
            shares == 0 -> "—"
            myTurns.any { it == idx } -> "Receiving this month"
            myTurns.any { it > idx } -> { val next = myTurns.first { it > idx }; val got = myTurns.count { it < idx }
                (if (got > 0) "Received $got of $shares; next " else "") + "in ${months(next - idx)} (${start.plusMonths(next.toLong())})" }
            else -> if (shares > 1) "Received all $shares" else "Received"
        })
    if (running && paidNames.isNotEmpty()) {
        items += "Collected this month" to "${Num.fmt((n - owing.size) * amount, 0)} of ${Num.fmt(pot, 0)}"
        items += "Still to pay this month" to if (owing.isEmpty()) "Everyone has paid" else "${owing.distinctBy { it.lowercase() }.joinToString(", ")} (${Num.fmt(owing.size * amount, 0)})"
    }
    Output(
        items = items,
        columns = listOf("Month", "Receives", "Pot"),
        rows = members.mapIndexed { i, m -> listOf(start.plusMonths(i.toLong()).toString() + if (i == idx) " ←" else "", m, Num.fmt(pot, 0)) },
        note = "Every share pays the same total and receives the same pot once; only the timing differs. " +
            "\"You have paid\" assumes every month up to this one is paid.",
    )
}
