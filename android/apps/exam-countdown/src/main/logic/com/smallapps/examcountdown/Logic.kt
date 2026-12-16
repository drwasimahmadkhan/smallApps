package com.smallapps.examcountdown

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.LocalDate
import java.time.temporal.ChronoUnit

data class Exam(val name: String, val date: LocalDate, val hours: Double)

/** Lines like "Physics, 2027-03-10, 30" (name, date, study hours still needed). */
fun parseExams(text: String?): List<Exam> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        if (p.size !in 2..3) fail("Line ${i + 1}: write subject, YYYY-MM-DD, hours needed.")
        Exam(p[0].ifEmpty { "Exam ${i + 1}" }, Dates.parse(p[1], "the date on line ${i + 1}"), p.getOrNull(2)?.let { Num.parse(it, "Hours on line ${i + 1}", min = 0.0, max = 10_000.0) } ?: 0.0)
    }
    if (out.isEmpty()) fail("Add at least one exam.")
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
    val avail = Num.parse(v["avail"], "Study hours", min = 0.0, max = 24.0)
    val exams = parseExams(v["exams"])
    val ahead = exams.filter { it.date.isAfter(today) }
    // Days before each exam are the study days; work for an exam can be done any day before it.
    val rows = exams.map { e ->
        val d = ChronoUnit.DAYS.between(today, e.date)
        listOf(e.name, e.date.toString(), when { d == 0L -> "Today"; d < 0 -> "Done"; else -> "$d days" }, if (d > 0) Num.fmt(e.hours / d, 1) else "—")
    }
    // Feasibility: by each exam date, the hours for it and every earlier exam must fit in the days available.
    var need = 0.0; var tight: Exam? = null
    for (e in ahead) { need += e.hours; if (need > ChronoUnit.DAYS.between(today, e.date) * avail + 1e-9 && tight == null) tight = e }
    val perDay = ahead.sumOf { it.hours } / (ahead.lastOrNull()?.let { ChronoUnit.DAYS.between(today, it.date) } ?: 1)
    Output(
        items = listOf("Next exam" to (ahead.firstOrNull()?.let { "${it.name} in ${ChronoUnit.DAYS.between(today, it.date)} days" } ?: "None ahead"),
            "Average hours per day" to Num.fmt(perDay, 1),
            "Plan fits" to if (tight == null) "Yes, with ${Num.fmt(avail, 1)} h a day" else "No: not enough time before ${tight!!.name}"),
        columns = listOf("Subject", "Date", "Left", "Hours a day"), rows = rows,
        note = "Study first for the earliest exam, and keep a day before each paper for revision.",
    )
}
