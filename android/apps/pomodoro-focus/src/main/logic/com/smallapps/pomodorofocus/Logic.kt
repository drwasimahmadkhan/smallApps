package com.smallapps.pomodorofocus

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.util.Locale

enum class Phase(val label: String) { FOCUS("Focus"), SHORT("Short break"), LONG("Long break") }

/** Minutes of each part of the timer, and a long break after every [every] focus sessions. */
data class Timing(val focus: Int, val short: Int, val long: Int, val every: Int)

/** Reads the timer settings from the form (also used by the timer on the screen). */
fun timing(v: Map<String, String>) = Timing(
    Num.parseInt(v["focus"], "Focus minutes", min = 1, max = 180),
    Num.parseInt(v["short"], "Short break minutes", min = 1, max = 60),
    Num.parseInt(v["long"], "Long break minutes", min = 1, max = 120),
    Num.parseInt(v["every"], "Long break after every N sessions", min = 1, max = 12),
)

/** What comes after [phase]; [focusDone] counts the focus sessions finished so far in this run. */
fun nextPhase(phase: Phase, focusDone: Int, every: Int): Phase = when {
    phase != Phase.FOCUS -> Phase.FOCUS
    focusDone > 0 && focusDone % every == 0 -> Phase.LONG
    else -> Phase.SHORT
}

fun minutesOf(phase: Phase, t: Timing): Int = when (phase) { Phase.FOCUS -> t.focus; Phase.SHORT -> t.short; Phase.LONG -> t.long }

/** One full round: [Timing.every] focus sessions, a short break between each, then the long break. */
fun roundMinutes(t: Timing): Int = t.every * t.focus + (t.every - 1) * t.short + t.long

/** 1500 seconds -> "25:00", 3725 -> "1:02:05". Negative counts as 0. */
fun clock(seconds: Long): String {
    val s = maxOf(0L, seconds)
    return if (s >= 3600) String.format(Locale.US, "%d:%02d:%02d", s / 3600, (s % 3600) / 60, s % 60)
    else String.format(Locale.US, "%d:%02d", s / 60, s % 60)
}

/** 200 -> "3 h 20 min", 45 -> "45 min", 120 -> "2 h". */
fun hm(min: Long): String = when { min < 60 -> "$min min"; min % 60 == 0L -> "${min / 60} h"; else -> "${min / 60} h ${min % 60} min" }

/** Focus sessions done on one day: [count] sessions of [minutes] each, on [task] (may be empty). */
data class Done(val date: LocalDate, val count: Int, val minutes: Int, val task: String)

/** The log line the timer writes for one finished focus session (commas in the task become spaces). */
fun logLine(date: LocalDate, minutes: Int, task: String): String {
    val t = task.replace(',', ' ').replace(Regex("\\s+"), " ").trim().take(40)
    return "$date, 1, $minutes" + if (t.isEmpty()) "" else ", $t"
}

/** Lines like "2026-12-14, 4, 25, Report": date, sessions, minutes each, and what you worked on (optional). */
fun parseLog(text: String?, today: LocalDate): List<Done> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.size > 5000) fail("Keep the log to 5,000 lines or fewer.")
    return lines.mapIndexed { i, line ->
        val p = Rows.fields(line, 3..4, limit = 4)
        if (p.size !in 3..4) fail("Log line ${i + 1}: write date, sessions, minutes each, and what you worked on, like \"2026-12-14, 4, 25, Report\".")
        val d = Dates.parse(p[0], "the date on log line ${i + 1}")
        if (d.isAfter(today)) fail("Log line ${i + 1}: the date is after today.")
        Done(d, Num.parseInt(p[1], "the sessions on log line ${i + 1}", min = 1, max = 50),
            Num.parseInt(p[2], "the minutes on log line ${i + 1}", min = 1, max = 180), p.getOrElse(3) { "" }.take(40))
    }
}

