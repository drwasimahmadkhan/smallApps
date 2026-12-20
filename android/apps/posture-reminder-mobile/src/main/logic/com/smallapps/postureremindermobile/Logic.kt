package com.smallapps.postureremindermobile

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.ReminderPlan
import com.smallapps.common.Reminders
import com.smallapps.common.fail
import java.time.DayOfWeek
import java.time.LocalDate
import java.time.temporal.ChronoUnit
import java.util.Locale

/**
 * Short posture tips the nudges take in turn. They follow general workstation advice, such as the NHS guidance on
 * sitting correctly at a desk; nothing here is a treatment.
 */
val TIPS = listOf(
    "Sit back so the chair supports your lower back.",
    "Feet flat on the floor, knees about level with your hips.",
    "Top of the screen at about eye level, roughly an arm's length away.",
    "Relax your shoulders; keep your elbows close to your sides, bent about 90 degrees.",
    "Stand up, walk for a minute or two, and gently roll your shoulders back.",
    "On your phone? Raise it nearer eye level instead of bending your neck down.",
)

/** One logged stretch break: the day, its minutes and its line number. */
data class Stretch(val day: LocalDate, val minutes: Double, val line: Int)

/** Lines like "2026-12-18 10:30, 3" or "2026-12-18, 3" (date with an optional time, then minutes). */
fun parseStretches(text: String?, today: LocalDate): List<Stretch> {
    val lines = text.orEmpty().lines().map { it.trim() }.withIndex().filter { it.value.isNotEmpty() }
    if (lines.size > 5000) fail("The stretch log has more than 5,000 lines. Remove old lines.")
    return lines.map { (i, line) ->
        val n = i + 1
        val p = line.split(",").map { it.trim() }
        if (p.size != 2) fail("Stretch line $n: write the date (and time if you like), then minutes, like \"2026-12-18 10:30, 3\".")
        val dt = p[0].split(Regex("""\s+"""))
        if (dt.size > 2) fail("Stretch line $n: write the date, then an optional time, like 2026-12-18 10:30.")
        val day = Dates.parse(dt[0], "the date on stretch line $n")
        if (dt.size == 2) Reminders.parseTime(dt[1], "the time on stretch line $n")
        if (day.isAfter(today)) fail("Stretch line $n: the date is after today.")
        Stretch(day, Num.parse(p[1], "the minutes on stretch line $n", min = 0.5, max = 120.0), n)
    }
}

/** The nudge plan: every N minutes in work hours on work days, none in the quiet hours (blank quiet times mean none). */
fun posturePlan(v: Map<String, String>): ReminderPlan {
    val start = Reminders.parseTime(v["start"], "the work start time")
    val end = Reminders.parseTime(v["end"], "the work end time")
    val every = Num.parseInt(v["every"], "nudge every (minutes)", min = 15, max = 180)
    val days = Reminders.parseDays(v["days"], "work days")
    val qf = v["quietFrom"].orEmpty().trim().ifEmpty { null }?.let { Reminders.parseTime(it, "the quiet-from time") }
    val qt = v["quietTo"].orEmpty().trim().ifEmpty { null }?.let { Reminders.parseTime(it, "the quiet-until time") }
    return Reminders.every("Posture check", TIPS, every, start, end, days, qf, qt)
}

fun posturePlans(v: Map<String, String>): List<ReminderPlan> = listOf(posturePlan(v))

/** The longest time in work hours with no nudge (start to first, between nudges, last to end), with its two ends in minutes. */
fun longestGap(p: ReminderPlan): Triple<Int, Int, Int> {
    val len = Math.floorMod(p.to - p.from, 1440)
    val points = listOf(p.from) + Reminders.minutesOfDay(p) + listOf(p.from + len)
    return points.zipWithNext().map { (a, b) -> Triple(b - a, a, b) }.maxByOrNull { it.first }!!
}

/** Work days in a row, back from today, with at least one stretch; days off are skipped, and today counts only once logged. */
fun streak(byDay: Map<LocalDate, Int>, workDays: Set<DayOfWeek>, today: LocalDate): Int {
    var n = 0
    var d = today
    if ((byDay[today] ?: 0) == 0) d = d.minusDays(1)
    repeat(400) {
        if (d.dayOfWeek in workDays) {
            if ((byDay[d] ?: 0) == 0) return n
            n++
        }
        d = d.minusDays(1)
    }
    return n
}

private fun breaks(n: Int) = if (n == 1) "1 break" else "$n breaks"
private fun mins(m: Double) = "${Num.fmtSmart(Num.round(m, 1))} min"

