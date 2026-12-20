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

// ===== Arrival reminders at saved places (used by location apps; the Android side is PlaceWatch) =====

/** A saved place for arrival reminders, kept on the phone only: a name, its centre, the radius that counts as "there", a note. */
data class SavedPlace(val name: String, val lat: Double, val lon: Double, val radiusM: Double, val note: String = "")

/** Where a position is for one place: inside its radius, in the margin just outside it, or well outside (past the margin). */
enum class PlaceZone { INSIDE, EDGE, OUTSIDE }

/**
 * One place's arrival state. [armed] is true once you have been well outside the place (past its radius plus the margin), so
 * the next time you come inside its radius counts as an arrival; [lastArrivalMs] is when an arrival was last reported (0 = never).
 */
data class PlaceState(val armed: Boolean, val lastArrivalMs: Long = 0L)

/**
 * The pure maths behind arrival reminders. Positions are decimal degrees (WGS84, as phones and maps give them); distances
 * are metres on a sphere of the Earth's mean radius (haversine), which is within about 0.5% of the true ground distance.
 *
 * To stop a reminder firing again and again while you stand at the edge of a place (GPS jumps by tens of metres), an arrival
 * needs you to be inside the radius after having been outside the radius plus a margin ([marginM]); in between nothing
 * changes. Repeats for one place are also at least a minimum gap apart.
 */
object PlaceAlerts {
    /** The Earth's mean radius in metres (IUGG). */
    const val EARTH_RADIUS_M = 6_371_008.8
    const val MIN_RADIUS_M = 50.0
    const val MAX_RADIUS_M = 10_000.0
    const val MAX_PLACES = 20
    /** Arrivals kept in the phone's own arrival log (the oldest are dropped). */
    const val MAX_LOG = 200

    private fun rad(d: Double) = Math.toRadians(d)

    /** Great-circle distance in metres between two positions (haversine formula). */
    fun distanceM(lat1: Double, lon1: Double, lat2: Double, lon2: Double): Double {
        val dLat = rad(lat2 - lat1)
        val dLon = rad(lon2 - lon1)
        val a = Math.sin(dLat / 2).let { it * it } + Math.cos(rad(lat1)) * Math.cos(rad(lat2)) * Math.sin(dLon / 2).let { it * it }
        val h = a.coerceIn(0.0, 1.0)
        return 2 * EARTH_RADIUS_M * Math.atan2(Math.sqrt(h), Math.sqrt(1 - h))
    }

    /** Initial compass bearing in degrees (0 = north, 90 = east) from the first position towards the second; 0 for the same point. */
    fun bearingDeg(lat1: Double, lon1: Double, lat2: Double, lon2: Double): Double {
        if (lat1 == lat2 && lon1 == lon2) return 0.0
        val p1 = rad(lat1)
        val p2 = rad(lat2)
        val dLon = rad(lon2 - lon1)
        val y = Math.sin(dLon) * Math.cos(p2)
        val x = Math.cos(p1) * Math.sin(p2) - Math.sin(p1) * Math.cos(p2) * Math.cos(dLon)
        val deg = Math.toDegrees(Math.atan2(y, x))
        return (deg + 360.0) % 360.0
    }

    private val points = listOf("N", "NE", "E", "SE", "S", "SW", "W", "NW")

    /** The nearest of the eight compass points for a bearing: 0 -> N, 100 -> E, 337.5 -> N. */
    fun compassPoint(deg: Double): String = points[Math.floorMod(Math.round(deg / 45.0).toInt(), 8)]

    /** How far past the radius you must go before the next arrival can count: 25% of the radius, at least 50 m. */
    fun marginM(radiusM: Double): Double = maxOf(50.0, radiusM * 0.25)

    fun zone(distanceM: Double, radiusM: Double): PlaceZone = when {
        distanceM <= radiusM -> PlaceZone.INSIDE
        distanceM > radiusM + marginM(radiusM) -> PlaceZone.OUTSIDE
        else -> PlaceZone.EDGE
    }

    /** Whether a position fix is good enough to judge this place: its accuracy no worse than the radius (or 100 m for small places). */
    fun usableFix(accuracyM: Double?, radiusM: Double): Boolean = accuracyM == null || accuracyM <= maxOf(100.0, radiusM)

