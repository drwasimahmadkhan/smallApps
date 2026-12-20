package com.smallapps.pregnancyweektracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.LocalDate
import java.time.temporal.ChronoUnit

/**
 * Size comparisons follow the widely used week-by-week fruit charts (as BabyCenter publishes): lengths are
 * crown to rump up to 20 weeks and crown to heel from 20 weeks. Scan windows follow NHS guidance; term
 * definitions follow ACOG (early term from 37 weeks).
 */
val MILESTONES = mapOf(
    4 to "Pregnancy test usually turns positive", 6 to "Heartbeat may show on an ultrasound", 8 to "About the size of a raspberry (1.6 cm)",
    12 to "First scan for dating and screening, usually around 11-14 weeks", 14 to "Second trimester begins", 16 to "About the size of an avocado (11.6 cm)",
    20 to "Anomaly scan due (usually 18-21 weeks); about the size of a banana (25 cm)", 24 to "About the size of an ear of corn (30 cm)",
    28 to "Third trimester begins", 32 to "About the size of a squash (42 cm)", 37 to "Early term from 37 weeks",
    40 to "Due date", 42 to "Most doctors plan delivery by 42 weeks",
)

/** Trimesters as ACOG counts them: 1st to 13 weeks 6 days, 2nd to 27 weeks 6 days, then 3rd. */
data class Status(val due: LocalDate, val days: Long, val weeks: Long, val rest: Long, val trimester: Int)

fun status(lmp: LocalDate, today: LocalDate): Status {
    val days = ChronoUnit.DAYS.between(lmp, today)
    val w = days / 7
    return Status(lmp.plusDays(280), days, w, days % 7, if (w < 14) 1 else if (w < 28) 2 else 3)
}

fun buildSpec() = AppSpec(
    title = "Pregnancy Week Tracker",
    tagline = "Due date and weekly info",
    fields = listOf(
        Field("lmp", "First day of last period", FieldType.DATE, LocalDate.parse(Dates.today()).minusWeeks(10).toString()),
        Field("cycle", "Usual cycle length (days)", default = "28"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val cycle = Num.parseInt(v["cycle"], "Cycle length", min = 20, max = 45)
    val lmp = Dates.parse(v["lmp"], "Last period").plusDays((cycle - 28).toLong())
    val today = Dates.parse(v["today"], "Today")
    val s = status(lmp, today)
    if (s.days < 0) fail("The last period date is in the future.")
    if (s.weeks > 44) fail("That date is more than 44 weeks ago. Please check it.")
    val left = ChronoUnit.DAYS.between(today, s.due)
    Output(
        items = listOf(
            "Due date" to Dates.long(s.due), "Now" to "${s.weeks} weeks ${s.rest} days (trimester ${s.trimester})",
            (if (left >= 0) "Days to go" else "Days past due date") to Math.abs(left).toString(),
            "Week of pregnancy" to "Week ${s.weeks + 1}",
            "Conception around" to Dates.long(lmp.plusDays(14)),
            "Of 40 weeks done" to Num.pct(minOf(100.0, s.days / 2.8), 0),
        ),
        columns = listOf("Week", "Date", "What happens"),
        rows = MILESTONES.filterKeys { it >= s.weeks }.map { (w, t) -> listOf("$w", lmp.plusWeeks(w.toLong()).toString(), t) },
        note = (if (cycle != 28) "Dates are moved ${Math.abs(cycle - 28)} days ${if (cycle > 28) "later" else "earlier"} for your $cycle-day cycle. " else "") + "An estimate: only about 1 in 25 babies arrive on the due date. Your doctor or midwife may adjust it after the first scan.",
    )
}
