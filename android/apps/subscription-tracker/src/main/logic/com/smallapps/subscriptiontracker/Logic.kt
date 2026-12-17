package com.smallapps.subscriptiontracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.LocalDate
import java.time.temporal.ChronoUnit

data class Sub(val name: String, val price: Double, val months: Long, val start: LocalDate)

val CYCLES = mapOf("monthly" to 1L, "quarterly" to 3L, "6-monthly" to 6L, "yearly" to 12L)

/** Lines like "Netflix, 1100, monthly, 2026-03-14" (name, price, cycle, a past or next renewal date). */
fun parseSubs(text: String?): List<Sub> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.fields(line, 4)
        if (p.size != 4) fail("Line ${i + 1}: write name, price, monthly or yearly, a renewal date.")
        Sub(p[0].ifEmpty { "Subscription ${i + 1}" }, Num.parse(p[1], "Price on line ${i + 1}", min = 0.0, max = 1e10),
            CYCLES[p[2].lowercase()] ?: fail("Line ${i + 1}: the cycle must be one of ${CYCLES.keys.joinToString()}."), Dates.parse(p[3], "the date on line ${i + 1}"))
    }
    if (out.isEmpty()) fail("Add at least one subscription.")
    return out
}

/** The first renewal on or after [today], stepping by whole cycles from the date given (keeps month-end dates sane). */
fun nextRenewal(s: Sub, today: LocalDate): LocalDate {
    var k = 0L
    if (s.start.isBefore(today)) k = (ChronoUnit.MONTHS.between(s.start, today) / s.months)
    var d = s.start.plusMonths(k * s.months)
    while (d.isBefore(today)) { k++; d = s.start.plusMonths(k * s.months) }
    return d
}

fun buildSpec() = AppSpec(
    title = "Subscription Tracker",
    tagline = "Recurring payments and renewal alerts",
    fields = listOf(
        Field("subs", "Subscriptions: name, price, cycle, renewal date", FieldType.MULTILINE,
            "Netflix, 1100, monthly, 2026-03-14\nYouTube Premium, 479, monthly, 2026-07-02\nCloud storage, 6500, yearly, 2026-01-20\nGym, 15000, quarterly, 2026-10-05"),
        Field("soon", "Warn me this many days ahead", default = "7"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val soon = Num.parseInt(v["soon"], "Warning days", min = 0, max = 90)
    val subs = parseSubs(v["subs"]).map { it to nextRenewal(it, today) }.sortedBy { it.second }
    val monthly = subs.sumOf { it.first.price / it.first.months }
    val due = subs.filter { ChronoUnit.DAYS.between(today, it.second) <= soon }
    Output(
        items = listOf("Per month" to Num.fmt(monthly), "Per year" to Num.fmt(monthly * 12), "Next renewal" to subs.first().let { "${it.first.name}, ${Dates.long(it.second)}" },
            (if (soon == 0) "Renewing today" else "Renewing within $soon days") to if (due.isEmpty()) "None" else due.joinToString { it.first.name }),
        columns = listOf("Name", "Next", "Days", "Price"),
        rows = subs.map { (s, d) -> listOf(s.name, d.toString(), "${ChronoUnit.DAYS.between(today, d)}", Num.fmt(s.price)) },
        note = "Cancel a free trial a day or two before it renews, so you're not charged.",
    )
}
