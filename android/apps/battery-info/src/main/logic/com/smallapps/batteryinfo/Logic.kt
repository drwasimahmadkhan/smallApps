package com.smallapps.batteryinfo

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail

// Codes reported by Android in the battery broadcast (android.os.BatteryManager).
fun healthLabel(code: Int) = when (code) {
    2 -> "Good"; 3 -> "Overheating"; 4 -> "Dead (needs replacing)"; 5 -> "Over voltage"
    6 -> "Failure reported"; 7 -> "Too cold"; else -> "Not reported"
}

fun statusLabel(code: Int) = when (code) {
    2 -> "Charging"; 3 -> "Discharging"; 4 -> "Not charging"; 5 -> "Full"; else -> "Unknown"
}

fun pluggedLabel(code: Int) = when (code) {
    1 -> "Wall charger (AC)"; 2 -> "USB"; 4 -> "Wireless"; 8 -> "Dock"; 0 -> "Not plugged in"; else -> "Plugged in"
}

/**
 * A rough reading of battery temperature. Lithium-ion cells are normally charged between 0 and 45 °C
 * (the usual range in cell makers' datasheets); phones run warm, roughly 25 to 40 °C, in normal use.
 */
fun temperatureNote(c: Double): String = when {
    c < 0 -> "Too cold to charge: let the phone warm up first"
    c < 10 -> "Cool"
    c < 40 -> "Normal"
    c < 45 -> "Warm: avoid heavy games or charging in the sun"
    else -> "Hot: unplug, close heavy apps and let it cool"
}

/** Percent of a battery from the broadcast's level and scale, or null when they make no sense. */
fun percent(level: Int, scale: Int): Int? = if (level < 0 || scale <= 0 || level > scale) null else Math.round(level * 100.0 / scale).toInt()

data class Reading(val minutes: Int, val time: String, val pct: Double)

private val timeRe = Regex("""^(\d{1,2}):(\d{2})$""")

/**
 * Reads "HH:MM, percent" lines in the order they were noted. A time earlier than the one before means
 * the next day (the same time twice is refused), so readings can run past midnight; [Reading.minutes] counts from the first reading's midnight.
 */
fun parseReadings(text: String?): List<Reading> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.size < 2) fail("Add at least two readings, like \"08:00, 100\" and \"10:30, 86\".")
    if (lines.size > 200) fail("Use 200 readings or fewer.")
    var day = 0
    var last = -1
    return lines.mapIndexed { i, line ->
        val p = Rows.fields(line, 2)
        if (p.size != 2) fail("Line ${i + 1}: write the time and the battery percent, like \"10:30, 86\".")
        val m = timeRe.matchEntire(p[0]) ?: fail("Line ${i + 1}: write the time as HH:MM in 24-hour time, like 14:05.")
        val h = m.groupValues[1].toInt(); val mi = m.groupValues[2].toInt()
        if (h > 23 || mi > 59) fail("Line ${i + 1}: ${p[0]} is not a time of day.")
        val pct = Num.parse(p[1].removeSuffix("%"), "the percent on line ${i + 1}", 0.0, 100.0)
        var t = day * 1440 + h * 60 + mi
        if (t == last) fail("Line ${i + 1}: ${p[0]} is the same time as the line before; keep one of them.")
        if (t < last) { day++; t += 1440 }
        if (day > 6) fail("Line ${i + 1}: the readings span more than a week; start a new log.")
        last = t
        Reading(t, p[0], pct)
    }
}

/** "5 h 47 min" for a number of hours. */
fun duration(hours: Double): String {
    val total = Math.round(hours * 60)
    return when {
        total < 60 -> "$total min"
        total % 60 == 0L -> "${total / 60} h"
        else -> "${total / 60} h ${total % 60} min"
    }
}

/** A log with one more reading added at the end (used by the "Add reading" button). */
fun appendReading(log: String?, hour: Int, minute: Int, pct: Int): String {
    val line = String.format(java.util.Locale.US, "%02d:%02d, %d", hour, minute, pct)
    val t = log.orEmpty().trimEnd()
    return if (t.isEmpty()) line else "$t\n$line"
}

fun buildSpec() = AppSpec(
    title = "Battery Info",
    tagline = "Battery health and temperature",
    fields = listOf(
        Field("log", "Battery readings: time, percent", FieldType.MULTILINE, "08:00, 100\n10:30, 86\n13:15, 70\n16:40, 52",
            help = "Tap \"Add reading\" above now and then, or type what the status bar showed. 24-hour times."),
        Field("capacity", "Battery capacity (mAh)", default = "5000", help = "From the phone's specifications, for the current estimate."),
        Field("warn", "Plan to charge at (%)", default = "20"),
    ),
) { v ->
    val r = parseReadings(v["log"])
    val cap = Num.parse(v["capacity"], "the battery capacity", 500.0, 30_000.0)
    val warn = Num.parse(v["warn"], "the charge-at level", 0.0, 99.0)
    var down = 0.0; var downH = 0.0; var up = 0.0; var upH = 0.0
    val rows = r.mapIndexed { i, x ->
        if (i == 0) return@mapIndexed listOf(x.time, Num.fmtSmart(x.pct) + "%", "—", "—")
        val prev = r[i - 1]
        val h = (x.minutes - prev.minutes) / 60.0
        val d = x.pct - prev.pct
        if (d < 0) { down += -d; downH += h } else if (d > 0) { up += d; upH += h } else if (x.pct < 100) downH += h // steady at 100% = still on the charger
        listOf(x.time + if (x.minutes >= 1440 * (1 + (prev.minutes / 1440))) " (next day)" else "",
            Num.fmtSmart(x.pct) + "%", (if (d > 0) "+" else "") + Num.fmtSmart(Num.round(d, 1)) + "%",
            (if (d > 0) "+" else "") + Num.fmt(d / h, 1) + "% an hour")
    }
    val now = r.last().pct
    val items = ArrayList<Pair<String, String>>()
    if (downH > 0 && down > 0) {
        val rate = down / downH
        items += "Average drain" to "${Num.fmt(rate, 1)}% an hour"
        items += "Time until ${Num.fmtSmart(warn)}%" to if (now <= warn) "Already at or below it: charge now" else duration((now - warn) / rate)
        items += "Time until empty" to duration(now / rate)
        items += "Average current drawn" to "${Num.fmt(rate * cap / 100, 0)} mA"
        items += "A full charge would last" to duration(100 / rate)
    } else items += "Average drain" to "No drop between readings yet"
    if (upH > 0 && up > 0) items += "Charging speed" to "${Num.fmt(up / upH, 1)}% an hour"
    Output(
        items = items,
        columns = listOf("Time", "Battery", "Change", "Rate"),
        rows = rows,
        note = "Drain is averaged over the time the level fell or held below 100%; time charging, or held at 100% on the charger, is left out. " +
            "The current is an estimate from the percent and the capacity you typed. Android does not let apps read the battery's " +
            "remaining capacity, so \"health\" above is the status Android reports, not a percent of the original capacity.",
    )
}
