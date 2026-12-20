package com.smallapps.dailyplanner

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import com.smallapps.common.sentence

data class Block(val start: Int, val end: Int, val what: String, val line: Int)

private val TIME = Regex("""^(\d{1,2})[:.](\d{2})$""")

/** "07:30" -> 450 minutes after midnight. "24:00" is allowed only as an end time. */
fun minutes(s: String?, label: String, allowMidnightEnd: Boolean = false): Int {
    val m = TIME.matchEntire(s?.trim() ?: "") ?: fail("Enter $label as HH:MM, like 07:30.")
    val h = m.groupValues[1].toInt(); val min = m.groupValues[2].toInt()
    if (min > 59 || h > 24 || (h == 24 && (min > 0 || !allowMidnightEnd))) fail("${sentence(label)} is not a real time of day.")
    return h * 60 + min
}

fun clock(m: Int) = String.format(java.util.Locale.US, "%02d:%02d", m / 60, m % 60)

fun length(m: Int): String = when { m >= 60 && m % 60 != 0 -> "${m / 60} h ${m % 60} min"; m >= 60 -> "${m / 60} h"; else -> "$m min" }

/** Lines like "08:00-13:00, Office" (an en dash, 08:00–13:00, also works). Only the first comma ends the times. */
fun parsePlan(text: String?): List<Block> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add at least one time block, like \"08:00-13:00, Office\".")
    if (lines.size > 200) fail("Keep the plan to 200 blocks or fewer.")
    return lines.mapIndexed { i, line ->
        val k = line.indexOf(',')
        val times = (if (k < 0) "" else line.substring(0, k)).split('-', '–', '—').map { it.trim() }
        val what = if (k < 0) "" else line.substring(k + 1).trim()
        if (times.size != 2 || what.isEmpty()) fail("Line ${i + 1}: write start-end, activity, like \"08:00-13:00, Office\".")
        val a = minutes(times[0], "the start time on line ${i + 1}")
        val b = minutes(times[1], "the end time on line ${i + 1}", allowMidnightEnd = true)
        if (b <= a) fail("Line ${i + 1}: the end time must be after the start time (plan within one day).")
        Block(a, b, what, i)
    }.sortedWith(compareBy({ it.start }, { it.line }))
}

/** Minutes inside [from, to) covered by at least one block. */
fun covered(blocks: List<Block>, from: Int, to: Int): Int =
    (from until to).count { t -> blocks.any { t >= it.start && t < it.end } }

fun buildSpec() = AppSpec(
    title = "Daily Planner",
    tagline = "Plan your day by time blocks",
    fields = listOf(
        Field("plan", "Time blocks: start-end, activity", FieldType.MULTILINE,
            "05:30-06:00, Fajr and Quran\n06:00-07:00, Walk and breakfast\n08:00-13:00, Office\n13:00-14:00, Lunch and Zuhr\n14:00-17:00, Office\n17:30-18:30, Kids' homework\n20:00-21:00, Family time\n22:30-23:00, Plan tomorrow"),
        Field("dayStart", "My day starts at", FieldType.TEXT, "05:30"),
        Field("dayEnd", "My day ends at (bed time)", FieldType.TEXT, "23:00"),
        Field("now", "Time now (optional)", FieldType.TEXT, java.time.LocalTime.now().let { clock(it.hour * 60 + it.minute) },
            help = "HH:MM, 24-hour clock. Leave empty to skip the now and next lines."),
        Field("gaps", "Show free time in the list", FieldType.CHECK, "true"),
    ),
) { v ->
    val blocks = parsePlan(v["plan"])
    val ds = minutes(v["dayStart"], "Day start"); val de = minutes(v["dayEnd"], "Day end", allowMidnightEnd = true)
    if (de <= ds) fail("The day must end after it starts.")
    val now = v["now"]?.takeIf { it.isNotBlank() }?.let { minutes(it, "Time now") }
    val overlaps = mutableSetOf<Int>(); val pairs = mutableListOf<String>()
    blocks.forEachIndexed { i, b -> blocks.take(i).filter { it.end > b.start }.forEach { a -> overlaps += a.line; overlaps += b.line; pairs += "${a.what} and ${b.what}" } }
    val planned = covered(blocks, 0, 24 * 60)
    val free = (de - ds) - covered(blocks, ds, de)
    val gapRows = mutableListOf<Block>()
    var t = ds
    for (b in blocks) { if (b.start > t && t < de) gapRows += Block(t, minOf(b.start, de), "Free", -1); t = maxOf(t, b.end) }
    if (t < de) gapRows += Block(t, de, "Free", -1)
    val current = now?.let { n -> blocks.lastOrNull { n >= it.start && n < it.end } }
    val next = now?.let { n -> blocks.firstOrNull { it.start > n } }
    val list = (blocks + if (v["gaps"] == "true") gapRows else emptyList()).sortedWith(compareBy({ it.start }, { it.line < 0 }))
    Output(
        items = listOf(
            "Now" to when {
                now == null -> "Enter the time to see this"
                current != null -> "${current.what}, until ${clock(current.end)} (${length(current.end - now)} left)"
                next != null -> "Free until ${clock(next.start)}"
                else -> "Nothing more planned today"
            },
            "Next" to (if (now == null) "—" else next?.let { "${clock(it.start)} ${it.what}" } ?: "Nothing more today"),
            "Planned time" to length(planned),
            "Free time between ${clock(ds)} and ${clock(de)}" to length(free),
            "Overlaps" to pairs.joinToString("; ").ifEmpty { "None" },
        ),
        columns = listOf("Time", "Length", "Activity", ""),
        rows = list.map { b ->
            listOf("${clock(b.start)}-${clock(b.end)}", length(b.end - b.start), b.what,
                when { b.line >= 0 && b.line in overlaps -> "Overlap"; b === current -> "Now"; b === next -> "Next"; else -> "" })
        },
        note = "Times are on the 24-hour clock. Free time counts only gaps between your day's start and end.",
    )
}