    /**
     * The state to start from. Already inside or at the edge (or [zone] INSIDE when a place is saved where you stand): no
     * reminder until you have left; outside or not known: the next arrival counts.
     */
    fun initial(zone: PlaceZone?): PlaceState = PlaceState(armed = zone == null || zone == PlaceZone.OUTSIDE)

    /**
     * One look at a place: the new state, and whether this is an arrival to remind about. Arrivals need the state to be armed
     * and at least [minGapMs] since the last one (a clock moved back counts as enough time).
     */
    fun step(state: PlaceState, zone: PlaceZone, nowMs: Long, minGapMs: Long): Pair<PlaceState, Boolean> = when (zone) {
        PlaceZone.OUTSIDE -> state.copy(armed = true) to false
        PlaceZone.EDGE -> state to false
        PlaceZone.INSIDE -> {
            val since = nowMs - state.lastArrivalMs
            val gapOk = state.lastArrivalMs == 0L || since < 0 || since >= minGapMs
            if (state.armed && gapOk) PlaceState(armed = false, lastArrivalMs = nowMs) to true
            else state.copy(armed = false) to false
        }
    }

    /** The notification text for an arrival. */
    fun message(p: SavedPlace): String =
        if (p.note.isBlank()) "You have reached ${p.name}." else "You have reached ${p.name}: ${p.note.trim()}"

    /** What identifies a place for its saved state: editing its name, centre or radius starts it afresh. */
    fun key(p: SavedPlace): String = String.format(Locale.US, "%s|%.6f|%.6f|%.0f", p.name.lowercase(Locale.US), p.lat, p.lon, p.radiusM)

    /** One line of the arrival log: "2026-12-18 08:30, Office". */
    fun logLine(at: LocalDateTime, name: String): String = "${at.toLocalDate()} ${Reminders.fmtTime(at.hour * 60 + at.minute)}, ${clean(name)}"

    /** [log] (one arrival a line, oldest first) with [line] added, keeping only the newest [max] lines. */
    fun addToLog(log: String?, line: String, max: Int = MAX_LOG): String =
        (log.orEmpty().lines().filter { it.isNotBlank() } + line).takeLast(max.coerceAtLeast(1)).joinToString("\n")

    private const val FIELD = '\u001F'
    private const val ITEM = '\u001E'

    private fun clean(s: String) = s.map { if (it < ' ') ' ' else it }.joinToString("").replace(Regex(" {2,}"), " ").trim()

    /** The places as one string for storage; [decode] reads it back. */
    fun encode(places: List<SavedPlace>): String = places.joinToString(ITEM.toString()) { p ->
        listOf(clean(p.name), p.lat.toString(), p.lon.toString(), p.radiusM.toString(), clean(p.note)).joinToString(FIELD.toString())
    }

    /** Places stored by [encode]; an empty list for blank or damaged text (a background alert must never crash). */
    fun decode(text: String?): List<SavedPlace> {
        if (text.isNullOrEmpty()) return emptyList()
        return try {
            text.split(ITEM).map { line ->
                val f = line.split(FIELD)
                require(f.size == 5)
                val p = SavedPlace(f[0], f[1].toDouble(), f[2].toDouble(), f[3].toDouble(), f[4])
                require(p.name.isNotEmpty() && p.lat in -90.0..90.0 && p.lon in -180.0..180.0 && p.radiusM in MIN_RADIUS_M..MAX_RADIUS_M)
                p
            }.take(MAX_PLACES)
        } catch (e: Exception) {
            emptyList()
        }
    }
}

// ===== Quiet hours (Do Not Disturb schedules; the Android side is QuietSwitch) =====

/**
 * One quiet-hours rule: on [days] (the day a period starts), from [start] to [end] (minutes after midnight; an end earlier than
 * the start runs past midnight into the next day), in mode [level] ([QuietHours.PRIORITY], [QuietHours.ALARMS] or [QuietHours.TOTAL]).
 */
data class QuietRule(val days: Set<DayOfWeek>, val start: Int, val end: Int, val level: Int, val name: String = "")

