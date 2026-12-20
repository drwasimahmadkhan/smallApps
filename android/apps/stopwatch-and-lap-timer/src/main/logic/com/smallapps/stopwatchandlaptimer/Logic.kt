package com.smallapps.stopwatchandlaptimer

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.util.Locale
import kotlin.math.abs

/** A time the user typed: milliseconds, and how many decimals of a second it was written with. */
data class Typed(val ms: Long, val decimals: Int)

private val LEAD = Regex("""^(?:#\s*\d+|lap\s*\d+\s*[:.)-]?|\d+[.)])\s+""", RegexOption.IGNORE_CASE)
private val SECS = Regex("""^(\d+)(?:\.(\d{1,3}))?$""")

/**
 * Reads "83.15", "1:23.15", "1:23" or "1:02:03.5" (h:mm:ss). Seconds after a colon need two digits and
 * must be under 60, so "1:5" or "1:75" are refused instead of guessed. Up to 3 decimals.
 */
fun parseTime(raw: String, label: String): Typed {
    val t = raw.trim().replace(LEAD, "").trim()
    if (t.isEmpty()) fail("$label is empty.")
    if (',' in t) fail("$label: use a point for parts of a second, like 1:23.45, not a comma.")
    val parts = t.split(':')
    if (parts.size > 3) fail("$label: write a time like 83.4, 1:23.45 or 1:02:03.")
    val sec = SECS.matchEntire(parts.last()) ?: fail("$label: \"$raw\" is not a time. Write it like 83.4, 1:23.45 or 1:02:03.")
    val whole = sec.groupValues[1]
    if (parts.size >= 2 && (whole.length != 2 || whole.toInt() > 59)) fail("$label: after a colon, write seconds as two digits from 00 to 59, like 1:05.")
    if (parts.size == 1 && whole.length > 6) fail("$label is too long. Keep each time under 24 hours.")
    var minutes = 0L
    if (parts.size == 3) {
        val m = parts[1]
        if (!Regex("""^\d{2}$""").matches(m) || m.toInt() > 59) fail("$label: in h:mm:ss, write minutes as two digits from 00 to 59.")
        if (!Regex("""^\d{1,2}$""").matches(parts[0])) fail("$label: write hours as a number, like 1:02:03.")
        minutes = parts[0].toLong() * 60 + m.toLong()
    } else if (parts.size == 2) {
        if (!Regex("""^\d{1,4}$""").matches(parts[0])) fail("$label: write minutes as a number, like 1:23.45.")
        minutes = parts[0].toLong()
    }
    val frac = sec.groupValues[2]
    val ms = (minutes * 60 + whole.toLong()) * 1000 + frac.padEnd(3, '0').toLong()
    if (ms > 24 * 3600_000L) fail("$label is longer than 24 hours.")
    return Typed(ms, frac.length)
}

/** Milliseconds as m:ss.cc or h:mm:ss.cc with [decimals] places (rounded half up); a sign when [signed]. */
fun show(ms: Long, decimals: Int, signed: Boolean = false): String {
    val unit = when (decimals) { 0 -> 1000L; 1 -> 100L; 2 -> 10L; else -> 1L }
    val a = (abs(ms) + unit / 2) / unit * unit
    val sign = if (!signed) (if (ms < 0 && a > 0) "-" else "") else if (a == 0L) "±" else if (ms < 0) "−" else "+"
    val h = a / 3600_000; val m = a / 60_000 % 60; val s = a / 1000 % 60
    val body = if (h > 0) String.format(Locale.US, "%d:%02d:%02d", h, m, s) else String.format(Locale.US, "%d:%02d", m, s)
    val frac = if (decimals == 0) "" else "." + String.format(Locale.US, "%03d", a % 1000).take(decimals)
    return sign + body + frac
}

data class Lap(val n: Int, val ms: Long, val total: Long)

val KINDS = listOf("Lap times (each lap on its own)", "Split times (running total)")
val FORMATS = listOf("CSV for Excel or Google Sheets", "Plain text")

/** Lines of lap or split times -> laps with running totals, and the most decimals written. */
fun parseLaps(text: String?, splits: Boolean): Pair<List<Lap>, Int> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add your times, one per line, like 1:25.30.")
    if (lines.size > 500) fail("Keep it to 500 laps or fewer.")
    val typed = lines.mapIndexed { i, l -> parseTime(l, "Line ${i + 1}") }
    val out = ArrayList<Lap>()
    var prev = 0L
    typed.forEachIndexed { i, t ->
        val lap = if (splits) t.ms - prev else t.ms
        if (splits && t.ms <= prev) fail("Line ${i + 1}: split times must keep growing, but ${show(t.ms, t.decimals)} is not after ${show(prev, t.decimals)}. Did you mean Lap times?")
        if (lap <= 0) fail("Line ${i + 1}: a lap must take more than zero time.")
        val total = prev.let { if (splits) t.ms else it + lap }
        if (total > 99 * 3600_000L) fail("The total is over 99 hours. Check the times.")
        out += Lap(i + 1, lap, total)
        prev = total
    }
    return out to typed.maxOf { it.decimals }
}

