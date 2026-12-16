package com.smallapps.readingtracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.temporal.ChronoUnit

fun buildSpec() = AppSpec(
    title = "Reading Tracker",
    tagline = "Pages read and books finished",
    fields = listOf(
        Field("book", "Book", FieldType.TEXT, "Atomic Habits"),
        Field("pages", "Total pages", default = "320"),
        Field("start", "Started on", FieldType.DATE, "2026-12-01"),
        Field("log", "Pages read each day (one number per line, or date: pages)", FieldType.MULTILINE, "2026-12-01: 20\n2026-12-03: 35\n2026-12-06: 40\n2026-12-10: 25\n2026-12-14: 30"),
        Field("goal", "Finish by (optional)", FieldType.TEXT, "2026-12-31"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val pages = Num.parseInt(v["pages"], "Total pages", min = 1, max = 100000)
    val log = v["log"].orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        if (line.contains(':')) Dates.parse(line.substringBefore(':'), "the date on line ${i + 1}")
        Num.parseInt(line.substringAfterLast(":").substringAfterLast(" ").trim(), "Pages on line ${i + 1}", min = 0, max = 100000)
    }
    val read = log.sum().coerceAtMost(pages)
    val today = Dates.parse(v["today"], "Today"); val start = Dates.parse(v["start"], "Start date")
    if (today.isBefore(start)) fail("Today is before the start date.")
    val days = ChronoUnit.DAYS.between(start, today) + 1
    val pace = read.toDouble() / days
    val left = pages - read
    val goal = v["goal"]?.trim()?.takeIf { it.isNotEmpty() }?.let { Dates.parse(it, "Finish by date") }
    val book = v["book"].orEmpty().trim().ifEmpty { "This book" }
    Output(
        items = listOf("Progress" to "$read of $pages pages (${Num.pct(read * 100.0 / pages, 0)})", "Pace" to "${Num.fmt(pace, 1)} pages a day",
            "At this pace you finish" to when { left == 0 -> "Finished"; pace <= 0 -> "Start reading to see"; else -> Dates.long(today.plusDays(Math.ceil(left / pace).toLong())) }) +
            (if (goal != null && left > 0) {
                val d = ChronoUnit.DAYS.between(today, goal)
                listOf("To finish by ${goal}" to if (d <= 0) "Date passed" else "${Math.ceil(left.toDouble() / d).toInt()} pages a day")
            } else emptyList()),
        text = "$book: ${"█".repeat(read * 20 / pages)}${"░".repeat(20 - read * 20 / pages)}",
    )
}