/** One stretch of time with a single quiet mode, [from] up to (not including) [to]. */
data class QuietSegment(val from: LocalDateTime, val to: LocalDateTime, val level: Int)

/**
 * What this app has done to the phone's Do Not Disturb: [found] is the phone's mode before quiet hours switched it and [ours]
 * the mode the schedule set (both 0 when it is not holding Do Not Disturb); [skipUntil] is set when the user ended the
 * current quiet hours early or changed Do Not Disturb themselves, so the schedule leaves the phone alone until then.
 */
data class QuietState(val found: Int = 0, val ours: Int = 0, val skipUntil: LocalDateTime? = null)

/** What to do now: [set] is the Do Not Disturb mode to switch the phone to (null = leave it), and the state to keep. */
data class QuietSwitchStep(val set: Int?, val state: QuietState)

/**
 * The pure maths behind a Do Not Disturb schedule. Times are LocalDateTime values in the phone's time zone. Where rules overlap
 * the stricter mode wins: Total silence over Alarms only over Priority only.
 */
object QuietHours {
    const val PRIORITY = 1
    const val ALARMS = 2
    const val TOTAL = 3
    const val MAX_RULES = 20

    // Android's NotificationManager.INTERRUPTION_FILTER_* values (0 = unknown).
    const val FILTER_UNKNOWN = 0
    const val FILTER_ALL = 1
    const val FILTER_PRIORITY = 2
    const val FILTER_NONE = 3
    const val FILTER_ALARMS = 4

    fun levelName(level: Int): String = when (level) {
        PRIORITY -> "Priority only"
        ALARMS -> "Alarms only"
        TOTAL -> "Total silence"
        else -> "Not quiet"
    }

    /** The phone's Do Not Disturb mode for a quiet level (0 -> everything allowed). */
    fun filterFor(level: Int): Int = when (level) {
        PRIORITY -> FILTER_PRIORITY
        ALARMS -> FILTER_ALARMS
        TOTAL -> FILTER_NONE
        else -> FILTER_ALL
    }

    /** How quiet a Do Not Disturb mode is, as a level (0 for "all" or unknown). */
    fun levelOf(filter: Int): Int = when (filter) {
        FILTER_PRIORITY -> PRIORITY
        FILTER_ALARMS -> ALARMS
        FILTER_NONE -> TOTAL
        else -> 0
    }

    fun filterName(filter: Int): String = when (filter) {
        FILTER_ALL -> "Off (all sounds allowed)"
        FILTER_UNKNOWN -> "Unknown"
        else -> levelName(levelOf(filter))
    }

    private val words = mapOf(
        "priority" to PRIORITY, "priority only" to PRIORITY,
        "alarms" to ALARMS, "alarms only" to ALARMS, "alarm" to ALARMS, "alarm only" to ALARMS,
        "total" to TOTAL, "total silence" to TOTAL, "silence" to TOTAL, "silent" to TOTAL, "none" to TOTAL,
    )

    /** "priority only", "alarms only" or "total silence" (short forms too) as a level; an [InputError] naming [label] otherwise. */
    fun parseLevel(text: String?, label: String): Int =
        words[text.orEmpty().trim().lowercase(Locale.US).replace(Regex("""\s+"""), " ")]
            ?: fail("${sentence(label)}: write priority only, alarms only or total silence (not \"${text.orEmpty().trim()}\").")

    /** A checked rule: refused with a friendly message when the start and end are the same or no day is chosen. */
    fun rule(days: Set<DayOfWeek>, start: Int, end: Int, level: Int, name: String = ""): QuietRule {
        if (days.isEmpty()) fail("Choose at least one day for the quiet hours.")
        if (start !in 0..1439 || end !in 0..1439) fail("Times must be between 00:00 and 23:59.")
        if (start == end) fail("The quiet hours ${Reminders.fmtTime(start)} to ${Reminders.fmtTime(end)} start and end at the same time. For a whole day, use 00:00 to 23:59.")
        if (level !in PRIORITY..TOTAL) fail("Choose priority only, alarms only or total silence.")
        return QuietRule(days, start, end, level, name)
    }

