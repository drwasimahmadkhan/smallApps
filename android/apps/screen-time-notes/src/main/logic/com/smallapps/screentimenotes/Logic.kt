package com.smallapps.screentimenotes

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.util.Locale
import kotlin.math.abs
import kotlin.math.roundToInt

/** "3:45", "45m", "45 min", "2h" or "2h 30m" to minutes. */
fun parseMinutes(s: String, label: String): Int {
    val t = s.trim().lowercase()
    Regex("""^(\d{1,2}):(\d{2})$""").matchEntire(t)?.let { m ->
        if (m.groupValues[2].toInt() > 59) fail("$label: minutes after the colon must be 00 to 59.")
        return m.groupValues[1].toInt() * 60 + m.groupValues[2].toInt()
    }
    Regex("""^(\d{1,4})\s*m(in|ins|inutes)?$""").matchEntire(t)?.let { return it.groupValues[1].toInt() }
    Regex("""^(\d{1,2})\s*h(rs?|ours?)?(\s*(\d{1,2})\s*m(in|ins)?)?$""").matchEntire(t)?.let { m ->
        val mi = m.groupValues[4].ifEmpty { "0" }.toInt()
        if (mi > 59) fail("$label: write 2h 30m, with minutes 0 to 59.")
        return m.groupValues[1].toInt() * 60 + mi
    }
    fail("$label: write the time like 3:45, 2h 30m or 45m.")
}

fun hm(min: Double): String { val r = min.roundToInt(); return "${r / 60}:${String.format(Locale.US, "%02d", r % 60)}" }

data class Day(val date: LocalDate, val total: Int, val apps: Map<String, Int>)

/** Lines like "2026-12-16, 2:30, YouTube 0:45, WhatsApp 0:35": date, total screen time, then any apps with their time. */
fun parseLog(text: String?, today: LocalDate): List<Day> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add a day, like \"2026-12-16, 2:30, YouTube 0:45\". Your phone's Digital Wellbeing screen shows the times.")
    if (lines.size > 3660) fail("Keep the log to 10 years or less.")
    val out = lines.mapIndexed { i, line ->
        val n = i + 1
        val p = line.split(",").map { it.trim() }.filter { it.isNotEmpty() }
        if (p.size < 2) fail("Line $n: write date, total time, then apps, like \"2026-12-16, 2:30, YouTube 0:45\".")
        val date = Dates.parse(p[0], "the date on line $n")
        if (date.isAfter(today)) fail("Line $n: the date is after today.")
        val total = parseMinutes(p[1], "Total on line $n")
        if (total > 1440) fail("Line $n: a day has only 24 hours.")
        val apps = LinkedHashMap<String, Int>()
        p.drop(2).forEach { a ->
            val m = Regex("""^(.+?)\s+(\S+(?:\s*\d{1,2}\s*m(?:in)?)?)$""").matchEntire(a) ?: fail("Line $n: write each app with its time, like \"YouTube 0:45\".")
            val name = m.groupValues[1].trim()
            apps[name] = (apps[name] ?: 0) + parseMinutes(m.groupValues[2], "$name on line $n")
        }
        if (apps.values.sum() > total) fail("Line $n: the apps add up to ${hm(apps.values.sum().toDouble())}, more than the total ${hm(total.toDouble())}.")
        Day(date, total, apps)
    }
    out.groupBy { it.date }.values.firstOrNull { it.size > 1 }?.let { fail("${it[0].date} is in the log twice. Keep one line per day.") }
    return out.sortedBy { it.date }
}

/** Lines like "YouTube 1:00": a daily limit for an app. */
fun parseLimits(text: String?): Map<String, Int> = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.associate { line ->
    val m = Regex("""^(.+?)\s+(\S+)$""").matchEntire(line) ?: fail("Write each app limit like \"YouTube 1:00\".")
    m.groupValues[1].trim().lowercase() to parseMinutes(m.groupValues[2], "The limit for ${m.groupValues[1].trim()}").also { if (it == 0) fail("A limit of 0 for ${m.groupValues[1].trim()}: write at least 1 minute.") }
}

private val dayFmt = DateTimeFormatter.ofPattern("EEE d MMM", Locale.US)

