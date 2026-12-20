package com.smallapps.hiitintervaltimer

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.util.Locale

/** "40", "40s", "1:30" or "90 sec" to seconds, from [min] to [max]. */
fun parseSecs(s: String?, label: String, min: Int, max: Int): Int {
    val t = s.orEmpty().trim().lowercase().removeSuffix("seconds").removeSuffix("secs").removeSuffix("sec").removeSuffix("s").trim()
    val m = Regex("""^(?:(\d{1,3}):)?(\d{1,4})$""").matchEntire(t) ?: fail("$label: write seconds like 40, or minutes and seconds like 1:30.")
    if (m.groupValues[1].isNotEmpty() && (m.groupValues[2].length != 2 || m.groupValues[2].toInt() > 59)) fail("$label: write minutes and seconds like 1:30, with 00 to 59 seconds.")
    val secs = m.groupValues[1].ifEmpty { "0" }.toInt() * 60 + m.groupValues[2].toInt()
    if (secs < min || secs > max) fail("$label must be from ${mss(min)} to ${mss(max)}.")
    return secs
}

fun mss(s: Int): String = if (s >= 3600) "${s / 3600}:${String.format(Locale.US, "%02d:%02d", s % 3600 / 60, s % 60)}" else "${s / 60}:${String.format(Locale.US, "%02d", s % 60)}"

data class Interval(val start: Int, val length: Int, val name: String, val isWork: Boolean)

/** The whole workout in order. Every round is work then rest; sets are separated by an extra rest. Zero-length parts are left out. */
fun plan(warm: Int, work: Int, rest: Int, rounds: Int, sets: Int, setRest: Int, cool: Int, exercises: List<String>): List<Interval> {
    val out = ArrayList<Interval>()
    var t = 0
    fun add(len: Int, name: String, isWork: Boolean = false) { if (len > 0) { out += Interval(t, len, name, isWork); t += len } }
    add(warm, "Warm-up")
    for (s in 1..sets) {
        for (r in 1..rounds) {
            val ex = if (exercises.isEmpty()) "" else ": " + exercises[(r - 1) % exercises.size]
            add(work, (if (sets > 1) "Set $s, " else "") + "round $r work$ex", true)
            add(rest, "Rest")
        }
        if (s < sets) add(setRest, "Rest between sets")
    }
    add(cool, "Cool-down")
    return out
}

fun buildSpec() = AppSpec(
    title = "HIIT Interval Timer",
    tagline = "Rounds of work and rest with beeps",
    fields = listOf(
        Field("work", "Work (seconds or m:ss)", FieldType.TEXT, "40", help = "Tabata: 20 work, 10 rest, 8 rounds, 1 set."),
        Field("rest", "Rest after each round", FieldType.TEXT, "20"),
        Field("rounds", "Rounds in a set", default = "8"),
        Field("sets", "Sets", default = "2"),
        Field("setRest", "Extra rest between sets", FieldType.TEXT, "1:00"),
        Field("warm", "Warm-up", FieldType.TEXT, "3:00"),
        Field("cool", "Cool-down", FieldType.TEXT, "2:00"),
        Field("exercises", "Exercises, one per line (they take turns)", FieldType.MULTILINE, "Jumping jacks\nSquats\nPush-ups\nMountain climbers"),
    ),
) { v ->
    val work = parseSecs(v["work"], "Work", 5, 600)
    val rest = parseSecs(v["rest"], "Rest", 0, 600)
    val rounds = Num.parseInt(v["rounds"], "Rounds", min = 1, max = 50)
    val sets = Num.parseInt(v["sets"], "Sets", min = 1, max = 20)
    val setRest = parseSecs(v["setRest"], "Rest between sets", 0, 1800)
    val warm = parseSecs(v["warm"], "Warm-up", 0, 1800)
    val cool = parseSecs(v["cool"], "Cool-down", 0, 1800)
    val ex = v["exercises"].orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (ex.size > 50) fail("List 50 exercises or fewer.")
    if (ex.any { it.length > 60 }) fail("Keep each exercise name under 60 characters.")
    val p = plan(warm, work, rest, rounds, sets, setRest, cool, ex)
    val total = p.last().let { it.start + it.length }
    if (total > 4 * 3600) fail("That session is ${mss(total)} long. Keep it under 4 hours: fewer rounds or sets.")
    val workSum = p.filter { it.isWork }.sumOf { it.length }
    val restSum = rounds * sets * rest + (sets - 1) * setRest
    val g = gcd(work, rest)
    Output(
        items = listOf(
            "Total time" to mss(total),
            "Working" to "${mss(workSum)} (${Num.fmt(workSum * 100.0 / total, 0)}% of the session)",
            "Resting" to mss(restSum) + if (sets > 1 && setRest > 0) " (including ${mss((sets - 1) * setRest)} between sets)" else "",
            "Warm-up and cool-down" to mss(warm + cool),
            "Work to rest" to if (rest == 0) "No rest" else "${work / g} : ${rest / g}",
            "Changes to watch for" to "${p.size - 1} (${rounds * sets} work intervals)",
        ),
        text = if (ex.isEmpty()) null else "Each set: " + (1..rounds).joinToString(", ") { ex[(it - 1) % ex.size] } +
            if (ex.size > rounds) "\n(Only the first $rounds exercises fit in a set.)" else "",
        columns = listOf("Starts at", "Length", "Do"),
        rows = p.map { listOf(mss(it.start), mss(it.length), it.name) },
        note = "This screen cannot beep or count down. Start your phone's stopwatch and change when it shows each \"Starts at\" time, " +
            "or type these numbers into your phone's own interval timer. Every round is work then rest.",
    )
}

private tailrec fun gcd(a: Int, b: Int): Int = if (b == 0) a else gcd(b, a % b)
