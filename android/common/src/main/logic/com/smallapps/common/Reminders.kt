package com.smallapps.common

import java.time.DayOfWeek
import java.time.LocalDate
import java.time.LocalDateTime
import java.util.Locale

/**
 * One reminder schedule, in the phone's local time. Either fixed daily [times] (minutes after midnight, for
 * example a medicine at 08:00 and 20:00) or every [everyMinutes] minutes inside a window from [from] to [to]
 * (for example water every 60 minutes between waking and sleeping). In a window the first reminder comes one
 * interval after [from] and the last one before [to]; a window whose end is earlier than its start runs past
 * midnight (a night shift from 22:00 to 06:00) and belongs to the day it starts on.
 *
 * Reminders fire only on [days] (the day a window starts), only from [firstDay] to [lastDay] when those are set
 * (a medicine course), and never in the quiet hours from [quietFrom] up to [quietTo] (which may also run past
 * midnight). Build plans with [Reminders.every] or [Reminders.daily], which check the values and refuse bad ones
 * with a friendly message.
 */
data class ReminderPlan(
    val title: String,
    val messages: List<String>,
    val times: List<Int> = emptyList(),
    val everyMinutes: Int = 0,
    val from: Int = 0,
    val to: Int = 0,
    val days: Set<DayOfWeek> = Reminders.ALL_DAYS,
    val firstDay: LocalDate? = null,
    val lastDay: LocalDate? = null,
    val quietFrom: Int? = null,
    val quietTo: Int? = null,
)

/**
 * The schedule maths behind the shared reminder notifications (see ReminderEngine in the Android code).
 * Everything here is pure: times are LocalDateTime values in the phone's own time zone, so the tests can pass
 * fixed dates and times.
 */
object Reminders {
    /** Shortest gap between two reminders of one plan, in minutes. */
    const val MIN_INTERVAL = 15

    /** Most reminders all plans together may give on any one day. */
    const val MAX_PER_DAY = 48

    /** A reminder that is more than this many minutes late (the phone was off, or Android held the alarm) is skipped. */
    const val GRACE_MINUTES = 60

    /** When the next reminder is this close or closer, the alarm is set for it directly; farther ones are approached in halves. */
    const val APPROACH_MS = 20 * 60 * 1000L

    val ALL_DAYS: Set<DayOfWeek> = DayOfWeek.values().toSet()

    // ----- Reading and writing times and days -----

    private val clock24 = Regex("""^(\d{1,2})[:.](\d{2})$""")
    private val clock12 = Regex("""^(\d{1,2})(?:[:.](\d{2}))?\s*([ap])\.?\s*m\.?$""", RegexOption.IGNORE_CASE)

    /** "07:30", "7.30", "19:05", "7:30 pm" or "7 am" as minutes after midnight (0 to 1439); an [InputError] naming [label] otherwise. */
    fun parseTime(text: String?, label: String): Int {
        val s = text?.trim().orEmpty()
        if (s.isEmpty()) fail("Enter $label as a time, like 07:30 or 7:30 pm.")
        clock12.matchEntire(s)?.let { m ->
            val h = m.groupValues[1].toInt()
            val min = m.groupValues[2].ifEmpty { "0" }.toInt()
            if (h !in 1..12 || min > 59) fail("${sentence(label)} is not a real time. With am or pm, use hours 1 to 12, like 7:30 pm.")
            val pm = m.groupValues[3].equals("p", ignoreCase = true)
            return (h % 12 + if (pm) 12 else 0) * 60 + min
        }
        val m = clock24.matchEntire(s) ?: fail("Enter $label as a time, like 07:30 or 7:30 pm.")
        val h = m.groupValues[1].toInt()
        val min = m.groupValues[2].toInt()
        if (h == 24 && min == 0) fail("${sentence(label)}: write midnight as 00:00.")
        if (h > 23 || min > 59) fail("${sentence(label)} is not a real time. Use hours 0 to 23 and minutes 0 to 59, like 19:05.")
        return h * 60 + min
    }