fun buildSpec() = AppSpec(
    title = "Screen Time Notes",
    tagline = "Daily screen time goals",
    fields = listOf(
        Field("log", "Each day: date, total, app time", FieldType.MULTILINE,
            "2026-12-03, 4:30\n2026-12-04, 4:10\n2026-12-05, 5:20\n2026-12-06, 3:50\n2026-12-07, 4:00\n2026-12-08, 3:40\n2026-12-09, 3:30\n" +
                "2026-12-10, 3:10, YouTube 1:20, WhatsApp 0:40\n2026-12-11, 2:50, YouTube 1:05, WhatsApp 0:45\n2026-12-12, 4:15, YouTube 2:00, TikTok 1:00\n" +
                "2026-12-13, 3:30, YouTube 1:30, WhatsApp 0:50\n2026-12-14, 2:45, YouTube 0:50, WhatsApp 0:55\n2026-12-15, 2:40, YouTube 0:55, WhatsApp 0:40\n" +
                "2026-12-16, 2:30, YouTube 0:45, WhatsApp 0:35",
            help = "Copy the times from Settings > Digital Wellbeing (or Screen time) at the end of each day."),
        Field("goal", "Daily goal (h:mm)", FieldType.TEXT, "3:00"),
        Field("limits", "App limits: app h:mm", FieldType.MULTILINE, "YouTube 1:00"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val log = parseLog(v["log"], today)
    val goal = parseMinutes(v["goal"].orEmpty(), "Daily goal")
    if (goal !in 1..1440) fail("Daily goal: choose from 0:01 to 24:00.")
    val limits = parseLimits(v["limits"])
    val byDate = log.associateBy { it.date }
    val week = log.filter { !it.date.isBefore(today.minusDays(6)) }
    val prev = log.filter { it.date.isBefore(today.minusDays(6)) && !it.date.isBefore(today.minusDays(13)) }
    val avg = if (week.isEmpty()) null else week.sumOf { it.total }.toDouble() / week.size
    val prevAvg = if (prev.isEmpty()) null else prev.sumOf { it.total }.toDouble() / prev.size
    var streak = 0
    var d = if (byDate[today] != null) today else today.minusDays(1)
    while (byDate[d]?.let { it.total <= goal } == true) { streak++; d = d.minusDays(1) }
    val appWeek = week.flatMap { it.apps.entries }.groupBy({ it.key.lowercase() }, { it }).map { (_, l) -> l[0].key to l.sumOf { it.value } }.sortedByDescending { it.second }
    val over = limits.mapNotNull { (app, lim) ->
        val days = week.count { day -> (day.apps.entries.filter { it.key.lowercase() == app }.sumOf { it.value }) > lim }
        if (days > 0) "${week.flatMap { it.apps.keys }.firstOrNull { it.lowercase() == app } ?: app} over ${hm(lim.toDouble())} on $days ${if (days == 1) "day" else "days"}" else null
    }
    val t = byDate[today]
    Output(
        items = listOf(
            "Today" to (t?.let { "${hm(it.total.toDouble())} of your ${hm(goal.toDouble())} goal" + when {
                it.total > goal -> " (${hm((it.total - goal).toDouble())} over)"; it.total == goal -> " (right on it)"; else -> " (${hm((goal - it.total).toDouble())} under)" }
            } ?: "Not logged yet"),
            "Last 7 days" to (avg?.let { "${hm(it)} a day on average, goal met ${week.count { d2 -> d2.total <= goal }} of ${week.size} days" } ?: "Nothing logged this week"),
            "Compared with the week before" to when {
                avg == null || prevAvg == null -> "Log two weeks to compare"
                abs(avg - prevAvg) < 0.5 -> "The same"
                else -> "${hm(abs(avg - prevAvg))} ${if (avg < prevAvg) "less" else "more"} a day (${if (avg < prevAvg) "down" else "up"} ${Num.fmt(abs(avg - prevAvg) * 100 / prevAvg, 0)}%)"
            },
            "Days in a row within goal" to "$streak",
            "Top app this week" to (appWeek.firstOrNull()?.let { "${it.first}, ${hm(it.second.toDouble())} (${hm(it.second / 7.0)} a day)" } ?: "Add app times to see"),
            "Over app limits" to if (limits.isEmpty()) "No limits set" else over.joinToString("; ").ifEmpty { "None this week" },
            "In a year at this rate" to (avg?.let { "About ${Num.fmt(it * 365 / 60, 0)} hours, ${Num.fmt(it * 365 / 1440, 0)} whole days" } ?: "—"),
        ),
        columns = listOf("Date", "Screen time", "Goal", "Top app"),
        rows = (0L..13L).map { today.minusDays(it) }.map { day ->
            val e = byDate[day]
            listOf(day.format(dayFmt), e?.let { hm(it.total.toDouble()) } ?: "—", e?.let { if (it.total <= goal) "Met" else "${hm((it.total - goal).toDouble())} over" } ?: "Not logged",
                e?.apps?.maxByOrNull { it.value }?.let { "${it.key} ${hm(it.value.toDouble())}" } ?: "")
        },
        note = "This app cannot read your phone's usage; type the times from Digital Wellbeing. Averages count only the days you logged, and a missing day ends the streak. " +
            "The app-time week covers the last 7 days, today included.",
    )
}
