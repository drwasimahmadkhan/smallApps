package com.smallapps.donotdisturbscheduler

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.QuietHours
import com.smallapps.common.QuietRule
import com.smallapps.common.Reminders
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.LocalTime
import java.time.format.DateTimeFormatter
import java.util.Locale

const val RULE_EXAMPLE = "Night: every day, 23:00, 07:00, priority only"

/**
 * The rules list: one "name: days, start, end, mode" a line. The name is optional; days are "every day", "Mon-Fri" or
 * "Mon, Wed, Fri"; times like 23:00 or 11 pm (an end earlier than the start runs past midnight); mode is priority only,
 * alarms only or total silence.
 */
fun parseRules(text: String?): List<QuietRule> {
    val lines = text.orEmpty().lines().map { it.trim() }.withIndex().filter { it.value.isNotEmpty() }
    if (lines.isEmpty()) fail("Add at least one rule, like \"$RULE_EXAMPLE\" (name, days, start, end, mode).")
    if (lines.size > QuietHours.MAX_RULES) fail("List ${QuietHours.MAX_RULES} rules or fewer.")
    return lines.map { (i, line) ->
        val n = i + 1
        val p = line.split(",").map { it.trim() }
        if (p.size < 4) fail("Line $n: write days, start, end and mode, like \"$RULE_EXAMPLE\".")
        val level = QuietHours.parseLevel(p.last(), "the mode on line $n")
        val end = Reminders.parseTime(p[p.size - 2], "the end time on line $n")
        val start = Reminders.parseTime(p[p.size - 3], "the start time on line $n")
        val head = p.dropLast(3).joinToString(", ")
        val name = if (':' in head) head.substringBefore(':').trim() else ""
        val dayText = head.substringAfter(':').trim()
        if (dayText.isEmpty()) fail("Line $n: say which days, like every day or Mon-Fri.")
        if (name.length > 30) fail("Line $n: keep the name to 30 characters or fewer.")
        val days = Reminders.parseDays(dayText, "the days on line $n")
        val r = try {
            QuietHours.rule(days, start, end, level, name.ifEmpty { "Rule $n" })
        } catch (e: com.smallapps.common.InputError) {
            fail("Line $n: ${e.message}")
        }
        r
    }
}

private val dayFmt = DateTimeFormatter.ofPattern("EEE d MMM", Locale.US)
private fun hhmm(t: LocalDateTime) = Reminders.fmtTime(t.hour * 60 + t.minute)

/** "23:00", or "Mon 07:00" when [t] is on another day than [day]. */
fun clock(t: LocalDateTime, day: LocalDate): String =
    if (t.toLocalDate() == day) hhmm(t) else t.format(DateTimeFormatter.ofPattern("EEE", Locale.US)) + " " + hhmm(t)

/** "7 h 30 min", "45 min", "0 min". */
fun fmtMinutes(m: Long): String = when {
    m < 60 -> "$m min"
    m % 60 == 0L -> "${m / 60} h"
    else -> "${m / 60} h ${m % 60} min"
}

/** Minutes of quiet time in each mode from [from] to [to] (overlaps counted once, in the stricter mode). */
fun minutesByLevel(rules: List<QuietRule>, from: LocalDateTime, to: LocalDateTime): Map<Int, Long> =
    QuietHours.segments(rules, from, to).groupBy { it.level }
        .mapValues { (_, s) -> s.sumOf { java.time.Duration.between(it.from, it.to).toMinutes() } }

/** Where two rules overlap in the 7 days from [from] (each weekday once): "Work and Jummah, Fri 13:00 to 14:30: Total silence wins". */
fun overlaps(rules: List<QuietRule>, from: LocalDate): List<String> {
    val out = ArrayList<String>()
    val start = from.atStartOfDay()
    val end = from.plusDays(7).atStartOfDay()
    for (i in rules.indices) for (j in i + 1 until rules.size) {
        val a = QuietHours.windows(rules[i], from.minusDays(1), from.plusDays(6))
        val b = QuietHours.windows(rules[j], from.minusDays(1), from.plusDays(6))
        for ((s1, e1) in a) for ((s2, e2) in b) {
            val s = maxOf(s1, s2, start)
            val e = minOf(e1, e2, end)
            if (!s.isBefore(e)) continue
            val wins = maxOf(rules[i].level, rules[j].level)
            out += "${rules[i].name} and ${rules[j].name}, ${s.format(DateTimeFormatter.ofPattern("EEE", Locale.US))} ${hhmm(s)} to " +
                "${clock(e, s.toLocalDate())}: ${QuietHours.levelName(wins)} wins"
        }
    }
    return out.distinct()
}

