package com.smallapps.hijricalendar

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.DateTimeException
import java.time.LocalDate
import java.time.chrono.HijrahChronology
import java.time.chrono.HijrahDate
import java.time.temporal.ChronoField
import java.time.temporal.ChronoUnit

val MONTHS = listOf("Muharram", "Safar", "Rabi al-Awwal", "Rabi al-Thani", "Jumada al-Ula", "Jumada al-Akhirah",
    "Rajab", "Shaban", "Ramadan", "Shawwal", "Dhul Qadah", "Dhul Hijjah")

data class Event(val month: Int, val day: Int, val name: String)

val EVENTS = listOf(
    Event(1, 1, "Islamic New Year"), Event(1, 10, "Ashura"), Event(3, 12, "Eid Milad-un-Nabi"),
    Event(7, 27, "Shab-e-Miraj"), Event(8, 15, "Shab-e-Barat"), Event(9, 1, "Ramadan begins"),
    Event(9, 27, "Laylat al-Qadr (27th night)"), Event(10, 1, "Eid ul Fitr"), Event(12, 9, "Day of Arafah"), Event(12, 10, "Eid ul Adha"),
)

data class Hijri(val year: Int, val month: Int, val day: Int, val monthLength: Int) {
    override fun toString() = "$day ${MONTHS[month - 1]} $year AH"
}

/** Umm al-Qura date for [g], shifted by [adjust] days for local moon sighting (-1 = your calendar is a day behind Saudi Arabia). */
fun toHijri(g: LocalDate, adjust: Int): Hijri {
    val h = try { HijrahDate.from(g.plusDays(adjust.toLong())) } catch (e: DateTimeException) { fail("That date is outside the Hijri calendar this app knows (1882 to 2174).") }
    return Hijri(h.get(ChronoField.YEAR), h.get(ChronoField.MONTH_OF_YEAR), h.get(ChronoField.DAY_OF_MONTH), h.lengthOfMonth())
}

fun toGregorian(year: Int, month: Int, day: Int, adjust: Int): LocalDate {
    if (year !in 1300..1599) fail("Use a Hijri year from 1300 to 1599.")
    if (month !in 1..12) fail("The Hijri month must be 1 to 12.")
    if (day !in 1..30) fail("A Hijri month has 29 or 30 days.")
    val h = try { HijrahChronology.INSTANCE.date(year, month, day) } catch (e: DateTimeException) {
        fail("${MONTHS[month - 1]} $year has only 29 days in the Umm al-Qura calendar.")
    }
    return LocalDate.from(h).minusDays(adjust.toLong())
}

/** "1-9-1448" or "1/9/1448" (day, month, year) */
fun parseHijri(s: String): Triple<Int, Int, Int> {
    val m = Regex("""^(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})$""").matchEntire(s.trim()) ?: fail("Write the Hijri date as day-month-year, like 1-9-1448 for 1 Ramadan 1448.")
    return Triple(m.groupValues[1].toInt(), m.groupValues[2].toInt(), m.groupValues[3].toInt())
}

data class Upcoming(val event: Event, val hijriYear: Int, val date: LocalDate)

fun upcoming(from: LocalDate, until: LocalDate, adjust: Int): List<Upcoming> {
    val y = toHijri(from, adjust).year
    return (y..y + 4).flatMap { yr -> EVENTS.map { Upcoming(it, yr, toGregorian(yr, it.month, it.day, adjust)) } }
        .filter { !it.date.isBefore(from) && !it.date.isAfter(until) }.sortedBy { it.date }
}

private fun away(n: Long) = when (n) { 0L -> "Today"; 1L -> "Tomorrow"; else -> "in $n days" }

fun buildSpec() = AppSpec(
    title = "Hijri Calendar",
    tagline = "Islamic dates and events",
    fields = listOf(
        Field("date", "Date", FieldType.DATE, Dates.today()),
        Field("adjust", "Moon sighting adjustment (days)", default = "0",
            help = "0 follows Saudi Arabia's Umm al-Qura calendar. Pakistan's dates are often one day later: enter -1 if your Islamic date is one day behind."),
        Field("months", "Show events for the next (months)", default = "12"),
        Field("convert", "Convert a Hijri date to Gregorian (day-month-year)", FieldType.TEXT, "", help = "Optional, like 1-9-1448 for 1 Ramadan 1448."),
    ),
) { v ->
    val g = Dates.parse(v["date"], "the date")
    if (g.year !in 1900..2150) fail("Use a date between 1900 and 2150.")
    val adjust = Num.parseInt(v["adjust"], "Adjustment", min = -3, max = 3)
    val months = Num.parseInt(v["months"], "Months ahead", min = 1, max = 60)
    val h = toHijri(g, adjust)
    val list = upcoming(g, g.plusMonths(months.toLong()), adjust)
    val ramadan = if (h.month == 9) "Ramadan day ${h.day} of ${h.monthLength}" else {
        val start = upcoming(g, g.plusYears(2), adjust).first { it.event.month == 9 && it.event.day == 1 }.date
        "${away(ChronoUnit.DAYS.between(g, start))} (${Dates.long(start)})"
    }
    val conv = v["convert"]?.trim().orEmpty().takeIf { it.isNotEmpty() }?.let { s ->
        val (dd, mm, yy) = parseHijri(s)
        "$dd ${MONTHS[mm.coerceIn(1, 12) - 1]} $yy AH" to Dates.long(toGregorian(yy, mm, dd, adjust))
    }
    Output(
        items = listOfNotNull(
            "Hijri date" to h.toString(),
            "Gregorian date" to Dates.long(g),
            "${MONTHS[h.month - 1]} ${h.year} has" to "${h.monthLength} days",
            "Next event" to (list.firstOrNull()?.let { "${it.event.name}, ${away(ChronoUnit.DAYS.between(g, it.date))} (${Dates.long(it.date)})" } ?: "None in this period"),
            "Ramadan" to ramadan,
            conv,
        ),
        columns = listOf("Event", "Hijri date", "Gregorian date", "When"),
        rows = list.map { listOf(it.event.name, "${it.event.day} ${MONTHS[it.event.month - 1]} ${it.hijriYear}", Dates.long(it.date), away(ChronoUnit.DAYS.between(g, it.date))) },
        note = "Dates follow the Umm al-Qura calendar plus your adjustment. Islamic dates depend on the moon being sighted, so the official " +
            "announcement (Ruet-e-Hilal in Pakistan) can move a date by a day. Shab-e-Miraj, Shab-e-Barat and Laylat al-Qadr are kept on the night that " +
            "begins at sunset the evening before the date shown.",
    )
}
