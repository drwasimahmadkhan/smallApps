package com.smallapps.pillcounttracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.temporal.ChronoUnit

fun buildSpec() = AppSpec(
    title = "Pill Count Tracker",
    tagline = "Tablets left and refill date",
    fields = listOf(
        Field("left", "Tablets you have now", default = "45"),
        Field("date", "Date you counted them", FieldType.DATE, Dates.today()),
        Field("times", "Doses per day", default = "2"),
        Field("per", "Tablets per dose", default = "1"),
        Field("lead", "Days before running out to refill", default = "5"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val left = Num.parse(v["left"], "Tablets", min = 0.0, max = 100_000.0)
    val daily = Num.parse(v["times"], "Doses per day", positive = true, max = 24.0) * Num.parse(v["per"], "Tablets per dose", positive = true, max = 100.0)
    val lead = Num.parseInt(v["lead"], "Refill days", min = 0, max = 90)
    val counted = Dates.parse(v["date"], "Count date"); val today = Dates.parse(v["today"], "Today")
    if (today.isBefore(counted)) fail("The count date is after today.")
    val used = ChronoUnit.DAYS.between(counted, today) * daily
    val now = (left - used).coerceAtLeast(0.0)
    val days = (now / daily).toLong()
    val lastDay = today.plusDays(days - 1)
    val refill = today.plusDays((days - lead).coerceAtLeast(0))
    Output(
        items = listOf("Tablets left today" to Num.fmtSmart(now, 1), "Days covered" to "$days",
            "Last covered day" to if (days > 0) Dates.long(lastDay) else if (now > 0) "Not enough for a full day" else "Already out",
            "Refill by" to if (days - lead <= 0) "Now" else Dates.long(refill),
            "Tablets for 30 more days" to Num.fmtSmart(Math.max(0.0, daily * 30 - now), 1)),
        note = "Counts assume every dose is taken on time from the count date. Count again after a missed or extra dose.",
    )
}
