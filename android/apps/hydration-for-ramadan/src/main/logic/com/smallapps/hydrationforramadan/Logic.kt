package com.smallapps.hydrationforramadan

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import kotlin.math.ceil

/** "17:45" -> minutes after midnight. */
fun clock(s: String?, label: String): Int {
    val m = Regex("""^(\d{1,2}):(\d{2})$""").matchEntire(s?.trim() ?: "") ?: fail("Enter $label as HH:MM, for example 18:05.")
    val h = m.groupValues[1].toInt(); val mi = m.groupValues[2].toInt()
    if (h > 23 || mi > 59) fail("$label is not a real time.")
    return h * 60 + mi
}

fun hhmm(min: Int): String { val x = ((min % 1440) + 1440) % 1440; return String.format(java.util.Locale.US, "%02d:%02d", x / 60, x % 60) }

/** Minutes awake between iftar and the end of sehri, leaving out sleep. */
fun awakeMinutes(iftar: Int, sehri: Int, sleep: Int, wake: Int): Int = windows(iftar, sehri, sleep, wake).sumOf { it.second - it.first }

/** Awake stretches as minutes after iftar: before sleep, and from waking until sehri ends. */
fun windows(iftar: Int, sehri: Int, sleep: Int, wake: Int): List<Pair<Int, Int>> {
    fun after(t: Int) = ((t - iftar) % 1440 + 1440) % 1440
    val end = after(sehri).let { if (it == 0) fail("Iftar and sehri can't be the same time.") else it }
    val s = after(sleep); val w = after(wake)
    if (s in 1 until end && w in 1 until s) fail("You wake for sehri (${hhmm(wake)}) before you go to sleep (${hhmm(sleep)}). Check the two times.")
    if (s == 0 && w >= end) return emptyList()   // asleep from iftar until after sehri
    return when {
        s < w && w <= end -> listOf(0 to s, w to end)   // sleep, then wake for sehri
        s in 1 until end && w > end -> listOf(0 to s)   // sleeps through sehri
        else -> listOf(0 to end)                        // no sleep in the night
    }
}

/** Times of each glass, spread evenly over the awake hours between iftar and the end of sehri. */
fun plan(iftar: Int, sehri: Int, sleep: Int, wake: Int, glasses: Int): List<Int> {
    val windows = windows(iftar, sehri, sleep, wake)
    val awake = windows.sumOf { it.second - it.first }
    if (awake <= 0) fail("There is no time awake between iftar and sehri. Check the times.")
    return (0 until glasses).map { k ->
        var pos = ((k + 0.5) * awake / glasses).toInt()
        var t = 0
        for ((a, b) in windows) { if (pos < b - a) { t = a + pos; break }; pos -= b - a }
        iftar + t
    }
}

fun buildSpec() = AppSpec(
    title = "Hydration for Ramadan",
    tagline = "Water plan between iftar and sehri",
    fields = listOf(
        Field("iftar", "Iftar time (HH:MM)", FieldType.TEXT, "17:30"),
        Field("sehri", "Sehri ends (HH:MM)", FieldType.TEXT, "05:15"),
        Field("sleep", "You go to sleep", FieldType.TEXT, "23:30"),
        Field("wake", "You wake for sehri", FieldType.TEXT, "04:15"),
        Field("goal", "Water goal (litres)", default = "2.5"),
        Field("glass", "Glass size (ml)", default = "250"),
    ),
) { v ->
    val goal = Num.parse(v["goal"], "Water goal", positive = true, max = 8.0)
    val glass = Num.parse(v["glass"], "Glass size", min = 50.0, max = 2000.0)
    val n = ceil(goal * 1000 / glass - 1e-9).toInt()
    val iftar = clock(v["iftar"], "Iftar time"); val sehri = clock(v["sehri"], "Sehri time")
    val sleep = clock(v["sleep"], "Sleep time"); val wake = clock(v["wake"], "Wake time")
    val times = plan(iftar, sehri, sleep, wake, n)
    val awake = awakeMinutes(iftar, sehri, sleep, wake)
    val gap = awake.toDouble() / n
    Output(
        items = listOf("Glasses" to "$n", "First glass" to hhmm(times.first()), "Last glass" to hhmm(times.last()),
            "Water in total" to "${Num.fmtSmart(n * glass / 1000.0, 3)} L", "Awake time to drink" to "${awake / 60} h ${awake % 60} min",
            "One glass about every" to "${Math.round(gap)} min"),
        columns = listOf("Glass", "Time"), rows = times.mapIndexed { i, t -> listOf("${i + 1}", hhmm(t)) },
        note = (if (gap < 10) "That is a glass less than every 10 minutes; a smaller goal or bigger glass is easier to manage. " else "") + "Sip rather than gulp, and drink less with heavy fried food. If you have kidney or heart problems, ask your doctor how much to drink.",
    )
}
