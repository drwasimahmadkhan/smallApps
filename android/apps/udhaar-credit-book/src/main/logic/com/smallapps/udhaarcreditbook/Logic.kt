package com.smallapps.udhaarcreditbook

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail

import com.smallapps.common.Dates
data class Entry(val person: String, val amount: Double, val date: java.time.LocalDate?)

/** Lines like "Aslam, +5000, 2026-11-02": + means you gave (they owe you), - means you took or they paid back. Date is optional. */
fun parseEntries(text: String?): List<Entry> =
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.fields(line, 2..3)
        if (p.size !in 2..3 || p[0].isEmpty() || (!p[1].startsWith("+") && !p[1].startsWith("-")))
            fail("Line ${i + 1}: write name, +amount or -amount, like \"Aslam, +5000\". + is money you gave, - is money you took or got back.")
        val n = Num.parse(p[1].drop(1), "Amount on line ${i + 1}", positive = true, max = 1e12)
        Entry(p[0], if (p[1].startsWith("-")) -n else n, p.getOrNull(2)?.takeIf { it.isNotEmpty() }?.let { Dates.parse(it, "the date on line ${i + 1}") })
    }

fun buildSpec() = AppSpec(
    title = "Udhaar (Credit) Book",
    tagline = "Track money given and taken",
    fields = listOf(
        Field("list", "Entries: name, +given or -taken/returned, date", FieldType.MULTILINE,
            "Aslam, +5000, 2026-10-02\nAslam, -2000, 2026-11-10\nSana, -15000, 2026-09-20\nSana, +5000, 2026-11-01\nBilal, +1200, 2026-12-01\nBilal, -1200, 2026-12-08"),
        Field("who", "Show history for (optional name)", FieldType.TEXT, ""),
    ),
) { v ->
    val list = parseEntries(v["list"]); if (list.isEmpty()) fail("Add at least one entry.")
    val people = list.groupBy { it.person.lowercase() }.map { (_, e) -> Triple(e[0].person, e.sumOf { it.amount }, e.mapNotNull { it.date }.maxOrNull()) }
    val toGet = people.filter { it.second > 0.005 }.sumOf { it.second }; val toGive = -people.filter { it.second < -0.005 }.sumOf { it.second }
    val who = v["who"].orEmpty().trim()
    if (who.isNotEmpty()) {
        val mine = list.filter { it.person.equals(who, ignoreCase = true) }
        if (mine.isEmpty()) fail("No entries for $who.")
        var bal = 0.0
        val hist = mine.map { e -> bal += e.amount; listOf(e.date?.toString() ?: "—", (if (e.amount > 0) "Gave " else "Took/got back ") + Num.fmt(Math.abs(e.amount), 0),
            when { bal > 0.005 -> "Owes you ${Num.fmt(bal, 0)}"; bal < -0.005 -> "You owe ${Num.fmt(-bal, 0)}"; else -> "Settled" }) }
        return@AppSpec Output(
            items = listOf("Balance with ${mine[0].person}" to hist.last()[2], "Entries" to "${mine.size}",
                "You gave in total" to Num.fmt(mine.filter { it.amount > 0 }.sumOf { it.amount }, 0), "You took or got back" to Num.fmt(-mine.filter { it.amount < 0 }.sumOf { it.amount }, 0)),
            columns = listOf("Date", "Entry", "Balance after"), rows = hist,
        )
    }
    Output(
        items = listOf("Others owe you" to Num.fmt(toGet, 0), "You owe others" to Num.fmt(toGive, 0),
            "Net" to (toGet - toGive).let { if (it >= 0) "${Num.fmt(it, 0)} in your favour" else "${Num.fmt(-it, 0)} you owe" }),
        columns = listOf("Person", "Balance", "Last entry"),
        rows = people.sortedByDescending { kotlin.math.abs(it.second) }.map { (n, b, d) ->
            listOf(n, when { b > 0.005 -> "Owes you ${Num.fmt(b, 0)}"; b < -0.005 -> "You owe ${Num.fmt(-b, 0)}"; else -> "Settled" }, d?.toString() ?: "—")
        },
    )
}
