package com.smallapps.committeebctracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.YearMonth

fun buildSpec() = AppSpec(
    title = "Committee (BC) Tracker",
    tagline = "Rotating savings committee records",
    fields = listOf(
        Field("members", "Members in payout order, one per line", FieldType.MULTILINE, "Ayesha\nBilal\nYou\nFatima\nHamza\nSana"),
        Field("amount", "Each member pays per month", default = "10000"),
        Field("start", "First month (YYYY-MM)", FieldType.TEXT, "2026-10"),
        Field("me", "Your name in the list", FieldType.TEXT, "You"),
        Field("now", "This month (YYYY-MM)", FieldType.TEXT, Dates.today().substring(0, 7)),
    ),
) { v ->
    val members = v["members"].orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (members.size < 2) fail("Add at least two members.")
    fun ym(s: String?, l: String) = try { YearMonth.parse(s?.trim() ?: "") } catch (e: Exception) { fail("Enter $l as YYYY-MM.") }
    val start = ym(v["start"], "the first month"); val now = ym(v["now"], "this month")
    val amount = Num.parse(v["amount"], "Monthly amount", positive = true, max = 1e10)
    val pot = amount * members.size
    val idx = (now.year - start.year) * 12 + now.monthValue - start.monthValue
    val me = v["me"].orEmpty().trim()
    val myTurn = members.indexOfFirst { it.equals(me, ignoreCase = true) }
    val paidMonths = (idx + 1).coerceIn(0, members.size)
    Output(
        items = listOf("Pot each month" to Num.fmt(pot),
            "This month goes to" to when { idx < 0 -> "Not started"; idx >= members.size -> "Committee finished"; else -> members[idx] },
            "Your turn" to if (myTurn < 0) "Name not in list" else start.plusMonths(myTurn.toLong()).toString(),
            "You have paid" to "${Num.fmt(paidMonths * amount)} of ${Num.fmt(pot)}",
            "Your pot" to when { myTurn < 0 -> "—"; idx > myTurn -> "Received"; idx == myTurn -> "Receiving this month"; else -> "In ${myTurn - idx} months" }),
        columns = listOf("Month", "Receives", "Pot"),
        rows = members.mapIndexed { i, m -> listOf(start.plusMonths(i.toLong()).toString() + if (i == idx) " ←" else "", m, Num.fmt(pot)) },
        note = "Everyone pays the same total and receives the same pot once; only the timing differs.",
    )
}
