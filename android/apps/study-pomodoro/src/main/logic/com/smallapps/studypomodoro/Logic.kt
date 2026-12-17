package com.smallapps.studypomodoro

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.util.Locale

/** "8:05", "08:05" or "20:30" -> minutes after midnight. */
fun parseTime(s: String?, label: String): Int {
    val m = Regex("""^(\d{1,2})[:.](\d{2})$""").matchEntire(s.orEmpty().trim())
        ?: fail("Enter $label as HH:MM in 24-hour time, like 16:00 or 09:30.")
    val h = m.groupValues[1].toInt(); val min = m.groupValues[2].toInt()
    if (h > 23 || min > 59) fail("${label.replaceFirstChar { it.uppercase() }} is not a real time. Use 00:00 to 23:59.")
    return h * 60 + min
}

/** Minutes after the start day's midnight -> "16:25", or "00:10 (next day)" once past midnight. */
fun clock(min: Int): String {
    val t = String.format(Locale.US, "%02d:%02d", (min % 1440) / 60, min % 60)
    return if (min >= 1440) "$t (next day)" else t
}

/** 200 -> "3 h 20 min", 45 -> "45 min", 120 -> "2 h". */
fun hm(min: Int): String = when { min < 60 -> "$min min"; min % 60 == 0 -> "${min / 60} h"; else -> "${min / 60} h ${min % 60} min" }

/** One focus session and the break after it ([breakLen] 0 after the last one). */
data class Slot(val n: Int, val subject: String, val start: Int, val end: Int, val breakLen: Int, val long: Boolean)

/**
 * The day's plan: [count] focus sessions from [start]; after every [every]th session a long break,
 * otherwise a short one; no break after the last session.
 */
fun plan(start: Int, focus: Int, short: Int, long: Int, every: Int, count: Int, subjects: List<String>): List<Slot> {
    val out = ArrayList<Slot>()
    var t = start
    for (k in 1..count) {
        val isLast = k == count
        val isLong = !isLast && k % every == 0
        val br = if (isLast) 0 else if (isLong) long else short
        out += Slot(k, subjects[(k - 1) % subjects.size], t, t + focus, br, isLong)
        t += focus + br
    }
    return out
}

/** How many whole sessions fit if the last focus must end by [end] (minutes after the start day's midnight). */
fun fitting(start: Int, end: Int, focus: Int, short: Int, long: Int, every: Int, max: Int): Int {
    var n = 0
    var t = start
    while (n < max && t + focus <= end) {
        n++
        t += focus + if (n % every == 0) long else short
    }
    return n
}

val PLAN_BY = listOf("Number of sessions", "Finish by a time")
val PRESETS = listOf("Classic 25 / 5 / 15", "Long focus 50 / 10 / 20", "Short focus 15 / 3 / 10", "My own times below")
private val PRESET_TIMES = listOf(Triple(25, 5, 15), Triple(50, 10, 20), Triple(15, 3, 10))

fun buildSpec() = AppSpec(
    title = "Study Pomodoro",
    tagline = "Focus timer for students",
    fields = listOf(
        Field("start", "Start at (HH:MM)", FieldType.TEXT, "16:00"),
        Field("preset", "Times", FieldType.SELECT, PRESETS[0], PRESETS,
            help = "Classic Pomodoro: 25 minutes of focus, 5-minute breaks, a 15-minute break after every 4 sessions."),
        Field("focus", "Focus minutes (own times)", default = "25"),
        Field("short", "Short break minutes (own times)", default = "5"),
        Field("long", "Long break minutes (own times)", default = "15"),
        Field("every", "Long break after every N sessions", default = "4"),
        Field("by", "Plan by", FieldType.SELECT, PLAN_BY[0], PLAN_BY),
        Field("count", "Number of sessions", default = "8"),
        Field("end", "Finish by (HH:MM)", FieldType.TEXT, "20:00", help = "Used when Plan by is Finish by a time. An earlier time than the start means after midnight."),
        Field("subjects", "Subjects, one per line (they take turns)", FieldType.MULTILINE, "Maths\nPhysics\nEnglish",
            help = "Leave empty to plan plain study sessions. Write a subject twice to give it two sessions in a row."),
        Field("done", "Sessions finished so far", default = "0", help = "Add one each time a session ends, to see what is next."),
    ),
) { v ->
    val start = parseTime(v["start"], "the start time")
    val preset = PRESETS.indexOf(v["preset"]).coerceAtLeast(0)
    val (focus, short, long) = if (preset < PRESET_TIMES.size) PRESET_TIMES[preset] else Triple(
        Num.parseInt(v["focus"], "Focus minutes", min = 5, max = 120),
        Num.parseInt(v["short"], "Short break minutes", min = 1, max = 30),
        Num.parseInt(v["long"], "Long break minutes", min = 1, max = 60),
    )
    val every = Num.parseInt(v["every"], "Long break after every N sessions", min = 1, max = 12)
    val subjects = v["subjects"].orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.ifEmpty { listOf("Study") }
    if (subjects.size > 30) fail("List 30 subjects or fewer.")
    subjects.firstOrNull { it.length > 40 }?.let { fail("Keep each subject name under 40 characters: \"${it.take(20)}…\".") }
    val count = if (PLAN_BY.indexOf(v["by"]) == 1) {
        var end = parseTime(v["end"], "the finish time")
        if (end <= start) end += 1440
        val n = fitting(start, end, focus, short, long, every, 30)
        if (n == 0) fail("There is not enough time for one $focus-minute session between ${clock(start)} and ${clock(end)}. Choose a later finish time.")
        n
    } else Num.parseInt(v["count"], "Number of sessions", min = 1, max = 30)
    val slots = plan(start, focus, short, long, every, count, subjects)
    val finish = slots.last().end
    if (finish - start > 16 * 60) fail("That plan runs ${hm(finish - start)}. Keep a study day under 16 hours: fewer sessions or shorter ones.")
    val done = Num.parseInt(v["done"], "Sessions finished so far", min = 0, max = 30)
    if (done > count) fail("You have planned $count sessions, so Sessions finished so far can be at most $count.")
    val shorts = slots.count { it.breakLen > 0 && !it.long }
    val longs = slots.count { it.long }
    val bySubject = slots.groupBy { it.subject }.map { (s, l) -> "$s ${hm(l.size * focus)}" }
    val next = slots.getOrNull(done)
    Output(
        items = listOf(
            "Focus time" to "$count × $focus min = ${hm(count * focus)}",
            "Breaks" to "$shorts short, $longs long = ${hm(shorts * short + longs * long)}",
            "Finish at" to "${clock(finish)}, ${hm(finish - start)} after you start",
            "Next" to if (next == null) "All $count sessions done. Well done, take a proper rest!"
            else "Session ${next.n} of $count: ${next.subject}, ${clock(next.start)} to ${clock(next.end)}",
            "Time per subject" to bySubject.joinToString(", "),
        ),
        columns = listOf("#", "Subject", "Focus", "Then", "Done"),
        rows = slots.map { s ->
            listOf("${s.n}", s.subject, "${clock(s.start)} to ${clock(s.end)}",
                when { s.breakLen == 0 -> "Finished"; s.long -> "Long break ${s.breakLen} min, until ${clock(s.end + s.breakLen)}"; else -> "Break ${s.breakLen} min" },
                if (s.n <= done) "✓" else "")
        },
        note = "This app plans your sessions; it cannot ring or count down on its own. Set your phone's timer or alarms at the times shown, " +
            "keep the phone face down while you focus, and stand up, drink water or stretch in the breaks. " +
            "The times assume you start each session as soon as the break ends.",
    )
}
