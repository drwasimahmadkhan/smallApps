package com.smallapps.medicinereminder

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
import java.time.LocalDateTime
import java.time.LocalTime
import java.time.temporal.ChronoUnit
import java.util.Locale
import kotlin.math.abs

/** One medicine as the user typed it: its name (with the dose as prescribed), its times, its first day and course length (null = ongoing). */
data class Medicine(
    val name: String, val times: List<Int>, val first: LocalDate, val days: Int?,
    val weekdays: Set<DayOfWeek> = Reminders.ALL_DAYS,
) {
    val last: LocalDate? get() = days?.let { first.plusDays(it - 1L) }
    fun takenOn(day: LocalDate) = !day.isBefore(first) && (last == null || !day.isAfter(last)) && day.dayOfWeek in weekdays
}

/** One scheduled dose: the medicine's index in the list and the date and time. */
data class Dose(val med: Int, val at: LocalDateTime)

/** One line of the log: when, which medicine, taken (true) or missed (false). [line] is its line number for messages. */
data class LogEntry(val at: LocalDateTime, val name: String, val taken: Boolean, val line: Int)

const val EXAMPLE = "Antibiotic, 08:00 20:00, 2026-12-15, 7"
private val ongoingWords = setOf("ongoing", "no end", "-", "continuous", "long term", "long-term")

fun parseMedicines(text: String?): List<Medicine> {
    val lines = text.orEmpty().lines().map { it.trim() }.withIndex().filter { it.value.isNotEmpty() }
    if (lines.isEmpty()) fail("Add at least one medicine, like \"$EXAMPLE\" (name, times, first day, number of days or ongoing).")
    if (lines.size > 20) fail("List 20 medicines or fewer.")
    val seen = HashSet<String>()
    return lines.map { (i, line) ->
        val n = i + 1
        val p = line.split(",").map { it.trim() }
        if (p.size < 4) fail("Line $n: write medicine, times, first day, then the number of days or ongoing, like \"$EXAMPLE\".")
        val name = p.dropLast(3).joinToString(", ").trim()
        if (name.isEmpty()) fail("Line $n: the medicine needs a name.")
        if (!seen.add(name.lowercase(Locale.US))) fail("Line $n: \"$name\" is listed twice. Give each one its own name, for example with its strength.")
        // "21:00 on Sun" or "08:00 20:00 on Mon-Fri": only on those days of the week.
        val on = Regex("""^(.*?)\s+on\s+(.+)$""", RegexOption.IGNORE_CASE).matchEntire(p[p.size - 3])
        val times = Reminders.parseTimes(on?.groupValues?.get(1) ?: p[p.size - 3], "the times on line $n", max = 12)
        val weekdays = on?.let { Reminders.parseDays(it.groupValues[2], "the days on line $n") } ?: Reminders.ALL_DAYS
        val first = Dates.parse(p[p.size - 2], "the first day on line $n")
        val length = p.last()
        val weeks = Regex("""^(.*?)\s*weeks?$""", RegexOption.IGNORE_CASE).matchEntire(length)
        val d = weeks?.groupValues?.get(1) ?: Regex("""^(.*?)\s*days?$""", RegexOption.IGNORE_CASE).matchEntire(length)?.groupValues?.get(1) ?: length
        val days = when {
            d.lowercase(Locale.US) in ongoingWords -> null
            weeks != null -> Num.parseInt(d, "the number of weeks on line $n", min = 1, max = 520) * 7
            else -> Num.parseInt(d, "the number of days on line $n", min = 1, max = 3650)
        }
        val m = Medicine(name, times, first, days, weekdays)
        if (m.last != null && (0L until minOf(days!!.toLong(), 7L)).none { m.takenOn(first.plusDays(it)) }) {
            fail("Line $n: the course has no ${Reminders.describeDays(weekdays)} in it, so no dose would come.")
        }
        m
    }
}

private val takenWords = setOf("taken", "take", "yes", "y", "done", "ok")
private val missedWords = setOf("missed", "miss", "no", "n", "skipped", "skip")

fun parseLog(text: String?, today: LocalDate): List<LogEntry> {
    val lines = text.orEmpty().lines().map { it.trim() }.withIndex().filter { it.value.isNotEmpty() }
    if (lines.size > 3000) fail("The log has more than 3,000 lines. Remove old lines.")
    return lines.map { (i, line) ->
        val n = i + 1
        val p = line.split(",").map { it.trim() }
        if (p.size < 3) fail("Log line $n: write date and time, medicine, taken or missed, like \"2026-12-17 08:00, Antibiotic, taken\".")
        val name = p.subList(1, p.size - 1).joinToString(", ").trim()
        val word = p.last().lowercase(Locale.US)
        val dt = p[0].split(Regex("""\s+"""), limit = 2)
        if (dt.size != 2) fail("Log line $n: give the date and the dose time, like 2026-12-17 08:00.")
        val date = Dates.parse(dt[0], "the date on log line $n")
        if (date.isAfter(today)) fail("Log line $n: the date is after today.")
        val time = Reminders.parseTime(dt[1], "the time on log line $n")
        val taken = when (word) {
            in takenWords -> true
            in missedWords -> false
            else -> fail("Log line $n: write taken or missed at the end, not \"${p.last()}\".")
        }
        if (name.isEmpty()) fail("Log line $n: name the medicine.")
        LogEntry(date.atStartOfDay().plusMinutes(time.toLong()), name, taken, n)
    }
}

