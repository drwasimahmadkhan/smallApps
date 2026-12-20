package com.smallapps.meditationtimer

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

enum class BellKind { START, INTERVAL, END }

/** A bell [atSec] seconds after Start is pressed. */
data class Bell(val atSec: Int, val kind: BellKind)

/** The timer settings: whole seconds of settling in and sitting, the gap between interval bells (0 = none), strikes at the end. */
data class Sit(val prepSec: Int, val sitSec: Int, val intervalSec: Int, val strikes: Int)

/** Reads the timer settings from the form (also used by the timer on the screen). */
fun sit(v: Map<String, String>) = Sit(
    Num.parseInt(v["prep"], "Settling-in seconds", min = 0, max = 600),
    Num.parseInt(v["sit"], "Minutes to sit", min = 1, max = 240) * 60,
    Num.parseInt(v["interval"], "Interval bell minutes", min = 0, max = 240) * 60,
    Num.parseInt(v["strikes"], "Bell strikes at the end", min = 1, max = 5),
)

/**
 * Every bell of a sit: the start bell after settling in, an interval bell every [Sit.intervalSec] during the
 * sit (one that would ring together with the end bell is left out), and the end bell.
 */
fun bells(s: Sit): List<Bell> {
    val out = mutableListOf(Bell(s.prepSec, BellKind.START))
    if (s.intervalSec > 0) {
        var t = s.intervalSec
        while (t < s.sitSec) { out += Bell(s.prepSec + t, BellKind.INTERVAL); t += s.intervalSec }
    }
    out += Bell(s.prepSec + s.sitSec, BellKind.END)
    return out
}

/** Bells due in a tick from [fromSec] (not included) to [toSec] (included), so each rings once even if a tick is late. */
fun due(all: List<Bell>, fromSec: Int, toSec: Int): List<Bell> = all.filter { it.atSec > fromSec && it.atSec <= toSec }

/** What the screen shows [elapsedSec] seconds after Start: the part ("Settle in", "Sitting" or "Done") and seconds left in it. */
fun partAt(s: Sit, elapsedSec: Int): Pair<String, Int> = when {
    elapsedSec < s.prepSec -> "Settle in" to s.prepSec - elapsedSec
    elapsedSec < s.prepSec + s.sitSec -> "Sitting" to s.prepSec + s.sitSec - elapsedSec
    else -> "Done" to 0
}

/** Whole minutes actually sat after [elapsedSec] seconds (the settling-in time does not count). */
fun minutesSat(s: Sit, elapsedSec: Int): Int = (elapsedSec - s.prepSec).coerceIn(0, s.sitSec) / 60

/** 75 -> "1:15", 3725 -> "1:02:05". */
fun clock(seconds: Int): String {
    val x = maxOf(0, seconds)
    return if (x >= 3600) String.format(Locale.US, "%d:%02d:%02d", x / 3600, (x % 3600) / 60, x % 60)
    else String.format(Locale.US, "%d:%02d", x / 60, x % 60)
}

fun hm(min: Long): String = when { min < 60 -> "$min min"; min % 60 == 0L -> "${min / 60} h"; else -> "${min / 60} h ${min % 60} min" }

data class Session(val date: LocalDate, val minutes: Int)

/** Lines like "2026-12-14, 15": the date and the minutes sat. Two lines on one day add up. */
fun parseLog(text: String?, today: LocalDate): List<Session> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.size > 5000) fail("Keep the log to 5,000 lines or fewer.")
    return lines.mapIndexed { i, line ->
        val p = Rows.fields(line, 2)
        if (p.size != 2) fail("Log line ${i + 1}: write the date and the minutes, like \"2026-12-14, 15\".")
        val d = Dates.parse(p[0], "the date on log line ${i + 1}")
        if (d.isAfter(today)) fail("Log line ${i + 1}: the date is after today.")
        Session(d, Num.parseInt(p[1], "the minutes on log line ${i + 1}", min = 1, max = 600))
    }
}

private val DAY = DateTimeFormatter.ofPattern("EEE d MMM", Locale.US)

/** [recorded] gives the sits the timer on the screen has saved, as log lines; empty in tests unless passed. */
fun buildSpec(recorded: () -> String = { "" }) = AppSpec(
    title = "Meditation Timer",
    tagline = "Silent timer with interval bells",
    fields = listOf(
        Field("sit", "Sit for (minutes)", default = "20"),
        Field("prep", "Settle in before the first bell (seconds)", default = "15"),
        Field("interval", "Interval bell every (minutes, 0 for none)", default = "5"),
        Field("strikes", "Bell strikes at the end", default = "3"),
        Field("goal", "Daily goal (minutes)", default = "10"),
        Field("log", "Earlier sits: date, minutes", FieldType.MULTILINE,
            "2026-12-12, 10\n2026-12-14, 15\n2026-12-15, 20\n2026-12-16, 10\n2026-12-16, 5",
            help = "Sits the timer above finishes (or stops after a minute or more) are added by themselves."),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val s = sit(v)
    val goal = Num.parseInt(v["goal"], "Daily goal", min = 1, max = 600)
    val today = Dates.parse(v["today"], "today")
    val log = parseLog(listOf(v["log"].orEmpty(), recorded()).joinToString("\n"), today)
    val byDay = log.groupBy { it.date }.mapValues { (_, l) -> l.sumOf { it.minutes.toLong() } }
    fun on(d: LocalDate) = byDay[d] ?: 0L
    var d = if (on(today) >= goal) today else today.minusDays(1)
    var streak = 0
    while (on(d) >= goal) { streak++; d = d.minusDays(1) }
    val week = (6 downTo 0).map { today.minusDays(it.toLong()) }
    val all = bells(s)
    val mid = all.filter { it.kind == BellKind.INTERVAL }
    val shown = mid.take(6).joinToString(", ") { clock(it.atSec) } + if (mid.size > 6) " … (${mid.size} in all)" else ""
    Output(
        items = listOf(
            "Bells after you press Start" to "Start ${clock(s.prepSec)}" +
                (if (mid.isEmpty()) "" else " · every ${s.intervalSec / 60} min: $shown") +
                " · end ${clock(s.prepSec + s.sitSec)} (${if (s.strikes == 1) "1 strike" else "${s.strikes} strikes"})",
            "Today" to "${hm(on(today))} of your ${hm(goal.toLong())} goal" + if (on(today) >= goal) ", done" else "",
            "Days in a row at your goal" to if (streak == 1) "1 day" else "$streak days",
            "Last 7 days" to "${hm(week.sumOf { on(it) })} over ${week.count { on(it) > 0 }} of 7 days",
            "All sits logged" to if (log.isEmpty()) "None yet" else
                "${log.size} ${if (log.size == 1) "sit" else "sits"}, ${hm(log.sumOf { it.minutes.toLong() })}, longest ${log.maxOf { it.minutes }} min",
        ),
        columns = listOf("Day", "Minutes", "Goal"),
        rows = week.reversed().map { x ->
            listOf(if (x == today) "Today" else x.format(DAY), "${on(x)}", if (on(x) >= goal) "✓" else "${goal - on(x)} short")
        },
        note = "The bells are soft beeps from the phone's tone player, at media volume. The timer runs only while this app is open: leaving the app or locking the phone pauses it, and the screen stays on while it runs.",
    )
}
