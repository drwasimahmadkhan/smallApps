package com.smallapps.eyeexercisereminder

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.util.Locale

/** "9:05", "09:05" or "17:30" -> minutes after midnight. */
fun parseTime(s: String?, label: String): Int {
    val m = Regex("""^(\d{1,2})[:.](\d{2})$""").matchEntire(s.orEmpty().trim())
        ?: fail("Enter $label as HH:MM in 24-hour time, like 09:00 or 17:30.")
    val h = m.groupValues[1].toInt(); val min = m.groupValues[2].toInt()
    if (h > 23 || min > 59) fail("${label.replaceFirstChar { it.uppercase() }} is not a real time. Use 00:00 to 23:59.")
    return h * 60 + min
}

/** Minutes after the start day's midnight -> "09:20", or "00:10 (next day)" after midnight. */
fun clockTime(min: Int): String {
    val t = String.format(Locale.US, "%02d:%02d", (min % 1440) / 60, min % 60)
    return if (min >= 1440) "$t (next day)" else t
}

/** Break times between [start] and [end] (minutes after midnight; an end at or before the start is the next day): every [every] minutes, not at the end itself. */
fun breaks(start: Int, end: Int, every: Int): List<Int> {
    val stop = if (end <= start) end + 1440 else end
    return generateSequence(start + every) { it + every }.takeWhile { it < stop }.toList()
}

fun metres(feet: Double): Double = feet * 0.3048

/** The live timer: [workSec] of work, then [lookSec] looking away, again and again. */
data class Cycle(val lookingAway: Boolean, val secondsLeft: Int, val breaksDone: Int)

fun cycleAt(workSec: Int, lookSec: Int, tSec: Long): Cycle {
    val len = workSec + lookSec
    val t = maxOf(0L, tSec)
    val r = (t % len).toInt()
    val n = (t / len).toInt()
    return if (r < workSec) Cycle(false, workSec - r, n) else Cycle(true, len - r, n)
}

/** "Break now": the time to jump to so the look-away part starts at once (unchanged if it already has). */
fun breakNow(workSec: Int, lookSec: Int, tSec: Long): Long {
    val len = (workSec + lookSec).toLong()
    val r = tSec % len
    return if (r < workSec) tSec - r + workSec else tSec
}

/** 460 -> "7 min 40 s". */
fun minSec(sec: Long): String = when {
    sec < 60 -> "$sec s"
    sec % 60 == 0L -> "${sec / 60} min"
    else -> "${sec / 60} min ${sec % 60} s"
}

/** [recorded] gives one line ("2026-12-17") per break the timer on the screen finished; empty in tests unless passed. */
fun buildSpec(recorded: () -> String = { "" }) = AppSpec(
    title = "Eye Exercise Reminder",
    tagline = "20-20-20 eye breaks",
    fields = listOf(
        Field("start", "Screen work starts (HH:MM)", FieldType.TEXT, "09:00"),
        Field("end", "Screen work ends (HH:MM)", FieldType.TEXT, "17:00", help = "A time before the start means the next day (night shift)."),
        Field("every", "Break every (minutes)", default = "20"),
        Field("look", "Look away for (seconds)", default = "20"),
        Field("feet", "Look at something at least this far away (feet)", default = "20"),
        Field("extra", "Breaks taken today without the timer", default = "0"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val start = parseTime(v["start"], "the start time")
    val end = parseTime(v["end"], "the end time")
    if (start == end) fail("The start and end times are the same. Enter the hours you spend at a screen.")
    val every = Num.parseInt(v["every"], "Break every", min = 5, max = 120)
    val look = Num.parseInt(v["look"], "Look away for", min = 5, max = 300)
    val feet = Num.parse(v["feet"], "Distance in feet", min = 3.0, max = 1000.0)
    val extra = Num.parseInt(v["extra"], "Breaks taken without the timer", min = 0, max = 500)
    val today = Dates.parse(v["today"], "today")
    val timerBreaks = recorded().lines().map { it.trim() }.count { it == today.toString() }
    val list = breaks(start, end, every)
    val stop = if (end <= start) end + 1440 else end
    val done = timerBreaks + extra
    Output(
        items = listOf(
            "Breaks in your screen day" to "${list.size} (every $every min from ${clockTime(start)} to ${clockTime(stop)})",
            "Time looking away" to "${minSec(list.size.toLong() * look)} in the whole day",
            "Each break" to "Look at something ${Num.fmtSmart(feet)} feet (${Num.fmt(metres(feet), 1)} m) away for $look seconds",
            "Done today" to "$done of ${list.size}" + (if (list.isNotEmpty()) " (${Num.pct(minOf(done, list.size) * 100.0 / list.size, 0)})" else "") +
                if (timerBreaks > 0) ", $timerBreaks by the timer" else "",
        ),
        columns = listOf("Break", "At"),
        rows = list.mapIndexed { i, t -> listOf("${i + 1}", clockTime(t)) },
        note = "The 20-20-20 rule (every 20 minutes, look at something 20 feet away for 20 seconds) is advised by the American Academy of Ophthalmology to rest the eyes during screen work. This app cannot remind you in the background: keep it open on your desk while you work on a computer or read, and it beeps when each break starts and ends. The screen stays on while the timer runs.",
    )
}
