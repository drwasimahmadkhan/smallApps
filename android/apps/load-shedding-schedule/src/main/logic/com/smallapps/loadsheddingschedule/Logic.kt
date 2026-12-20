package com.smallapps.loadsheddingschedule

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

const val DAY = 24 * 60

/** "07:30" or "7.30" -> minutes after midnight. "24:00" is allowed only as an end time. */
fun parseTime(s: String?, label: String, end: Boolean = false): Int {
    val m = Regex("""^(\d{1,2})[:.](\d{2})$""").matchEntire(s?.trim() ?: "") ?: fail("Write $label as 24-hour time, like 07:30 or 16:00.")
    val h = m.groupValues[1].toInt(); val min = m.groupValues[2].toInt()
    if (min > 59 || h > 24 || (h == 24 && (min > 0 || !end))) fail("$label is not a real time of day.")
    return h * 60 + min
}

fun clock(m: Int): String { val x = ((m % DAY) + DAY) % DAY; return "%02d:%02d".format(x / 60, x % 60) }

fun span(m: Int): String = when {
    m < 60 -> "$m min"
    m % 60 == 0 -> "${m / 60} h"
    else -> "${m / 60} h ${m % 60} min"
}

/** One outage. [end] can pass midnight (more than 1,440) when the cut runs into the next day. */
data class Slot(val start: Int, val end: Int) {
    val length get() = end - start
    fun covers(now: Int) = now in start until end || now + DAY in start until end
}

/** Lines like "12:00-13:00". A slot that ends earlier than it starts runs past midnight. */
fun parseSlots(text: String?): List<Slot> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add at least one outage time, like \"12:00-13:00\".")
    if (lines.size > 24) fail("Add 24 outages or fewer.")
    val slots = lines.mapIndexed { i, line ->
        val p = line.split(Regex("""\s*(?:-|–|to)\s*""")).filter { it.isNotEmpty() }
        if (p.size != 2) fail("Line ${i + 1}: write the start and end, like \"12:00-13:00\".")
        val s = parseTime(p[0], "the start on line ${i + 1}")
        var e = parseTime(p[1], "the end on line ${i + 1}", end = true)
        if (e == s) fail("Line ${i + 1}: the start and end are the same time.")
        if (e < s) e += DAY
        Slot(s, e)
    }.sortedBy { it.start }
    slots.zipWithNext().forEach { (a, b) -> if (b.start < a.end) fail("The outages ${clock(a.start)}-${clock(a.end)} and ${clock(b.start)}-${clock(b.end)} overlap.") }
    if (slots.size > 1 && slots.last().end > slots.first().start + DAY)
        fail("The outages ${clock(slots.last().start)}-${clock(slots.last().end)} and ${clock(slots.first().start)}-${clock(slots.first().end)} overlap.")
    return slots
}

/** Minutes from [now] until [at] (today or, if already past, tomorrow). */
fun until(now: Int, at: Int): Int = ((at - now) % DAY + DAY) % DAY

fun buildSpec() = AppSpec(
    title = "Load Shedding Schedule",
    tagline = "Outage times reminder",
    fields = listOf(
        Field("slots", "Outage times for your area, one per line", FieldType.MULTILINE, "07:00-08:00\n12:00-13:00\n16:30-18:00\n23:00-00:30",
            help = "24-hour times from your electricity company's schedule for your feeder. A cut like 23:00-00:30 runs past midnight."),
        Field("now", "Time now (24-hour)", FieldType.TEXT, java.time.LocalTime.now().let { "%02d:%02d".format(it.hour, it.minute) }),
        Field("warn", "Get ready this many minutes before a cut", default = "30"),
        Field("ups", "UPS or battery backup in hours (0 if none)", default = "1.5"),
    ),
) { v ->
    val slots = parseSlots(v["slots"])
    val now = parseTime(v["now"], "the time now")
    val warn = Num.parseInt(v["warn"], "Minutes before a cut", min = 0, max = 240)
    val ups = Num.parse(v["ups"], "UPS backup", min = 0.0, max = 72.0)
    val current = slots.firstOrNull { it.covers(now) }
    // The next cut that starts after now (or after the current cut ends).
    val from = current?.let { it.end % DAY } ?: now
    val next = slots.filter { it != current }.minByOrNull { until(from, it.start) } ?: current!!
    val toNext = if (current == null) until(now, next.start) else until(now, current.end) + until(current.end % DAY, next.start)
    val off = slots.sumOf { it.length }
    val gaps = slots.indices.map { i -> val a = slots[i]; val b = slots[(i + 1) % slots.size]; Triple(a.end, b.start, until(a.end % DAY, b.start)) }
    val longest = gaps.maxByOrNull { it.third }!!
    val worst = slots.maxByOrNull { it.length }!!
    val readyIn = toNext - warn
    Output(
        items = listOf(
            "Power now" to if (current != null) "Off until ${clock(current.end)} (back in ${span(until(now, current.end))})" else "On",
            "Next outage" to "${clock(next.start)} to ${clock(next.end)}, in ${span(toNext)}",
            "Get ready by" to when {
                current != null -> "Use the time after ${clock(current.end)} to charge phones and fill water"
                readyIn <= 0 -> "Now: the cut starts in ${span(toNext)}. Charge phones and fill water"
                else -> "${clock(next.start - warn)} (in ${span(readyIn)}). Charge phones and fill water"
            },
            "Power off per day" to "${span(off)} (${span(DAY - off)} with power)",
            "Longest stretch with power" to if (longest.third == 0) "None, the cuts run back to back" else "${clock(longest.first)} to ${clock(longest.second)} (${span(longest.third)})",
            "UPS backup" to when {
                ups == 0.0 -> "No UPS: the longest cut is ${span(worst.length)}"
                ups * 60 + 1e-9 >= worst.length -> "Enough for every cut (longest ${span(worst.length)})"
                else -> "Short by ${span(Math.round(worst.length - ups * 60).toInt())} in the ${clock(worst.start)} cut"
            },
        ),
        text = "Outages: " + slots.joinToString(", ") { "${clock(it.start)}-${clock(it.end)}" } + ". Next: ${clock(next.start)}.",
        columns = listOf("From", "To", "Length", "Status"),
        rows = slots.map { s ->
            listOf(clock(s.start), clock(s.end), span(s.length), when {
                s == current -> "Now"
                s == next -> "Next, in ${span(toNext)}"
                s.start > now -> "In ${span(s.start - now)}"
                else -> "Over for today"
            })
        },
        note = "The phone cannot ring an alarm from this screen, so check it or set your clock alarm for the \"get ready\" time. Schedules change; update the times when your company announces new ones.",
    )
}