    /** Several times separated by spaces or commas ("08:00 14:00 20:00" or "8 am, 8 pm"), sorted, without repeats. */
    fun parseTimes(text: String?, label: String, max: Int = 24): List<Int> {
        val joined = text.orEmpty().trim().replace(Regex("""(\d)\s+([aApP]\.?\s*[mM]\.?)"""), "$1$2")
        val parts = joined.split(Regex("""[\s,;]+""")).filter { it.isNotEmpty() }
        if (parts.isEmpty()) fail("Enter $label, like 08:00 20:00.")
        val times = parts.map { parseTime(it, label) }.distinct().sorted()
        if (times.size > max) fail("${sentence(label)}: at most $max times a day.")
        return times
    }

    /** Minutes after midnight as "07:30". */
    fun fmtTime(minutes: Int): String {
        val m = Math.floorMod(minutes, 1440)
        return String.format(Locale.US, "%02d:%02d", m / 60, m % 60)
    }

    private val dayNames = listOf("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
    private val everyDay = setOf("every day", "everyday", "daily", "all", "all days", "every")

    private fun day(word: String, label: String): DayOfWeek {
        val w = word.lowercase(Locale.US).trimEnd('.')
        val i = dayNames.indexOfFirst { w.length >= 3 && it.startsWith(w) }
        if (i < 0) fail("${sentence(label)}: \"$word\" is not a day. Use names like Mon, Tue or a range like Mon-Fri.")
        return DayOfWeek.of(i + 1)
    }

    /** "every day", "Mon-Fri", "Mon, Wed, Fri" or a range past Sunday ("Fri-Mon") as a set of days; blank means every day. */
    fun parseDays(text: String?, label: String): Set<DayOfWeek> {
        val s = text.orEmpty().trim().lowercase(Locale.US).replace('–', '-').replace(Regex("""\s+to\s+"""), "-").replace(Regex("""\s*-\s*"""), "-")
        if (s.isEmpty() || s in everyDay) return ALL_DAYS
        val out = LinkedHashSet<DayOfWeek>()
        for (token in s.split(Regex("""[\s,;/&]+|\band\b""")).filter { it.isNotEmpty() }) {
            val ends = token.split('-')
            if (ends.size == 1) { out += day(ends[0], label); continue }
            if (ends.size != 2 || ends.any { it.isEmpty() }) fail("${sentence(label)}: write a range as two days, like Mon-Fri.")
            var d = day(ends[0], label)
            val last = day(ends[1], label)
            out += d
            while (d != last) { d = d.plus(1); out += d }
        }
        if (out.isEmpty()) fail("${sentence(label)}: name at least one day, like Mon-Fri, or write every day.")
        return out
    }

    private val short = listOf("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")

    /** "every day", "Mon-Fri", "Sat-Sun" or "Mon, Wed, Fri" (a run of three or more days in a row is written as a range). */
    fun describeDays(days: Set<DayOfWeek>): String {
        if (days.size == 7) return "every day"
        val sorted = days.map { it.value - 1 }.sorted()
        val runs = ArrayList<IntRange>()
        for (d in sorted) {
            if (runs.isNotEmpty() && runs.last().last == d - 1) runs[runs.size - 1] = runs.last().first..d else runs += d..d
        }
        return runs.joinToString(", ") { r ->
            when (r.last - r.first) {
                0 -> short[r.first]
                1 -> short[r.first] + ", " + short[r.last]
                else -> short[r.first] + "-" + short[r.last]
            }
        }
    }

    /** A reminder time for a status line: "today 10:30", "tomorrow 08:00", "Mon 09:45" within a week, else "Tue 5 Jan 08:00". */
    fun describeWhen(t: LocalDateTime, now: LocalDateTime): String {
        val days = java.time.temporal.ChronoUnit.DAYS.between(now.toLocalDate(), t.toLocalDate())
        val time = fmtTime(t.hour * 60 + t.minute)
        val day = short[t.dayOfWeek.value - 1]
        return when (days) {
            0L -> "today $time"
            1L -> "tomorrow $time"
            -1L -> "yesterday $time"
            in 2L..6L -> "$day $time"
            else -> "$day ${t.dayOfMonth} ${t.format(java.time.format.DateTimeFormatter.ofPattern("MMM", Locale.US))} $time"
        }
    }

    // ----- Building plans -----

    private fun windowLength(from: Int, to: Int) = Math.floorMod(to - from, 1440)

    private fun inQuiet(minute: Int, quietFrom: Int?, quietTo: Int?): Boolean {
        if (quietFrom == null || quietTo == null) return false
        return if (quietFrom < quietTo) minute in quietFrom until quietTo else minute >= quietFrom || minute < quietTo
    }

    /** The minutes after the start of a plan's day at which it reminds, before quiet hours (past 1439 for a window past midnight). */
    private fun rawMinutes(p: ReminderPlan): List<Int> =
        if (p.everyMinutes > 0) {
            val len = windowLength(p.from, p.to)
            (1..(len - 1) / p.everyMinutes).map { p.from + it * p.everyMinutes }
        } else p.times

    /** The reminder minutes of one allowed day, quiet hours left out. */
    fun minutesOfDay(p: ReminderPlan): List<Int> = rawMinutes(p).filter { !inQuiet(it % 1440, p.quietFrom, p.quietTo) }

    private fun checkQuiet(quietFrom: Int?, quietTo: Int?) {
        if ((quietFrom == null) != (quietTo == null)) fail("Give both a start and an end for the quiet hours, or neither.")
        if (quietFrom != null && quietFrom == quietTo) fail("The quiet hours need different start and end times.")
    }

    private fun checkCourse(firstDay: LocalDate?, lastDay: LocalDate?) {
        if (firstDay != null && lastDay != null && lastDay.isBefore(firstDay)) fail("The last day is before the first day.")
    }

    /**
     * A plan that reminds every [everyMinutes] minutes (at least [MIN_INTERVAL]) from one interval after [from]
     * until before [to]. Refused when the window is too short for even one reminder, or when quiet hours cover all of them.
     */
    fun every(
        title: String, messages: List<String>, everyMinutes: Int, from: Int, to: Int,
        days: Set<DayOfWeek> = ALL_DAYS, quietFrom: Int? = null, quietTo: Int? = null,
        firstDay: LocalDate? = null, lastDay: LocalDate? = null,
    ): ReminderPlan {
        require(messages.isNotEmpty()) { "a plan needs at least one message" }
        if (everyMinutes < MIN_INTERVAL) fail("Remind at most every $MIN_INTERVAL minutes (you asked for every $everyMinutes).")
        if (everyMinutes > 720) fail("Remind at least every 720 minutes (12 hours).")
        if (from !in 0..1439 || to !in 0..1439) fail("Times must be between 00:00 and 23:59.")
        if (from == to) fail("The start and end times must be different.")
        if (days.isEmpty()) fail("Choose at least one day for reminders.")
        checkQuiet(quietFrom, quietTo)
        checkCourse(firstDay, lastDay)
        val len = windowLength(from, to)
        if (len <= everyMinutes) fail("From ${fmtTime(from)} to ${fmtTime(to)} is shorter than one gap of $everyMinutes minutes, so no reminder would come. Remind more often or widen the hours.")
        val p = ReminderPlan(title, messages, everyMinutes = everyMinutes, from = from, to = to, days = days,
            firstDay = firstDay, lastDay = lastDay, quietFrom = quietFrom, quietTo = quietTo)
        if (minutesOfDay(p).isEmpty()) fail("The quiet hours cover every reminder time, so no reminder would come.")
        return p
    }

    /** A plan that reminds at fixed [times] (minutes after midnight) on [days], optionally only from [firstDay] to [lastDay]. */
    fun daily(
        title: String, messages: List<String>, times: List<Int>, days: Set<DayOfWeek> = ALL_DAYS,
        firstDay: LocalDate? = null, lastDay: LocalDate? = null,
    ): ReminderPlan {
        require(messages.isNotEmpty()) { "a plan needs at least one message" }
        if (times.isEmpty()) fail("Give at least one reminder time.")
        if (times.any { it !in 0..1439 }) fail("Times must be between 00:00 and 23:59.")
        if (times.size > 24) fail("At most 24 reminder times a day.")
        if (days.isEmpty()) fail("Choose at least one day for reminders.")
        checkCourse(firstDay, lastDay)
        return ReminderPlan(title, messages, times = times.distinct().sorted(), days = days, firstDay = firstDay, lastDay = lastDay)
    }

    /** Most reminders the plans give together on any day of the week (courses ignored, so this is the worst case). */
    fun busiestDay(plans: List<ReminderPlan>): Int =
        DayOfWeek.values().maxOf { d -> plans.sumOf { p -> if (d in p.days) minutesOfDay(p).size else 0 } }

    /** Refuses a set of plans that would give more than [MAX_PER_DAY] reminders on some day. */
    fun checkDailyLimit(plans: List<ReminderPlan>) {
        val n = busiestDay(plans)
        if (n > MAX_PER_DAY) fail("That is $n reminders on a busy day; the most allowed is $MAX_PER_DAY. Remind less often or shorten the hours.")
    }

    // ----- When reminders fire -----

    private fun inCourse(p: ReminderPlan, day: LocalDate) =
        (p.firstDay == null || !day.isBefore(p.firstDay)) && (p.lastDay == null || !day.isAfter(p.lastDay))

    /** The reminders of the window that starts on [day], in time order (empty on a skipped day or outside the course). */
    fun slotsOn(p: ReminderPlan, day: LocalDate): List<LocalDateTime> {
        if (day.dayOfWeek !in p.days || !inCourse(p, day)) return emptyList()
        val start = day.atStartOfDay()
        return minutesOfDay(p).map { start.plusMinutes(it.toLong()) }
    }

    /** The first reminder of any plan strictly after [after], with the plan's index; null when none is left (every course has ended). */
    fun next(plans: List<ReminderPlan>, after: LocalDateTime): Pair<Int, LocalDateTime>? {
        var best: Pair<Int, LocalDateTime>? = null
        plans.forEachIndexed { i, p ->
            var d = after.toLocalDate().minusDays(1)
            if (p.firstDay != null && d.isBefore(p.firstDay)) d = p.firstDay
            for (n in 0L until 9L) {
                val day = d.plusDays(n)
                if (p.lastDay != null && day.isAfter(p.lastDay)) break
                val s = slotsOn(p, day).firstOrNull { it.isAfter(after) } ?: continue
                if (best == null || s.isBefore(best!!.second)) best = i to s
                break
            }
        }
        return best
    }

    /** Up to [count] reminders strictly after [after], within the next 8 days, in time order (plan index, time). */
    fun upcoming(plans: List<ReminderPlan>, after: LocalDateTime, count: Int): List<Pair<Int, LocalDateTime>> {
        val out = ArrayList<Pair<Int, LocalDateTime>>()
        val first = after.toLocalDate().minusDays(1)
        for (n in 0L until 9L) {
            val day = first.plusDays(n)
            plans.forEachIndexed { i, p -> slotsOn(p, day).filter { it.isAfter(after) }.forEach { out += i to it } }
        }
        return out.sortedWith(compareBy({ it.second }, { it.first })).take(count)
    }

    /**
     * The reminders to show now: for each plan, its latest reminder after [since] and no later than [now], unless
     * it is more than [graceMinutes] old (then it is skipped, so a phone that was off does not get a pile of stale
     * reminders). At most one per plan.
     */
    fun due(plans: List<ReminderPlan>, since: LocalDateTime, now: LocalDateTime, graceMinutes: Int = GRACE_MINUTES): List<Pair<Int, LocalDateTime>> {
        if (!now.isAfter(since)) return emptyList()
        val oldest = now.minusMinutes(graceMinutes.toLong())
        val out = ArrayList<Pair<Int, LocalDateTime>>()
        plans.forEachIndexed { i, p ->
            var latest: LocalDateTime? = null
            var day = oldest.toLocalDate().minusDays(1)
            while (!day.isAfter(now.toLocalDate())) {
                for (s in slotsOn(p, day)) {
                    if (s.isAfter(since) && !s.isAfter(now) && !s.isBefore(oldest) && (latest == null || s.isAfter(latest))) latest = s
                }
                day = day.plusDays(1)
            }
            latest?.let { out += i to it }
        }
        return out
    }

    /** The message for a reminder: plans with several messages (posture tips) take them in turn, one per reminder. */
    fun messageFor(p: ReminderPlan, slot: LocalDateTime): String {
        val step = if (p.everyMinutes > 0) p.everyMinutes else 1
        val minute = slot.toLocalDate().toEpochDay() * 1440 + slot.hour * 60 + slot.minute
        return p.messages[Math.floorMod(minute / step, p.messages.size.toLong()).toInt()]
    }

    /**
     * When to set the phone's alarm (epoch milliseconds) for a reminder due at [nextMs]. Android delivers an
     * inexact alarm up to about three quarters of its distance late, so a far reminder is approached in steps:
     * the alarm goes off halfway there (never past it, even when late), the schedule is worked out again, and once
     * the reminder is [approachMs] away or closer the alarm is set for it directly (at most about 15 minutes late).
     */
    fun alarmAt(nowMs: Long, nextMs: Long, approachMs: Long = APPROACH_MS): Long {
        val left = nextMs - nowMs
        return if (left <= approachMs) maxOf(nextMs, nowMs) else nowMs + left / 2
    }

    // ----- Keeping plans on the phone -----

    private const val FIELD = '\u001F'
    private const val PLAN = '\u001E'
    private const val ITEM = '\u001D'

    private fun clean(s: String) = s.map { if (it < ' ') ' ' else it }.joinToString("").replace(Regex(" {2,}"), " ").trim()

    /** The plans as one string for storage; [decode] reads it back. Line breaks and other control characters in titles and messages become spaces. */
    fun encode(plans: List<ReminderPlan>): String = plans.joinToString(PLAN.toString()) { p ->
        listOf(
            clean(p.title), p.messages.joinToString(ITEM.toString()) { clean(it) }, p.times.joinToString(","),
            p.everyMinutes.toString(), p.from.toString(), p.to.toString(), p.days.map { it.value }.sorted().joinToString(","),
            p.firstDay?.toString().orEmpty(), p.lastDay?.toString().orEmpty(), p.quietFrom?.toString().orEmpty(), p.quietTo?.toString().orEmpty(),
        ).joinToString(FIELD.toString())
    }

    /** Plans stored by [encode]; an empty list for blank or damaged text (a reminder must never crash the phone's alarm). */
    fun decode(text: String?): List<ReminderPlan> {
        if (text.isNullOrEmpty()) return emptyList()
        return try {
            text.split(PLAN).map { line ->
                val f = line.split(FIELD)
                require(f.size == 11)
                fun ints(s: String) = if (s.isEmpty()) emptyList() else s.split(",").map { it.toInt() }
                val p = ReminderPlan(
                    title = f[0], messages = f[1].split(ITEM), times = ints(f[2]),
                    everyMinutes = f[3].toInt(), from = f[4].toInt(), to = f[5].toInt(),
                    days = ints(f[6]).map { DayOfWeek.of(it) }.toSet(),
                    firstDay = f[7].ifEmpty { null }?.let { LocalDate.parse(it) }, lastDay = f[8].ifEmpty { null }?.let { LocalDate.parse(it) },
                    quietFrom = f[9].ifEmpty { null }?.toInt(), quietTo = f[10].ifEmpty { null }?.toInt(),
                )
                require(p.days.isNotEmpty() && (p.everyMinutes >= MIN_INTERVAL || (p.everyMinutes == 0 && p.times.isNotEmpty())))
                require(p.times.all { it in 0..1439 } && p.from in 0..1439 && p.to in 0..1439)
                p
            }
        } catch (e: Exception) {
            emptyList()
        }
    }

    /** Whether one more notification may be shown today, given how many were shown on [sentDay]. */
    fun maySend(sentDay: LocalDate?, sentCount: Int, today: LocalDate): Boolean = sentDay != today || sentCount < MAX_PER_DAY
}
