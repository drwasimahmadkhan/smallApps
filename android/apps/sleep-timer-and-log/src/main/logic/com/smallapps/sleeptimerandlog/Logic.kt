package com.smallapps.sleeptimerandlog

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

data class Night(val label: String, val bed: Int, val wake: Int) { val minutes get() = ((wake - bed) % 1440 + 1440) % 1440 }

fun clock(s: String, label: String): Int {
    val m = Regex("""^(\d{1,2}):(\d{2})$""").matchEntire(s.trim()) ?: fail("$label: write times as HH:MM, like 23:40.")
    val h = m.groupValues[1].toInt(); val mi = m.groupValues[2].toInt()
    if (h > 23 || mi > 59) fail("$label is not a real time.")
    return h * 60 + mi
}

/**
 * Lines like "Mon 23:40 06:50" or "Mon, 23:40, 06:50": an optional label (any words), then bedtime and wake time in
 * 24-hour HH:MM. Line numbers in messages are the lines as typed. A night of more than 16 hours is refused, since it
 * almost always means a 12-hour time ("11:30" for 11:30 pm).
 */
fun parseNights(text: String?): List<Night> =
    text.orEmpty().lines().withIndex().filter { it.value.isNotBlank() }.map { (i, line) ->
        val p = line.trim().split(Regex("""[\s,]+""")).filter { it.isNotEmpty() }
        if (p.size < 2) fail("Line ${i + 1}: write an optional day, then bedtime and wake time, like \"Mon 23:40 06:50\".")
        val t = p.takeLast(2)
        val night = Night(p.dropLast(2).joinToString(" ").ifEmpty { "Night ${i + 1}" }, clock(t[0], "Bedtime on line ${i + 1}"), clock(t[1], "Wake time on line ${i + 1}"))
        if (night.minutes == 0) fail("Line ${i + 1}: bedtime and wake time are the same.")
        if (night.minutes > 16 * 60) fail("Line ${i + 1}: that is ${hm(night.minutes.toDouble())} of sleep. Use 24-hour times, like 23:30 for 11:30 pm.")
        night
    }

fun hm(min: Double): String { val r = Math.round(min); return "${r / 60} h ${r % 60} min" }

fun buildSpec() = AppSpec(
    title = "Sleep Timer & Log",
    tagline = "Bedtime log and sleep duration",
    fields = listOf(
        Field("log", "Nights: day, bedtime, wake time (24-hour, one per line)", FieldType.MULTILINE, "Mon 23:40 06:50\nTue 00:30 06:45\nWed 23:15 06:50\nThu 01:10 07:00\nFri 23:50 08:30"),
        Field("goal", "Sleep goal (hours)", default = "7.5"),
        Field("wake", "I want to wake at (HH:MM)", FieldType.TEXT, "06:45"),
    ),
) { v ->
    val nights = parseNights(v["log"])
    if (nights.isEmpty()) fail("Add at least one night.")
    val goal = Num.parse(v["goal"], "Sleep goal", min = 3.0, max = 14.0) * 60
    val avg = nights.map { it.minutes }.average()
    val wake = clock(v["wake"] ?: "", "Wake time")
    val bed = ((wake - Math.round(goal).toInt() - 15) % 1440 + 1440) % 1440
    val bedSpread = nights.map { ((it.bed - 12 * 60) % 1440 + 1440) % 1440 }.let { it.max() - it.min() }
    Output(
        items = listOf("Average sleep" to hm(avg), "Versus goal" to (if (Math.round(goal - avg) <= 0) "On target" else "Short by ${hm(goal - avg)}"),
            "Go to bed by" to String.format(java.util.Locale.US, "%02d:%02d", bed / 60, bed % 60), "Bedtime varies by" to hm(bedSpread.toDouble())),
        columns = listOf("Night", "Slept"), rows = nights.map { listOf(it.label, hm(it.minutes.toDouble())) },
        note = "Bed by time allows about 15 minutes to fall asleep. A steady bedtime helps as much as total hours.",
    )
}