private val DAY = DateTimeFormatter.ofPattern("EEE d MMM", Locale.US)

/** [recorded] gives the sessions the timer on the screen has finished, as log lines; empty in tests unless passed. */
fun buildSpec(recorded: () -> String = { "" }) = AppSpec(
    title = "Pomodoro Focus",
    tagline = "Focus timer with stats",
    fields = listOf(
        Field("focus", "Focus minutes", default = "25"),
        Field("short", "Short break minutes", default = "5"),
        Field("long", "Long break minutes", default = "15"),
        Field("every", "Long break after every N focus sessions", default = "4"),
        Field("task", "Working on (saved with each session)", FieldType.TEXT, ""),
        Field("goal", "Daily goal (focus sessions)", default = "8"),
        Field("log", "Earlier sessions: date, sessions, minutes each, task", FieldType.MULTILINE,
            "2026-12-13, 6, 25, Report\n2026-12-14, 8, 25, Report\n2026-12-15, 4, 50, Study\n2026-12-16, 9, 25, Report",
            help = "Sessions the timer above finishes are added by themselves. Type here what you did on paper or another app."),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val t = timing(v)
    val goal = Num.parseInt(v["goal"], "Daily goal", min = 1, max = 50)
    val today = Dates.parse(v["today"], "today")
    val log = parseLog(listOf(v["log"].orEmpty(), recorded()).joinToString("\n"), today)
    val byDay = log.groupBy { it.date }
    fun sessions(d: LocalDate) = byDay[d].orEmpty().sumOf { it.count }
    fun minutes(d: LocalDate) = byDay[d].orEmpty().sumOf { it.count.toLong() * it.minutes }
    var streakDay = if (sessions(today) >= goal) today else today.minusDays(1)
    var streak = 0
    while (sessions(streakDay) >= goal) { streak++; streakDay = streakDay.minusDays(1) }
    val week = (6 downTo 0).map { today.minusDays(it.toLong()) }
    val weekMin = week.sumOf { minutes(it) }
    val best = byDay.keys.maxWithOrNull(compareBy<LocalDate>({ minutes(it) }, { sessions(it) }).thenByDescending { it })
    val tasks = log.filter { it.date in week && it.task.isNotBlank() }.groupBy { it.task.lowercase() }
        .map { (_, l) -> l[0].task to l.sumOf { it.count.toLong() * it.minutes } }.sortedByDescending { it.second }
    val todayN = sessions(today)
    Output(
        items = listOf(
            "Today" to "$todayN ${if (todayN == 1) "session" else "sessions"}, ${hm(minutes(today))} · " +
                if (todayN >= goal) "goal of $goal reached" else "${goal - todayN} to go for your goal of $goal",
            "Days in a row at your goal" to if (streak == 1) "1 day" else "$streak days",
            "Last 7 days" to "${week.sumOf { sessions(it) }} sessions, ${hm(weekMin)} (about ${hm(Math.round(weekMin / 7.0))} a day)",
            "Best day" to if (best == null) "Nothing logged yet" else "${best.format(DAY)}: ${sessions(best)} sessions, ${hm(minutes(best))}",
            "One full round" to "${t.every} × ${t.focus} min focus + ${t.every - 1} short and 1 long break = ${hm(roundMinutes(t).toLong())}",
            "Time by task (7 days)" to tasks.take(4).joinToString(", ") { "${it.first} ${hm(it.second)}" }.ifEmpty { "No tasks named" },
        ),
        columns = listOf("Day", "Sessions", "Focus", "Goal"),
        rows = week.reversed().map { d ->
            val n = sessions(d)
            listOf(if (d == today) "Today" else d.format(DAY), "$n", hm(minutes(d)), if (n >= goal) "✓" else "${goal - n} short")
        },
        note = "The timer above counts only while this app is open; it pauses if you leave the app or lock the phone. A focus session is saved when it runs to the end (Skip does not save it).",
    )
}
