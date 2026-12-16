package com.smallapps.contactfollowup

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.temporal.ChronoUnit

data class Contact(val name: String, val last: LocalDate, val due: LocalDate, val note: String, val line: Int)

/** Lines like "Ahmed (plumber), 2026-12-10, 2026-12-15, quote" or "Phupho Nasreen, 2026-11-20, 30": name, last spoke, call-back date or every N days, note. */
fun parseContacts(text: String?, today: LocalDate): List<Contact> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add at least one person, like \"Ahmed, 2026-12-10, 7\".")
    if (lines.size > 500) fail("Keep the list to 500 people or fewer.")
    return lines.mapIndexed { i, line ->
        val n = i + 1
        val p = line.split(",").map { it.trim() }
        if (p.size < 3 || p[0].isEmpty()) fail("Line $n: write name, last spoke (YYYY-MM-DD), call-back date or every how many days, like \"Ahmed, 2026-12-10, 7\".")
        val last = Dates.parse(p[1], "the last-spoke date on line $n")
        if (last.isAfter(today)) fail("Line $n: the last-spoke date is after today.")
        val due = if (p[2].contains("-")) Dates.parse(p[2], "the call-back date on line $n").also { if (it.isBefore(last)) fail("Line $n: the call-back date is before the last time you spoke.") }
            else last.plusDays(Num.parseInt(p[2].removeSuffix("days").removeSuffix("d").trim(), "Days between calls on line $n", min = 1, max = 3650).toLong())
        Contact(p[0], last, due, p.drop(3).joinToString(", "), i)
    }
}

private fun days(n: Long) = if (n == 1L) "1 day" else "$n days"

fun buildSpec() = AppSpec(
    title = "Contact Follow-up",
    tagline = "Remind to call people back",
    fields = listOf(
        Field("list", "People: name, last spoke, call back on (date) or every N days, note", FieldType.MULTILINE,
            "Ahmed (plumber), 2026-12-10, 2026-12-15, quote for bathroom\nPhupho Nasreen, 2026-11-20, 30\nBilal (client), 2026-12-12, 3, invoice follow-up\nDr Sana's clinic, 2026-12-01, 2026-12-20, report results\nUsman, 2026-10-01, 60",
            help = "After you call someone, change their last-spoke date to today."),
        Field("today", "Today", FieldType.DATE, Dates.today()),
        Field("window", "Show who is coming up within (days)", default = "7"),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val list = parseContacts(v["list"], today).sortedWith(compareBy({ it.due }, { it.line }))
    val window = Num.parseInt(v["window"], "Coming-up days", min = 1, max = 365)
    val now = list.filter { !it.due.isAfter(today) }
    val soon = list.filter { it.due.isAfter(today) && ChronoUnit.DAYS.between(today, it.due) <= window }
    val longest = list.maxByOrNull { ChronoUnit.DAYS.between(it.last, today) }!!
    Output(
        items = listOf(
            "Call now" to now.joinToString(", ") { it.name }.ifEmpty { "Nobody, all caught up" },
            "Coming up in ${days(window.toLong())}" to soon.joinToString(", ") { it.name }.ifEmpty { "Nobody" },
            "Longest since you spoke" to "${longest.name}, ${days(ChronoUnit.DAYS.between(longest.last, today))}",
            "People on the list" to "${list.size}",
        ),
        columns = listOf("Name", "Last spoke", "Call by", "Status", "Note"),
        rows = list.map { c ->
            val d = ChronoUnit.DAYS.between(today, c.due)
            listOf(c.name, c.last.toString(), c.due.toString(), when { d < 0 -> "Overdue ${days(-d)}"; d == 0L -> "Call today"; else -> "In ${days(d)}" }, c.note)
        },
        note = "This app does not ring or send notifications. Open it each morning to see who to call.",
    )
}
