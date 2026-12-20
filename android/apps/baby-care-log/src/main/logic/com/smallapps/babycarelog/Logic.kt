package com.smallapps.babycarelog

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.util.Locale

enum class Kind(val label: String) { BOTTLE("Bottle"), BREAST("Breastfeed"), SLEEP("Sleep"), WET("Wet diaper"), DIRTY("Dirty diaper"), BOTH("Wet and dirty diaper") }

/** One line of the day: [amount] is ml for a bottle and minutes for a breastfeed or sleep. [side] is L, R or B. */
data class Entry(val time: Int, val kind: Kind, val amount: Int?, val side: Char?)

fun parseTime(s: String?, label: String): Int {
    val m = Regex("""^(\d{1,2})[:.](\d{2})$""").matchEntire(s?.trim() ?: "") ?: fail("Enter $label as a 24-hour time, like 08:30 or 21:15.")
    val h = m.groupValues[1].toInt(); val min = m.groupValues[2].toInt()
    if (h > 23 || min > 59) fail("$label is not a real time; use 00:00 to 23:59.")
    return h * 60 + min
}

fun hhmm(min: Int) = String.format(Locale.US, "%02d:%02d", min / 60, min % 60)

fun dur(min: Int) = when { min < 60 -> "$min min"; min % 60 == 0 -> "${min / 60} h"; else -> "${min / 60} h ${min % 60} min" }

/** "90", "45m", "1h30", "1h 30m" or "1.5h" to minutes. */
fun parseDuration(s: String, label: String): Int {
    val m = Regex("""^(?:(\d{1,2}(?:\.\d+)?)h)?(?:(\d{1,3})(?:m|min|mins)?)?$""").matchEntire(s.lowercase().replace(" ", ""))
    if (m == null || s.isBlank()) fail("$label: write the length in minutes (like 45) or hours (like 1h30).")
    val min = Math.round((m.groupValues[1].ifEmpty { "0" }.toDouble()) * 60).toInt() + m.groupValues[2].ifEmpty { "0" }.toInt()
    if (min < 1 || min > 720) fail("$label: the length must be from 1 minute to 12 hours.")
    return min
}

fun parseDay(text: String?): List<Entry> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val t = line.split(Regex("""\s+"""))
        val label = "Line ${i + 1}"
        val time = parseTime(t[0], "The time on line ${i + 1}")
        val rest = t.drop(2)
        when (t.getOrNull(1)?.lowercase()) {
            "bottle", "feed", "formula" -> {
                val ml = rest.joinToString("").lowercase().removeSuffix("ml")
                if (ml.isEmpty()) fail("$label: add the amount in ml, like \"08:30 bottle 90\".")
                Entry(time, Kind.BOTTLE, Num.parseInt(ml, "Bottle amount on line ${i + 1}", min = 1, max = 400), null)
            }
            "breast", "bf", "nursing" -> {
                val sides = mutableSetOf<Char>(); var min: Int? = null
                rest.forEach { w ->
                    when (w.lowercase()) {
                        "l", "left" -> sides += 'L'; "r", "right" -> sides += 'R'; "b", "both" -> { sides += 'L'; sides += 'R' }
                        else -> min = (min ?: 0) + parseDuration(w, label)
                    }
                }
                if ((min ?: 0) > 180) fail("$label: a breastfeed longer than 3 hours; check the minutes.")
                Entry(time, Kind.BREAST, min, if (sides.size == 2) 'B' else sides.firstOrNull())
            }
            "sleep", "nap" -> Entry(time, Kind.SLEEP, parseDuration(rest.joinToString(""), label), null)
            "wet", "pee" -> Entry(time, Kind.WET, null, null)
            "dirty", "poo", "poop" -> Entry(time, Kind.DIRTY, null, null)
            "both" -> Entry(time, Kind.BOTH, null, null)
            else -> fail("$label: after the time write bottle, breast, sleep, wet, dirty or both, like \"08:30 bottle 90\".")
        }
    }
    if (out.isEmpty()) fail("Add at least one entry, like \"08:30 bottle 90\".")
    if (out.size > 300) fail("That is more than 300 entries for one day; start a new day's log.")
    return out
}

private fun side(c: Char?) = when (c) { 'L' -> "left"; 'R' -> "right"; 'B' -> "both sides"; else -> "" }

