package com.smallapps.examcountdown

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

data class Exam(val name: String, val date: LocalDate, val hours: Double)

fun days(n: Long) = if (n == 1L) "1 day" else "$n days"

/** Lines like "Physics, 2027-03-10, 30" (name, date, study hours still needed; hours may be left out). */
fun parseExams(text: String?): List<Exam> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.fields(line, 2..3)
        if (p.size !in 2..3) fail("Line ${i + 1}: write subject, YYYY-MM-DD, hours needed, like \"Physics, 2027-03-02, 30\".")
        if (p[0].length > 60) fail("Line ${i + 1}: keep the subject name to 60 characters.")
        Exam(p[0].ifEmpty { "Exam ${i + 1}" }, Dates.parse(p[1], "the date on line ${i + 1}"),
            p.getOrNull(2)?.takeIf { it.isNotEmpty() }?.let { Num.parse(it, "Hours on line ${i + 1}", min = 0.0, max = 10_000.0) } ?: 0.0)
    }
    if (out.isEmpty()) fail("Add at least one exam.")
    if (out.size > 100) fail("Keep the list to 100 exams.")
    return out.sortedBy { it.date }
}

fun buildSpec() = AppSpec(
    title = "Exam Countdown",
    tagline = "Days to exams with plan",
    fields = listOf(
        Field("exams", "Exams: subject, date, hours to study", FieldType.MULTILINE, "Physics, 2027-03-02, 30\nChemistry, 2027-03-05, 25\nMaths, 2027-03-09, 40"),
        Field("avail", "Hours you can study per day", default = "6"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val avail = Num.parse(v["avail"], "Study hours per day", min = 0.0, max = 24.0)
    val exams = parseExams(v["exams"])
    // Study days for an exam are the days from today up to the day before it (today counts as a study day).
    val ahead = exams.filter { it.date.isAfter(today) }
    val rows = exams.map { e ->
        val d = ChronoUnit.DAYS.between(today, e.date)
        listOf(e.name, e.date.toString(), when { d == 0L -> "Today"; d < 0 -> "Done"; else -> days(d) }, if (d > 0) Num.fmt(e.hours / d, 1) else "—")
    }
    // Feasibility (earliest exam first): by each exam date, its hours plus every earlier exam's must fit in the study days before it.
    var need = 0.0; var tight: Exam? = null; var short = 0.0
    for (e in ahead) {
        need += e.hours
        val room = ChronoUnit.DAYS.between(today, e.date) * avail
        if (need > room + 1e-9 && tight == null) { tight = e; short = need - room }
    }
    val lastDays = ahead.lastOrNull()?.let { ChronoUnit.DAYS.between(today, it.date) }
    val perDay = if (lastDays == null) 0.0 else ahead.sumOf { it.hours } / lastDays
    val todayExams = exams.filter { it.date == today }
    val next = when {
        todayExams.isNotEmpty() -> todayExams.joinToString(", ") { it.name } + " today"
        ahead.isNotEmpty() -> "${ahead[0].name} in ${days(ChronoUnit.DAYS.between(today, ahead[0].date))}"
        else -> "None ahead"
    }
    Output(
        items = listOf("Next exam" to next,
            "Study hours still needed" to Num.fmtSmart(ahead.sumOf { it.hours }),
            "Average hours a day needed" to Num.fmt(perDay, 1),
            "Plan fits" to if (tight == null) "Yes, with ${Num.fmt(avail, 1)} h a day" else "No: ${Num.fmt(short, 1)} h short before ${tight.name}"),
        columns = listOf("Subject", "Date", "Left", "Hours a day for it"), rows = rows,
        note = "Today counts as a study day; the exam day does not. Study first for the earliest exam, and keep a day before each paper for revision.",
    )
}