fun buildSpec(today: LocalDate = LocalDate.now()) = AppSpec(
    title = "Posture Reminder (mobile)",
    tagline = "Periodic posture nudges",
    fields = listOf(
        Field("start", "Work starts", FieldType.TEXT, "09:00", help = "Like 09:00 or 9 am. The first nudge comes one gap later."),
        Field("end", "Work ends", FieldType.TEXT, "17:00"),
        Field("every", "Nudge every (minutes)", default = "45", help = "15 to 180 minutes. Many people aim to stand up at least every 30 to 60 minutes."),
        Field("days", "Work days", FieldType.TEXT, "Mon-Fri", help = "Like Mon-Fri, Mon-Sat or Mon, Wed, Fri."),
        Field("quietFrom", "No nudges from (lunch or prayer)", FieldType.TEXT, "13:00", help = "Leave both quiet times blank for none."),
        Field("quietTo", "No nudges until", FieldType.TEXT, "14:00"),
        Field("log", "Stretch log: date and time, minutes", FieldType.MULTILINE,
            "${today.minusDays(3)} 11:00, 3\n${today.minusDays(2)} 10:30, 2\n${today.minusDays(2)} 15:15, 3\n${today.minusDays(1)} 12:00, 5",
            help = "The Log buttons above add lines here. The time is optional."),
        Field("today", "Today", FieldType.DATE, today.toString()),
        Field("goal", "Daily goal (stretch breaks)", default = "4"),
    ),
) { v ->
    val plan = posturePlan(v)
    val day = Dates.parse(v["today"], "today")
    val log = parseStretches(v["log"], day)
    val goal = Num.parseInt(v["goal"], "the daily goal", min = 1, max = 30)
    val minutes = Reminders.minutesOfDay(plan)
    val (gap, gapFrom, gapTo) = longestGap(plan)
    val count = log.groupingBy { it.day }.eachCount()
    val total = log.groupBy { it.day }.mapValues { (_, s) -> s.sumOf { it.minutes } }
    val work = day.dayOfWeek in plan.days
    val todayN = count[day] ?: 0
    val monday = day.with(DayOfWeek.MONDAY)
    val week = log.filter { !it.day.isBefore(monday) }
    val weekDays = week.map { it.day }.distinct().size
    val s = streak(count, plan.days, day)
    Output(
        items = listOf(
            "Nudges on a work day" to "${minutes.size}, from ${Reminders.fmtTime(minutes.first())} to ${Reminders.fmtTime(minutes.last())}",
            "Longest time without a nudge" to "$gap minutes (${Reminders.fmtTime(gapFrom)} to ${Reminders.fmtTime(gapTo)})",
            "Work days" to Reminders.describeDays(plan.days),
            "Today" to (if (work) "" else "Day off: ") + "${breaks(todayN)}, ${mins(total[day] ?: 0.0)}" + (if (work) " (goal $goal)" else ""),
            "This week (from Monday)" to "${breaks(week.size)}, ${mins(week.sumOf { it.minutes })}, on $weekDays ${if (weekDays == 1) "day" else "days"}",
            "Streak" to if (s == 0) "No streak yet" else "$s work ${if (s == 1) "day" else "days"} in a row with a stretch",
        ),
        text = (if (work) "Today's nudges: " + minutes.joinToString(", ") { Reminders.fmtTime(it) } else "No nudges today (not a work day).") +
            "\n\nTips the nudges take in turn:\n" + TIPS.withIndex().joinToString("\n") { "${it.index + 1}. ${it.value}" },
        columns = listOf("Date", "Day", "Breaks", "Minutes", "Goal"),
        rows = (6 downTo 0).map { back ->
            val d = day.minusDays(back.toLong())
            val n = count[d] ?: 0
            val goalText = when {
                d.dayOfWeek !in plan.days -> "Day off"
                n >= goal -> "Met"
                d == day -> "Not yet"
                else -> "Missed"
            }
            listOf(d.toString(), d.dayOfWeek.name.take(3).lowercase(Locale.US).replaceFirstChar { it.uppercaseChar() },
                n.toString(), Num.fmtSmart(Num.round(total[d] ?: 0.0, 1)), goalText)
        },
        note = "Nudges only, not medical advice. The tips follow general workstation advice, such as the NHS guidance on sitting " +
            "correctly at a desk. If you have pain, numbness or tingling, see a doctor or physiotherapist.",
    )
}
