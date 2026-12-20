package com.smallapps.timerpresets

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Output
import com.smallapps.common.fail
import com.smallapps.common.Num
import java.util.Locale

data class Preset(val number: Int, val name: String, val seconds: Long)

val MODES = listOf("Finish together at", "Start together at", "One after another from")

/** "45m", "1h 20m", "90s", "2m30s", or a plain number of minutes ("12"). */
fun parseDuration(s: String, label: String): Long {
    val t = s.trim().lowercase().replace(" ", "")
    if (t.isEmpty()) fail("$label: write how long, like 12m, 1h 20m or 90s.")
    val secs = if (Regex("""^\d+(\.\d+)?$""").matches(t)) {
        Math.round(Num.parse(t, label, positive = true, max = 1440.0) * 60)
    } else {
        val m = Regex("""^(?:(\d+)h)?(?:(\d+)m(?:in)?)?(?:(\d+)s)?$""").matchEntire(t)
        if (m == null || t.isEmpty() || m.groupValues.drop(1).all { it.isEmpty() }) fail("$label: \"${s.trim()}\" is not a time. Write it like 12m, 1h 20m, 90s or 2m 30s.")
        val (h, mi, se) = m.groupValues.drop(1).map { if (it.isEmpty()) 0L else it.toLong().coerceAtMost(100000) }
        h * 3600 + mi * 60 + se
    }
    if (secs <= 0) fail("$label must be longer than 0.")
    if (secs > 86400) fail("$label must be 24 hours or less.")
    return secs
}

/** Seconds after midnight for "20:30", "8:30 pm", "8 pm" or "20:30:15". */
fun parseClock(s: String?): Long {
    val t = s.orEmpty().trim().lowercase().replace(".", "")
    val m = Regex("""^(\d{1,2})(?::(\d{2}))?(?::(\d{2}))?\s*([ap]m)?$""").matchEntire(t)
        ?: fail("Write the clock time like 20:30 or 8:30 pm.")
    var h = m.groupValues[1].toInt()
    val min = m.groupValues[2].ifEmpty { if (m.groupValues[4].isEmpty()) fail("Write the clock time with minutes, like 20:30 or 8:30 pm.") else "0" }.toInt()
    val sec = m.groupValues[3].ifEmpty { "0" }.toInt()
    val ap = m.groupValues[4]
    if (min > 59 || sec > 59) fail("Minutes and seconds go up to 59.")
    if (ap.isNotEmpty()) {
        if (h !in 1..12) fail("With am/pm the hour must be 1 to 12.")
        h = (h % 12) + if (ap == "pm") 12 else 0
    } else if (h > 23) fail("The hour must be 0 to 23 (or add am/pm).")
    return h * 3600L + min * 60 + sec
}

fun duration(s: Long): String {
    val h = s / 3600; val m = s % 3600 / 60; val sec = s % 60
    return listOfNotNull(if (h > 0) "${h}h" else null, if (m > 0) "${m}m" else null, if (sec > 0) "${sec}s" else null).joinToString(" ")
}

fun clock(t: Long, seconds: Boolean): String {
    val day = Math.floorDiv(t, 86400L); val s = Math.floorMod(t, 86400L)
    val h = s / 3600; val m = s % 3600 / 60; val sec = s % 60
    val h12 = if (h % 12 == 0L) 12 else h % 12
    val base = "$h12:" + String.format(Locale.US, "%02d", m) + (if (seconds) ":" + String.format(Locale.US, "%02d", sec) else "") + if (h < 12) " AM" else " PM"
    return base + when (day) { 0L -> ""; 1L -> " (next day)"; -1L -> " (day before)"; else -> if (day > 0) " (+$day days)" else " ($day days)" }
}

fun parsePresets(text: String?): List<Preset> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add a preset, like \"Chai, 7m\".")
    if (lines.size > 50) fail("Keep 50 presets or fewer.")
    return lines.mapIndexed { i, line ->
        val k = line.lastIndexOf(',')
        if (k <= 0) fail("Line ${i + 1}: write name, time, like \"Chai, 7m\".")
        Preset(i + 1, line.substring(0, k).trim(), parseDuration(line.substring(k + 1), "Line ${i + 1} (${line.substring(0, k).trim()})"))
    }
}

/** "1, 3, 4" -> those presets; empty -> all. Commas are separators here, never thousands. */
fun choose(all: List<Preset>, which: String?): List<Preset> {
    val t = which.orEmpty().trim()
    if (t.isEmpty()) return all
    val nums = t.split(Regex("[,\\s]+")).filter { it.isNotEmpty() }.map {
        val n = it.toIntOrNull() ?: fail("Use preset numbers like 1, 3, 4. \"$it\" is not a number.")
        if (n !in 1..all.size) fail("There is no preset number $n; you have ${all.size}.")
        n
    }
    if (nums.toSet().size != nums.size) fail("A preset number is listed twice.")
    return nums.map { all[it - 1] }
}

fun buildSpec() = AppSpec(
    title = "Timer Presets",
    tagline = "Named timers for cooking and more",
    fields = listOf(
        Field("presets", "Presets: name, time", FieldType.MULTILINE,
            "Chicken karahi, 35m\nRice, 25m\nRoti dough rest, 30m\nRaita in the fridge, 15m\nChai, 7m\nHair mehndi, 1h 30m\nWashing machine, 1h 5m",
            help = "Times like 7m, 1h 30m, 90s or 2m 30s. A plain number means minutes."),
        Field("use", "Use presets (numbers, empty = all)", FieldType.TEXT, "1, 2, 3, 4, 5"),
        Field("mode", "Plan", FieldType.SELECT, MODES[0], MODES),
        Field("time", "Clock time", FieldType.TEXT, "20:30", help = "For example 20:30 or 8:30 pm."),
    ),
) { v ->
    val all = parsePresets(v["presets"])
    val chosen = choose(all, v["use"])
    val mode = v["mode"] ?: MODES[0]
    val t0 = parseClock(v["time"])
    val secs = chosen.any { it.seconds % 60 != 0L } || t0 % 60 != 0L
    // start/end in seconds after midnight of the chosen day (may go below 0 or past a day).
    val plan: List<Triple<Preset, Long, Long>> = when (mode) {
        MODES[0] -> chosen.map { Triple(it, t0 - it.seconds, t0) }.sortedBy { it.second }
        MODES[1] -> chosen.map { Triple(it, t0, t0 + it.seconds) }.sortedBy { it.third }
        else -> { var t = t0; chosen.map { p -> Triple(p, t, t + p.seconds).also { t += p.seconds } } }
    }
    val first = plan.minOf { it.second }; val last = plan.maxOf { it.third }
    val longest = chosen.maxByOrNull { it.seconds }!!
    val headline = when (mode) {
        MODES[0] -> "Start ${plan.first().first.name} at" to clock(first, secs)
        MODES[1] -> "Everything ready at" to "${clock(last, secs)} (${plan.last().first.name} last)"
        else -> "All done at" to clock(last, secs)
    }
    Output(
        items = listOf(
            headline,
            "From first start to last finish" to duration(last - first),
            "Timers to set" to "${chosen.size} of ${all.size} presets",
            "Longest" to "${longest.name}, ${duration(longest.seconds)}",
        ),
        columns = listOf("#", "Preset", "Takes", "Start at", "Ready at"),
        rows = plan.map { (p, s, e) -> listOf("${p.number}", p.name, duration(p.seconds), clock(s, secs), clock(e, secs)) },
        note = "This app plans the times; it cannot ring. Set each one in your phone's Clock app (Timer or Alarm) using the times above.",
    )
}