    /** Minutes a rule's period lasts (past midnight counted into the next day). */
    fun lengthMinutes(r: QuietRule): Int = Math.floorMod(r.end - r.start, 1440).let { if (it == 0) 1440 else it }

    /** The rule's periods that start on days [from] to [to] (both included), in time order. */
    fun windows(r: QuietRule, from: LocalDate, to: LocalDate): List<Pair<LocalDateTime, LocalDateTime>> {
        val out = ArrayList<Pair<LocalDateTime, LocalDateTime>>()
        var d = from
        while (!d.isAfter(to)) {
            if (d.dayOfWeek in r.days) {
                val s = d.atStartOfDay().plusMinutes(r.start.toLong())
                out += s to s.plusMinutes(lengthMinutes(r).toLong())
            }
            d = d.plusDays(1)
        }
        return out
    }

    /** The quiet level at [t] (0 = not quiet): the strictest rule whose period covers [t] (start included, end not). */
    fun levelAt(rules: List<QuietRule>, t: LocalDateTime): Int =
        rules.maxOfOrNull { r ->
            if (windows(r, t.toLocalDate().minusDays(1), t.toLocalDate()).any { (s, e) -> !t.isBefore(s) && t.isBefore(e) }) r.level else 0
        } ?: 0

    /** The indexes of the rules whose periods cover [t]. */
    fun activeRules(rules: List<QuietRule>, t: LocalDateTime): List<Int> =
        rules.indices.filter { i -> windows(rules[i], t.toLocalDate().minusDays(1), t.toLocalDate()).any { (s, e) -> !t.isBefore(s) && t.isBefore(e) } }

    private fun boundaries(rules: List<QuietRule>, from: LocalDate, to: LocalDate): List<LocalDateTime> =
        rules.flatMap { r -> windows(r, from, to).flatMap { listOf(it.first, it.second) } }.distinct().sorted()

    /** The first moment after [after] when the quiet level changes, with the new level; null when it does not change within 8 days. */
    fun nextChange(rules: List<QuietRule>, after: LocalDateTime): Pair<LocalDateTime, Int>? {
        val now = levelAt(rules, after)
        for (b in boundaries(rules, after.toLocalDate().minusDays(1), after.toLocalDate().plusDays(8))) {
            if (!b.isAfter(after)) continue
            val l = levelAt(rules, b)
            if (l != now) return b to l
        }
        return null
    }

    /** When the quiet hours covering [t] end (the level drops to 0); null when [t] is not quiet or they do not end within 8 days. */
    fun quietUntil(rules: List<QuietRule>, t: LocalDateTime): LocalDateTime? {
        if (levelAt(rules, t) == 0) return null
        return boundaries(rules, t.toLocalDate().minusDays(1), t.toLocalDate().plusDays(9)).firstOrNull { it.isAfter(t) && levelAt(rules, it) == 0 }
    }

    /** The quiet stretches from [from] up to [to], overlaps merged (stricter wins), each with one level; not-quiet time left out. */
    fun segments(rules: List<QuietRule>, from: LocalDateTime, to: LocalDateTime): List<QuietSegment> {
        if (!to.isAfter(from)) return emptyList()
        val cuts = (listOf(from, to) + boundaries(rules, from.toLocalDate().minusDays(1), to.toLocalDate())
            .filter { it.isAfter(from) && it.isBefore(to) }).distinct().sorted()
        val out = ArrayList<QuietSegment>()
        for (i in 0 until cuts.size - 1) {
            val l = levelAt(rules, cuts[i])
            if (l == 0) continue
            val last = out.lastOrNull()
            if (last != null && last.to == cuts[i] && last.level == l) out[out.size - 1] = last.copy(to = cuts[i + 1])
            else out += QuietSegment(cuts[i], cuts[i + 1], l)
        }
        return out
    }