private fun csvText(s: String) = "\"" + s.replace("\"", "\"\"") + "\""

fun buildSpec() = AppSpec(
    title = "Stopwatch & Lap Timer",
    tagline = "Laps with export",
    fields = listOf(
        Field("laps", "Times, one per line", FieldType.MULTILINE, "1:25.30\n1:22.10\n1:23.80\n1:21.40",
            help = "Time with your phone's Clock stopwatch, then type or paste each lap here. Lines like \"#3 1:23.80\" or \"Lap 3 1:23.80\" are fine."),
        Field("kind", "These times are", FieldType.SELECT, KINDS[0], KINDS),
        Field("distance", "Distance of one lap in metres (optional)", FieldType.TEXT, "400",
            help = "A running track lap is 400 m. Leave empty if laps are not a distance."),
        Field("name", "Name for the export", FieldType.TEXT, "400 m repeats"),
        Field("format", "Export as", FieldType.SELECT, FORMATS[0], FORMATS),
    ),
) { v ->
    val splits = KINDS.indexOf(v["kind"]) == 1
    val (laps, dec) = parseLaps(v["laps"], splits)
    val dRaw = v["distance"].orEmpty().trim()
    val dist = if (dRaw.isEmpty()) null else Num.parse(dRaw, "Lap distance", positive = true, max = 100_000.0)
    val name = v["name"].orEmpty().trim()
    if (name.length > 60) fail("Keep the export name to 60 characters or fewer.")
    val csv = FORMATS.indexOf(v["format"]) != 1
    val total = laps.last().total
    val avg = Math.round(total.toDouble() / laps.size)
    val fast = laps.minWith(compareBy<Lap> { it.ms }.thenBy { it.n })
    val slow = laps.maxWith(compareBy<Lap> { it.ms }.thenByDescending { it.n })
    fun pace(ms: Long) = dist?.let { show(Math.round(ms * 1000.0 / it), dec) }
    /** Speed over one lap of [ms]. */
    fun kmh(ms: Long) = dist?.let { Num.fmt(it / 1000.0 / (ms / 3_600_000.0), 2) }
    val many = laps.size > 1
    val same = slow.ms == fast.ms
    val items = mutableListOf(
        "Laps" to "${laps.size}" + if (dist != null) " × ${Num.fmtSmart(dist)} m = ${Num.fmtSmart(dist * laps.size / 1000.0, 3)} km" else "",
        "Total time" to show(total, dec),
        "Average lap" to show(avg, dec),
        "Fastest lap" to when { !many -> "Only one lap"; same -> "All laps took the same time"; else -> "Lap ${fast.n}, ${show(fast.ms, dec)}" },
        "Slowest lap" to when { !many -> "Only one lap"; same -> "All laps took the same time"; else -> "Lap ${slow.n}, ${show(slow.ms, dec)} (${show(slow.ms - fast.ms, dec)} slower than the fastest)" },
    )
    if (dist != null) {
        items += "Average pace" to "${pace(avg)} per km"
        items += "Average speed" to "${kmh(avg)} km/h"
    }
    val header = listOf("Lap", "Lap time", "Total time", "Vs average") + if (dist != null) listOf("Pace per km") else emptyList()
    val rows = laps.map { l ->
        listOf("${l.n}" + when { !many || same -> ""; l == fast -> " ★"; l == slow -> " (slowest)"; else -> "" },
            show(l.ms, dec), show(l.total, dec), show(l.ms - avg, dec, signed = true)) + listOfNotNull(pace(l.ms))
    }
    val export = if (csv) {
        (if (name.isEmpty()) "" else "Session,${csvText(name)}\n") +
            (listOf("Lap", "Lap time", "Total time") + if (dist != null) listOf("Pace per km") else emptyList()).joinToString(",") + "\n" +
            laps.joinToString("\n") { l -> (listOf("${l.n}", show(l.ms, dec), show(l.total, dec)) + listOfNotNull(pace(l.ms))).joinToString(",") }
    } else {
        (if (name.isEmpty()) "" else "$name\n") +
            laps.joinToString("\n") { l -> "Lap ${l.n}: ${show(l.ms, dec)} (total ${show(l.total, dec)})" + (pace(l.ms)?.let { ", $it per km" } ?: "") } +
            "\nTotal ${show(total, dec)}, average lap ${show(avg, dec)}"
    }
    Output(
        items = items,
        text = export,
        columns = header,
        rows = rows,
        note = "This app cannot run a live stopwatch: time the laps with your phone's Clock app, then enter them here to see the analysis. " +
            "Copy result copies everything, including the export above; paste the CSV lines into a spreadsheet, one per row. " +
            "Times are shown with as many decimals as you typed (rounded half up).",
    )
}