/** "Priority only until 07:00 (Night)" or "Not quiet". */
fun nowText(rules: List<QuietRule>, t: LocalDateTime): String {
    val level = QuietHours.levelAt(rules, t)
    if (level == 0) return "Not quiet"
    val names = QuietHours.activeRules(rules, t).map { rules[it].name }
    val until = QuietHours.quietUntil(rules, t)?.let { "until ${clock(it, t.toLocalDate())}" } ?: "with no end in the next week"
    return "${QuietHours.levelName(level)} $until (${names.joinToString(", ")})"
}

/** "today 23:00: Priority only" or "Mon 07:00: quiet hours end". */
fun nextText(rules: List<QuietRule>, t: LocalDateTime): String {
    val next = QuietHours.nextChange(rules, t) ?: return "No change in the next 8 days"
    val what = if (next.second == 0) "quiet hours end" else QuietHours.levelName(next.second)
    return "${Reminders.describeWhen(next.first, t)}: $what"
}

fun buildSpec(today: LocalDate = LocalDate.now(), now: LocalTime = LocalTime.now()) = AppSpec(
    title = "Do Not Disturb Scheduler",
    tagline = "Quiet hours schedule",
    fields = listOf(
        Field("rules", "Quiet-hours rules: name: days, start, end, mode", FieldType.MULTILINE,
            "$RULE_EXAMPLE\nWork: Mon-Fri, 09:00, 17:00, alarms only\nJummah: Fri, 13:00, 14:30, total silence",
            help = "One rule a line. Days: every day, Mon-Fri or Mon, Wed, Fri. Times like 23:00 or 11 pm; an end before the start runs past " +
                "midnight. Mode: priority only (calls and messages you allow in the phone's Do Not Disturb settings, and alarms), " +
                "alarms only, or total silence (no alarms either). Where rules overlap, the stricter mode wins. These are examples: replace them."),
        Field("today", "Today", FieldType.DATE, today.toString()),
        Field("now", "Time now", FieldType.TEXT, String.format(Locale.US, "%02d:%02d", now.hour, now.minute),
            help = "Set when the app opens; change it to see the schedule at another time."),
        Field("days", "Show the next N days", default = "7"),
    ),
) { v ->
    val rules = parseRules(v["rules"])
    val day = Dates.parse(v["today"], "today")
    val t = day.atStartOfDay().plusMinutes(Reminders.parseTime(v["now"], "the time now").toLong())
    val n = Num.parseInt(v["days"], "the number of days", min = 1, max = 14)
    val from = day.atStartOfDay()
    val to = day.plusDays(n.toLong()).atStartOfDay()
    val byLevel = minutesByLevel(rules, from, to)
    val total = byLevel.values.sum()
    val parts = (QuietHours.TOTAL downTo QuietHours.PRIORITY).filter { (byLevel[it] ?: 0) > 0 }
        .joinToString(", ") { "${QuietHours.levelName(it)} ${fmtMinutes(byLevel.getValue(it))}" }
    val over = overlaps(rules, day)
    val rows = QuietHours.segments(rules, from, to).map { s ->
        val names = QuietHours.activeRules(rules, s.from).map { rules[it].name }
        listOf(s.from.format(dayFmt), hhmm(s.from), clock(s.to, s.from.toLocalDate()), QuietHours.levelName(s.level), names.joinToString(", "))
    }
    Output(
        items = listOf(
            "Right now" to nowText(rules, t),
            "Next change" to nextText(rules, t),
            "Quiet time in the next $n ${if (n == 1) "day" else "days"}" to (if (total == 0L) "None" else "${fmtMinutes(total)} ($parts)"),
            "Overlapping rules" to (if (over.isEmpty()) "None" else over.take(3).joinToString("; ") + if (over.size > 3) "; and ${over.size - 3} more" else ""),
        ),
        columns = listOf("Day", "From", "To", "Mode", "Rules"),
        rows = rows,
        note = "The table shows the quiet hours as the phone will have them, from today 00:00, with overlaps merged (the stricter mode wins). " +
            "With Do Not Disturb access the app switches the mode at these times and puts back the mode it found at the end; " +
            "if you change Do Not Disturb yourself during quiet hours, the app leaves it as you set it until they end.",
    )
}
