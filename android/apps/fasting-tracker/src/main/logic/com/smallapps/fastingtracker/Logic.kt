package com.smallapps.fastingtracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDateTime
import java.time.format.DateTimeFormatter
import java.time.temporal.ChronoUnit
import java.util.Locale

fun parseTime(s: String?, label: String): Int {
    val m = Regex("""^(\d{1,2})[:.](\d{2})$""").matchEntire(s?.trim() ?: "") ?: fail("Enter $label as a 24-hour time, like 20:00.")
    val h = m.groupValues[1].toInt(); val min = m.groupValues[2].toInt()
    if (h > 23 || min > 59) fail("$label is not a real time; use 00:00 to 23:59.")
    return h * 60 + min
}

fun at(date: String?, time: String?, label: String): LocalDateTime =
    Dates.parse(date, "$label date").atStartOfDay().plusMinutes(parseTime(time, "$label time").toLong())

fun dur(min: Long) = when { min < 60 -> "$min min"; min % 60 == 0L -> "${min / 60} h"; else -> "${min / 60} h ${min % 60} min" }

private val stamp = DateTimeFormatter.ofPattern("EEE d MMM, HH:mm", Locale.US)

/** Fasting hours for a plan like "16:8" or "23:1 (one meal a day)". */
fun planHours(plan: String?, custom: String?): Int =
    if (plan == null || plan.startsWith("Custom")) Num.parseInt(custom, "Custom fasting hours", min = 12, max = 36)
    else plan.substringBefore(":").toIntOrNull() ?: fail("Pick a fasting plan.")

data class Fast(val start: LocalDateTime, val end: LocalDateTime) { val minutes get() = ChronoUnit.MINUTES.between(start, end) }

/** Lines like "2026-12-10 20:00, 2026-12-11 12:30". */
fun parseLog(text: String?): List<Fast> =
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim().split(Regex("""\s+""")) }
        if (p.size != 2 || p.any { it.size != 2 }) fail("Line ${i + 1}: write start and end, like \"2026-12-10 20:00, 2026-12-11 12:30\".")
        val f = Fast(at(p[0][0], p[0][1], "Line ${i + 1} start"), at(p[1][0], p[1][1], "Line ${i + 1} end"))
        if (f.minutes <= 0) fail("Line ${i + 1}: the end must be after the start.")
        if (f.minutes > 72 * 60) fail("Line ${i + 1}: that fast is longer than 72 hours; check the dates.")
        f
    }.sortedBy { it.start }

fun buildSpec() = AppSpec(
    title = "Fasting Tracker",
    tagline = "Intermittent fasting timer",
    fields = listOf(
        Field("plan", "Plan (fasting:eating hours)", FieldType.SELECT, "16:8", listOf("14:10", "16:8", "18:6", "20:4", "23:1 (one meal a day)", "Custom")),
        Field("custom", "Custom fasting hours (for Custom)", default = "16"),
        Field("startDate", "This fast started on", FieldType.DATE, java.time.LocalDate.now().minusDays(1).toString()),
        Field("startTime", "at (24-hour time)", FieldType.TEXT, "20:00"),
        Field("nowDate", "Today", FieldType.DATE, Dates.today()),
        Field("nowTime", "Time now (24-hour)", FieldType.TEXT, java.time.LocalTime.now().let { String.format(Locale.US, "%02d:%02d", it.hour, it.minute) }),
        Field("log", "Past fasts: start, end", FieldType.MULTILINE,
            "2026-12-10 20:00, 2026-12-11 12:30\n2026-12-11 21:00, 2026-12-12 12:00\n2026-12-12 19:30, 2026-12-13 14:00\n2026-12-13 20:00, 2026-12-14 12:00\n2026-12-14 20:30, 2026-12-15 12:30",
            help = "Copy the current fast here when you break it."),
    ),
) { v ->
    val hours = planHours(v["plan"], v["custom"])
    val goal = hours * 60L
    val start = at(v["startDate"], v["startTime"], "Start")
    val now = at(v["nowDate"], v["nowTime"], "Now")
    val done = ChronoUnit.MINUTES.between(start, now)
    if (done > 72 * 60) fail("This fast started more than 3 days ago; check the start date and time.")
    val eatingHours = (24 - hours).coerceAtLeast(0)
    val goalEnd = start.plusMinutes(goal); val windowEnd = goalEnd.plusHours(eatingHours.toLong())
    val log = parseLog(v["log"])
    val met = log.count { it.minutes >= goal }
    val streak = log.reversed().takeWhile { it.minutes >= goal }.size
    val longest = log.maxByOrNull { it.minutes }
    val pct = (done.coerceAtLeast(0) * 100.0 / goal)
    val bar = (pct / 10).toInt().coerceIn(0, 10).let { "#".repeat(it) + ".".repeat(10 - it) }
    Output(
        items = listOf(
            "Fasted so far" to if (done < 0) "Not started; starts in ${dur(-done)}" else "${dur(done)} (${Num.fmt(pct, 0)}% of $hours h)",
            "Time left" to when {
                done < 0 -> "${dur(goal)} once it starts"
                done < goal -> "${dur(goal - done)}, until ${goalEnd.format(stamp)}"
                else -> "Goal reached ${if (done == goal) "just now" else "${dur(done - goal)} ago"}"
            },
            "Eating window" to "${goalEnd.format(stamp)} to ${windowEnd.format(stamp)} ($eatingHours h)",
            "Past fasts" to if (log.isEmpty()) "None logged" else "${log.size} logged, average ${dur(log.sumOf { it.minutes } / log.size)}",
            "Goal met" to "$met of ${log.size} ($hours h or more)",
            "Streak" to "$streak fast${if (streak == 1) "" else "s"} in a row",
            "Longest" to (longest?.let { "${dur(it.minutes)}, started ${it.start.toLocalDate()}" } ?: "—"),
        ),
        text = "[$bar] ${Num.fmt(Math.min(pct, 999.0), 0)}%",
        columns = listOf("Started", "Ended", "Length", "Goal"),
        rows = log.map { listOf(it.start.format(stamp), it.end.format(stamp), dur(it.minutes), if (it.minutes >= goal) "Met" else "Short by ${dur(goal - it.minutes)}") },
        note = "The app works out times from what you enter; it does not run in the background or ring. Drink water during the fast. " +
            "Do not fast if you are pregnant, breastfeeding, under 18, have diabetes on medicine or have had an eating disorder, unless a doctor agrees." +
            if (done > 24 * 60) " Fasts longer than 24 hours should only be done with a doctor's advice." else "",
    )
}
