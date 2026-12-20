package com.smallapps.birthdayreminder

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.LocalDate
import java.time.MonthDay
import java.time.temporal.ChronoUnit

data class Person(val name: String, val day: MonthDay, val year: Int?, val born: LocalDate? = null)

/** Lines like "Ammi, 1962-03-14" or "Sara, 03-14" when the year isn't known. */
fun parsePeople(text: String?): List<Person> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val k = line.lastIndexOf(','); if (k <= 0) fail("Line ${i + 1}: write name, date, like \"Ammi, 1962-03-14\" or \"Sara, 03-14\".")
        val d = line.substring(k + 1).trim()
        val full = Regex("""^\d{4}-\d{2}-\d{2}$""").matches(d)
        val born = if (full) Dates.parse(d, "the date on line ${i + 1}") else null
        val md = born?.let { MonthDay.from(it) } ?: try { MonthDay.parse("--$d") } catch (e: java.time.DateTimeException) { fail("Line ${i + 1}: write the date as YYYY-MM-DD or MM-DD.") }
        val name = line.substring(0, k).trim()
        Person(name, md, born?.year, born)
    }
    if (out.isEmpty()) fail("Add at least one birthday.")
    return out
}

/** Next birthday on or after today; 29 February falls on 28 February in other years. */
fun next(p: Person, today: LocalDate): LocalDate {
    fun inYear(y: Int) = if (p.day.isValidYear(y)) p.day.atYear(y) else LocalDate.of(y, 2, 28)
    val d = inYear(today.year)
    return if (d.isBefore(today)) inYear(today.year + 1) else d
}

fun buildSpec() = AppSpec(
    title = "Birthday Reminder",
    tagline = "Birthdays with notifications",
    fields = listOf(
        Field("list", "Birthdays: name, date", FieldType.MULTILINE, "Ammi, 1962-03-14\nAbbu, 1958-12-28\nSara, 2015-01-05\nUncle Javed, 07-22\nZara, 2020-02-29\nBest friend Hina, 1994-12-16"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
        Field("ahead", "Remind this many days before", default = "7"),
    ),
) { v ->
    val today = Dates.parse(v["today"], "today"); val ahead = Num.parseInt(v["ahead"], "Days before", min = 0, max = 60)
    val people = parsePeople(v["list"])
    if (people.size > 500) fail("Keep 500 birthdays or fewer.")
    // A full birth date must not be in the future (this also catches a date later this year).
    people.firstOrNull { it.born != null && it.born.isAfter(today) }?.let { fail("${it.name}'s birth date ${it.born} is after today.") }
    val list = people.map { it to next(it, today) }.sortedBy { it.second }
    val rows = list.map { (p, d) ->
        val days = ChronoUnit.DAYS.between(today, d)
        listOf(p.name, Dates.long(d), when (days) { 0L -> "Today"; 1L -> "Tomorrow"; else -> "In $days days" }, p.year?.let { "${d.year - it}" } ?: "—")
    }
    val near = list.filter { ChronoUnit.DAYS.between(today, it.second) <= ahead }
    Output(
        items = listOf("Today" to list.filter { it.second == today }.joinToString(", ") { it.first.name }.ifEmpty { "No birthdays" },
            "Within $ahead days" to near.filter { it.second != today }.joinToString(", ") { it.first.name }.ifEmpty { "None" },
            "Next" to (list.firstOrNull { it.second != today }?.let { "${it.first.name}, ${rows[list.indexOf(it)][2].lowercase()}" } ?: "—")),
        columns = listOf("Name", "Next birthday", "When", "Turns"), rows = rows,
        note = "This app cannot send notifications: open it to see who is coming up, or add the dates to your phone's calendar with a yearly reminder. Birthdays on 29 February are shown on 28 February in other years.",
    )
}