fun buildSpec() = AppSpec(
    title = "Baby Care Log",
    tagline = "Feeds, sleep and diapers",
    fields = listOf(
        Field("log", "Today, in order: time, what, amount", FieldType.MULTILINE,
            "00:30 breast 20 R\n02:00 sleep 2h30\n04:40 bottle 90\n05:00 wet\n07:15 breast 15 L\n08:00 sleep 1h15\n09:30 dirty\n10:20 bottle 100\n11:00 sleep 45\n12:30 both\n" +
                "13:40 breast 20 R\n15:00 sleep 2h\n16:30 wet\n17:10 bottle 110\n19:00 wet\n20:30 breast 15 L",
            help = "bottle ml, breast minutes and L or R, sleep 45 or 1h30, wet, dirty, both."),
        Field("now", "Time now (24-hour)", FieldType.TEXT, java.time.LocalTime.now().let { hhmm(it.hour * 60 + it.minute) }),
        Field("every", "Feed every (hours)", default = "3"),
        Field("weight", "Baby's weight in kg (optional)", default = "4.5"),
    ),
) { v ->
    val day = parseDay(v["log"])
    val now = parseTime(v["now"], "Time now")
    val every = Num.parse(v["every"], "Feed every", min = 0.5, max = 12.0)
    val weight = v["weight"]?.takeIf { it.isNotBlank() }?.let { Num.parse(it, "Baby's weight", min = 1.0, max = 25.0) }
    val bottles = day.filter { it.kind == Kind.BOTTLE }; val breasts = day.filter { it.kind == Kind.BREAST }
    val feeds = day.filter { it.kind == Kind.BOTTLE || it.kind == Kind.BREAST }
    val sleeps = day.filter { it.kind == Kind.SLEEP }
    val wet = day.count { it.kind == Kind.WET || it.kind == Kind.BOTH }; val dirty = day.count { it.kind == Kind.DIRTY || it.kind == Kind.BOTH }
    val lastFeed = feeds.lastOrNull()
    val lastText = lastFeed?.let { f ->
        val ago = ((now - f.time) % 1440 + 1440) % 1440
        val wait = Math.round(every * 60).toInt() - ago
        "${hhmm(f.time)} (${dur(ago).let { if (ago == 0) "just now" else "$it ago" }}); " +
            if (wait > 0) "next around ${hhmm((f.time + Math.round(every * 60).toInt()) % 1440)}" else "next feed is due now"
    } ?: "No feeds logged yet"
    val lastSide = breasts.lastOrNull { it.side != null }?.side
    Output(
        items = listOfNotNull(
            "Last feed" to lastText,
            "Feeds" to "${feeds.size} (${bottles.size} bottle${if (bottles.size == 1) "" else "s"}, ${bottles.sumOf { it.amount ?: 0 }} ml; " +
                "${breasts.size} breastfeed${if (breasts.size == 1) "" else "s"}, ${breasts.sumOf { it.amount ?: 0 }} min)",
            "Next breast side" to when (lastSide) { 'L' -> "Right (last was left)"; 'R' -> "Left (last was right)"; 'B' -> "Either (last feed used both sides)"; else -> "Either" },
            "Sleep" to if (sleeps.isEmpty()) "None logged" else "${dur(sleeps.sumOf { it.amount ?: 0 })} in ${sleeps.size} sleep${if (sleeps.size == 1) "" else "s"}; longest ${dur(sleeps.maxOf { it.amount ?: 0 })}",
            "Diapers" to "$wet wet, $dirty dirty (${day.count { it.kind in setOf(Kind.WET, Kind.DIRTY, Kind.BOTH) }} changes)",
            "Wet diaper check" to if (wet >= 6) "$wet wet: a good sign of enough milk" else "$wet so far; after the first week, 6 or more a day is the usual sign of enough milk",
            weight?.let { "Formula guide" to "About ${Num.fmt(Math.min(150 * it, 1000.0), 0)} ml a day if fully bottle-fed (150 ml per kg, under 6 months)" },
        ),
        columns = listOf("Time", "What", "Amount"),
        rows = day.map { e ->
            listOf(hhmm(e.time), e.kind.label + (e.side?.let { " (${side(it)})" } ?: ""),
                when (e.kind) { Kind.BOTTLE -> "${e.amount} ml"; Kind.BREAST, Kind.SLEEP -> e.amount?.let { dur(it) } ?: ""; else -> "" })
        },
        note = "Feed on demand: hunger cues matter more than the clock. Call a doctor if your baby has fewer wet diapers than usual, " +
            "a fever, will not feed, or is unusually sleepy. Start a fresh log each day.",
    )
}