/** The doses of every medicine on [day], in time order (list order for the same time). */
fun dosesOn(meds: List<Medicine>, day: LocalDate): List<Dose> =
    meds.withIndex().filter { it.value.takenOn(day) }
        .flatMap { (i, m) -> m.times.map { Dose(i, day.atStartOfDay().plusMinutes(it.toLong())) } }
        .sortedWith(compareBy({ it.at }, { it.med }))

/** What the log says about each dose (true taken, false missed), and the lines it could not match, with why. */
class Matched(val status: Map<Dose, Boolean>, val unmatched: List<String>)

/**
 * Matches log lines to doses: a line at a dose's exact time marks that dose (a later line overrides an earlier one);
 * other lines mark the nearest unmarked dose of that medicine on the same day within 3 hours (a dose noted when it was taken).
 */
fun matchLog(meds: List<Medicine>, log: List<LogEntry>): Matched {
    val byName = meds.withIndex().associate { it.value.name.lowercase(Locale.US) to it.index }
    val status = LinkedHashMap<Dose, Boolean>()
    val rest = ArrayList<LogEntry>()
    for (e in log) {
        val i = byName[e.name.lowercase(Locale.US)]
        val m = i?.let { meds[it] }
        val minute = e.at.hour * 60 + e.at.minute
        if (m != null && m.takenOn(e.at.toLocalDate()) && minute in m.times) status[Dose(i, e.at)] = e.taken else rest += e
    }
    val unmatched = ArrayList<String>()
    for (e in rest) {
        val i = byName[e.name.lowercase(Locale.US)]
        if (i == null) { unmatched += "line ${e.line}: no medicine called \"${e.name}\" in the list"; continue }
        val near = dosesOn(meds, e.at.toLocalDate()).filter { it.med == i && it !in status }
            .map { it to abs(ChronoUnit.MINUTES.between(it.at, e.at)) }.filter { it.second <= 180 }.minByOrNull { it.second }
        if (near == null) unmatched += "line ${e.line}: no ${meds[i].name} dose near ${Reminders.fmtTime(e.at.hour * 60 + e.at.minute)} on ${e.at.toLocalDate()}"
        else status[near.first] = e.taken
    }
    return Matched(status, unmatched)
}

/** The dose to ask about in the live card: the earliest unlogged dose from 12 hours ago up to 30 minutes ahead, or null. */
fun doseToLog(meds: List<Medicine>, log: List<LogEntry>, now: LocalDateTime): Dose? {
    val status = matchLog(meds, log).status
    val from = now.minusHours(12)
    val to = now.plusMinutes(30)
    return (dosesOn(meds, now.toLocalDate().minusDays(1)) + dosesOn(meds, now.toLocalDate()))
        .firstOrNull { !it.at.isBefore(from) && !it.at.isAfter(to) && it !in status }
}

/** The log line for a dose, as the live card's Taken and Missed buttons write it. */
fun logLine(meds: List<Medicine>, dose: Dose, taken: Boolean): String =
    "${dose.at.toLocalDate()} ${Reminders.fmtTime(dose.at.hour * 60 + dose.at.minute)}, ${meds[dose.med].name}, ${if (taken) "taken" else "missed"}"

fun medicinePlans(meds: List<Medicine>): List<ReminderPlan> = meds.map { m ->
    Reminders.daily(m.name, listOf("Time for ${m.name}, as prescribed. Open Medicine Reminder to mark it taken or missed."),
        m.times, m.weekdays, firstDay = m.first, lastDay = m.last)
}

fun medicinePlans(v: Map<String, String>): List<ReminderPlan> = medicinePlans(parseMedicines(v["meds"]))

private fun hhmm(t: LocalTime) = String.format(Locale.US, "%02d:%02d", t.hour, t.minute)

private fun longDay(d: LocalDate) = d.format(java.time.format.DateTimeFormatter.ofPattern("EEE d MMM yyyy", Locale.US))

/** One line about where a course stands on [today]. */
fun courseLine(m: Medicine, today: LocalDate): String {
    val day = ChronoUnit.DAYS.between(m.first, today) + 1
    val last = m.last
    val name = if (m.weekdays.size == 7) m.name else "${m.name} (${Reminders.describeDays(m.weekdays)})"
    return when {
        today.isBefore(m.first) -> "$name: starts ${longDay(m.first)} (in ${-day + 1} ${if (-day + 1 == 1L) "day" else "days"})"
        last == null -> "$name: ongoing, day $day (since ${longDay(m.first)})"
        today.isAfter(last) -> "$name: course ended ${longDay(last)} (${m.days} ${if (m.days == 1) "day" else "days"})"
        else -> "$name: day $day of ${m.days}, last day ${longDay(last)}"
    }
}