    /**
     * What to do at [now] with the phone in Do Not Disturb mode [current], when the schedule says [level]. [periodEnd] is when
     * the current quiet hours end ([quietUntil]).
     *  - Quiet hours start: the phone is switched to the rule's mode and the mode it was in is remembered, unless it is already
     *    as quiet or quieter (then it is left as the user set it, and not touched at the end either).
     *  - Overlapping rules: the mode follows the strictest rule in force (never less quiet than the mode found).
     *  - Quiet hours end: the mode found is put back, but only if the phone is still in the mode the schedule set.
     *  - The user changed Do Not Disturb during quiet hours, or ended them early: the phone is left alone until they end.
     */
    fun step(level: Int, current: Int, s: QuietState, now: LocalDateTime, periodEnd: LocalDateTime?): QuietSwitchStep {
        if (level == 0) return QuietSwitchStep(restore(current, s), QuietState())
        if (s.skipUntil != null && now.isBefore(s.skipUntil)) return QuietSwitchStep(null, s)
        val base = s.copy(skipUntil = null)
        if (base.ours != 0) {
            if (current != base.ours) return QuietSwitchStep(null, QuietState(skipUntil = periodEnd ?: now.plusDays(1)))
            val target = filterFor(maxOf(level, levelOf(base.found)))
            return if (target == base.ours) QuietSwitchStep(null, base) else QuietSwitchStep(target, base.copy(ours = target))
        }
        if (levelOf(current) >= level) return QuietSwitchStep(null, base)
        val target = filterFor(level)
        return QuietSwitchStep(target, QuietState(found = current, ours = target))
    }

    /** "End quiet hours now" (or the schedule turned off, [level] 0): the mode found is put back, and nothing more is switched until these quiet hours end. */
    fun endNow(level: Int, current: Int, s: QuietState, now: LocalDateTime, periodEnd: LocalDateTime?): QuietSwitchStep =
        QuietSwitchStep(restore(current, s), QuietState(skipUntil = if (level > 0) periodEnd ?: now.plusDays(1) else null))

    /** The notification at a change of quiet hours: [switched] when this app switched Do Not Disturb itself (it has access). */
    fun changeMessage(level: Int, until: LocalDateTime?, switched: Boolean): String {
        val end = until?.let { "until ${Reminders.fmtTime(it.hour * 60 + it.minute)}" } ?: "with no end in the next week"
        return when {
            level > 0 && switched -> "Do Not Disturb is on: ${levelName(level)} $end. Open the app to end quiet hours early."
            level > 0 -> "Quiet hours start now (${levelName(level)} $end): turn on Do Not Disturb."
            switched -> "Quiet hours are over: Do Not Disturb is back to how it was before."
            else -> "Quiet hours end now: turn Do Not Disturb off."
        }
    }

    private fun restore(current: Int, s: QuietState): Int? =
        if (s.ours != 0 && current == s.ours) (if (s.found == FILTER_UNKNOWN) FILTER_ALL else s.found) else null

    private const val FIELD = '\u001F'
    private const val ITEM = '\u001E'

    fun encode(rules: List<QuietRule>): String = rules.joinToString(ITEM.toString()) { r ->
        listOf(r.name.map { if (it < ' ') ' ' else it }.joinToString(""), r.days.map { it.value }.sorted().joinToString(","),
            r.start.toString(), r.end.toString(), r.level.toString()).joinToString(FIELD.toString())
    }

    /** Rules stored by [encode]; an empty list for blank or damaged text. */
    fun decode(text: String?): List<QuietRule> {
        if (text.isNullOrEmpty()) return emptyList()
        return try {
            text.split(ITEM).map { line ->
                val f = line.split(FIELD)
                require(f.size == 5)
                val days = f[1].split(",").map { DayOfWeek.of(it.toInt()) }.toSet()
                val r = QuietRule(days, f[2].toInt(), f[3].toInt(), f[4].toInt(), f[0])
                require(days.isNotEmpty() && r.start in 0..1439 && r.end in 0..1439 && r.start != r.end && r.level in PRIORITY..TOTAL)
                r
            }.take(MAX_RULES)
        } catch (e: Exception) {
            emptyList()
        }
    }

    fun encodeState(s: QuietState): String = "${s.found},${s.ours},${s.skipUntil ?: ""}"

    fun decodeState(text: String?): QuietState = try {
        val f = text.orEmpty().split(",")
        QuietState(f[0].toInt(), f[1].toInt(), f[2].ifEmpty { null }?.let { LocalDateTime.parse(it) })
    } catch (e: Exception) {
        QuietState()
    }
}
