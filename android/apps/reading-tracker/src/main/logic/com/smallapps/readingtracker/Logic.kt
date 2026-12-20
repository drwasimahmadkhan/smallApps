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
    val today = Dates.parse(v["today"], "Today"); val start = Dates.parse(v["start"], "Start date")
    if (today.isBefore(start)) fail("Today is before the start date.")
    val log = parseLog(v["log"], start, today)
    val logged = log.sum()
    val read = minOf(logged, pages.toLong()).toInt()
    val days = ChronoUnit.DAYS.between(start, today) + 1
    val pace = read.toDouble() / days
    val left = pages - read
    val goal = v["goal"]?.trim()?.takeIf { it.isNotEmpty() }?.let { Dates.parse(it, "Finish by date") }
    val book = v["book"].orEmpty().trim().ifEmpty { "This book" }
    Output(
        items = listOf("Progress" to "$read of $pages pages (${Num.pct(if (left > 0) minOf(99.0, read * 100.0 / pages) else 100.0, 0)})", "Pace" to "${Num.fmt(pace, 1)} pages a day",
            "At this pace you finish" to when { left == 0 -> "Finished"; pace <= 0 -> "Start reading to see"; else -> Dates.long(today.plusDays(Math.ceil(left / pace).toLong())) }) +
            (if (goal != null && left > 0) {
                // Today's reading is taken as already logged, so the days left are tomorrow up to the finish date.
                val d = ChronoUnit.DAYS.between(today, goal)
                listOf("To finish by ${goal}" to when { d < 0 -> "Date passed"; d == 0L -> "All ${pagesText(left.toLong())} today"; else -> "${pagesText(Math.ceil(left.toDouble() / d).toLong())} a day" })
            } else emptyList()),
        text = "$book: ${"█".repeat(read * 20 / pages)}${"░".repeat(20 - read * 20 / pages)}",
        note = if (logged > pages) "You logged $logged pages, more than the book's $pages, so it is counted as finished. Check the log for a typo." else
            "Pace counts every day from the start date to today, including days with no reading.",
    )
}

/**
 * Lines are "pages" or "date: pages" (a space instead of the colon works too). Dated lines must fall between
 * the start date and today. Line numbers in messages are the lines as typed, blank lines included.
 */
fun parseLog(text: String?, start: java.time.LocalDate, today: java.time.LocalDate): List<Long> =
    text.orEmpty().lines().withIndex().filter { it.value.isNotBlank() }.map { (i, raw) ->
        val line = raw.trim()
        val parts = if (':' in line) line.split(':', limit = 2).map { it.trim() } else line.split(Regex("""\s+"""))
        if (parts.size > 2) fail("Line ${i + 1}: write the pages, or the date then the pages, like \"2026-12-01: 20\".")
        if (parts.size == 2) {
            val d = Dates.parse(parts[0], "the date on line ${i + 1}")
            if (d.isAfter(today)) fail("The date on line ${i + 1} is after today.")
            if (d.isBefore(start)) fail("The date on line ${i + 1} is before the start date. Move the start date back if you began earlier.")
        }
        Num.parseInt(parts.last(), "Pages on line ${i + 1}", min = 0, max = 100000).toLong()
    }

fun pagesText(n: Long) = if (n == 1L) "1 page" else "$n pages"