fun buildSpec(today: LocalDate = LocalDate.now(), now: LocalTime = LocalTime.now()) = AppSpec(
    title = "Medicine Reminder",
    tagline = "Alarms for doses with taken log",
    fields = listOf(
        Field("meds", "Medicines: name and dose as prescribed, times, first day, days or ongoing", FieldType.MULTILINE,
            "Antibiotic, 08:00 20:00, ${today.minusDays(3)}, 7\nBlood pressure tablet, 09:00, ${today.minusDays(40)}, ongoing\n" +
                "Vitamin D, 21:00 on Sun, ${today.plusDays(2)}, 8 weeks",
            help = "One medicine a line. Write the name and dose exactly as your doctor or the label says; times like 08:00 or 8 pm, " +
                "separated by spaces, with \"on Sun\" or \"on Mon-Fri\" for a medicine not taken every day; the course in days, weeks " +
                "(\"8 weeks\") or ongoing. These are examples: replace them with your own."),
        Field("log", "Taken log: date and dose time, medicine, taken or missed", FieldType.MULTILINE,
            "${today.minusDays(3)} 08:00, Antibiotic, taken\n${today.minusDays(3)} 20:00, Antibiotic, taken\n" +
                "${today.minusDays(2)} 08:00, Antibiotic, taken\n${today.minusDays(2)} 20:00, Antibiotic, missed\n" +
                "${today.minusDays(1)} 08:00, Antibiotic, taken\n${today.minusDays(1)} 09:00, Blood pressure tablet, taken\n" +
                "${today.minusDays(1)} 20:00, Antibiotic, taken",
            help = "The Taken and Missed buttons above add lines here. A line a little off the dose time (taken late) still counts for the nearest dose."),
        Field("today", "Today", FieldType.DATE, today.toString()),
        Field("now", "Time now", FieldType.TEXT, hhmm(now), help = "Set when the app opens; change it to see the plan at another time."),
        Field("days", "Show how many were taken in the last N days", default = "7"),
    ),
) { v ->
    val day = Dates.parse(v["today"], "today")
    val at = day.atStartOfDay().plusMinutes(Reminders.parseTime(v["now"], "the time now").toLong())
    val meds = parseMedicines(v["meds"])
    val log = parseLog(v["log"], day)
    val window = Num.parseInt(v["days"], "the number of days", min = 1, max = 90)
    val plans = medicinePlans(meds)
    Reminders.checkDailyLimit(plans)
    val matched = matchLog(meds, log)
    val status = matched.status
    fun state(d: Dose) = when (status[d]) {
        true -> "Taken"
        false -> "Missed"
        else -> if (d.at.isAfter(at)) "To come" else "Not logged"
    }
    val todays = dosesOn(meds, day)
    val states = todays.map { state(it) }
    val next = Reminders.next(plans, at)
    val past = (0 until window).flatMap { dosesOn(meds, day.minusDays(it.toLong())) }.filter { !it.at.isAfter(at) }
    val taken = past.count { status[it] == true }
    val missed = past.count { status[it] == false }
    fun count(n: Int, what: String) = "$n $what"
    Output(
        items = listOf(
            "Next dose" to if (next == null) "None: every course has ended" else "${meds[next.first].name}, ${Reminders.describeWhen(next.second, at)}",
            "Today" to if (todays.isEmpty()) "No doses today" else listOf(
                count(states.count { it == "Taken" }, "taken"), count(states.count { it == "Missed" }, "missed"),
                count(states.count { it == "Not logged" }, "not logged"), count(states.count { it == "To come" }, "to come"),
            ).joinToString(", ") + " (of ${todays.size})",
            "Not logged yet" to todays.filter { state(it) == "Not logged" }
                .joinToString(", ") { "${meds[it.med].name} ${Reminders.fmtTime(it.at.hour * 60 + it.at.minute)}" }.ifEmpty { "Nothing" },
            "Taken in the last $window ${if (window == 1) "day" else "days"}" to if (past.isEmpty()) "No doses were due"
                else "$taken of ${past.size} doses (${Num.pct(taken * 100.0 / past.size, 0)}), $missed missed, ${past.size - taken - missed} not logged",
            "Log lines not matched" to if (matched.unmatched.isEmpty()) "None" else "${matched.unmatched.size}: ${matched.unmatched.joinToString("; ")}",
        ),
        text = meds.joinToString("\n") { courseLine(it, day) },
        columns = listOf("Time", "Medicine", "Today"),
        rows = todays.mapIndexed { i, d -> listOf(Reminders.fmtTime(d.at.hour * 60 + d.at.minute), meds[d.med].name, states[i]) },
        note = "A reminder and log only, never medical advice: this app suggests no medicines or doses. Take each medicine exactly as " +
            "your doctor, pharmacist or the leaflet says, and ask them what to do about a missed dose.",
    )
}
