package com.smallapps.parkingtimer

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail
import java.util.Locale
import kotlin.math.ceil
import kotlin.math.roundToInt

/** "14:20", "2:20 pm" or "12:05 am" to minutes after midnight. */
fun parseTime(s: String?, label: String): Int {
    val m = Regex("""^(\d{1,2})[:.](\d{2})\s*([ap])?\.?m?\.?$""", RegexOption.IGNORE_CASE).matchEntire(s.orEmpty().trim())
        ?: fail("Write $label like 14:20 or 2:20 pm.")
    var h = m.groupValues[1].toInt(); val min = m.groupValues[2].toInt()
    val ap = m.groupValues[3].lowercase()
    if (min > 59) fail("$label: minutes must be 00 to 59.")
    if (ap.isEmpty()) { if (h > 23) fail("$label: hours must be 0 to 23 (or add am/pm).") }
    else { if (h !in 1..12) fail("$label: with am/pm the hour must be 1 to 12."); h = h % 12 + if (ap == "p") 12 else 0 }
    return h * 60 + min
}

/** Minutes after the parking day's midnight; a time earlier than [parked] is taken as the next day. */
fun after(parked: Int, t: Int) = if (t < parked) t + 1440 else t

fun clock(minutes: Int): String {
    val m = Math.floorMod(minutes, 1440)
    return String.format(Locale.US, "%d:%02d %s", (m / 60 + 11) % 12 + 1, m % 60, if (m < 720) "am" else "pm") + if (minutes >= 1440) " (next day)" else ""
}

fun span(min: Int): String = when {
    min < 60 -> "$min min"
    min % 60 == 0 -> "${min / 60} h"
    else -> "${min / 60} h ${min % 60} min"
}

data class Pay(val at: Int, val minutes: Int, val rupees: Double)

/** "14:05, 2 h", "15:50, 30 min" or "15:50, Rs 50" (rupees are turned into minutes at [ratePerHour]). */
fun parsePayments(text: String?, parked: Int, ratePerHour: Double): List<Pay> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add what you paid, like \"14:05, 2 h\" or \"14:05, Rs 100\".")
    if (lines.size > 30) fail("Keep 30 payments or fewer.")
    return lines.mapIndexed { i, line ->
        val p = Rows.fields(line, 2)
        if (p.size != 2) fail("Payment ${i + 1}: write time, amount, like \"14:05, 2 h\", \"14:05, 45 min\" or \"14:05, Rs 100\".")
        val at = after(parked, parseTime(p[0], "the time of payment ${i + 1}"))
        if (at - parked > 16 * 60) fail("Payment ${i + 1} at ${p[0]} would be ${span(at - parked)} after you parked. If you paid when you parked, use the same time; a time before parking is read as the next day.")
        val a = p[1].lowercase().replace(" ", "")
        when {
            a.startsWith("rs") -> {
                if (ratePerHour <= 0) fail("Enter the meter rate per hour to turn rupees into time.")
                val rs = Num.parse(a.removePrefix("rs").removePrefix("."), "Rupees in payment ${i + 1}", positive = true, max = 100000.0)
                Pay(at, (rs / ratePerHour * 60).roundToInt(), rs)
            }
            a.endsWith("min") || a.endsWith("m") -> Num.parseInt(a.removeSuffix("min").removeSuffix("m"), "Minutes in payment ${i + 1}", min = 1, max = 1440)
                .let { Pay(at, it, it * ratePerHour / 60) }
            a.endsWith("h") || a.endsWith("hr") || a.endsWith("hrs") -> Num.parse(a.removeSuffix("hrs").removeSuffix("hr").removeSuffix("h"), "Hours in payment ${i + 1}", positive = true, max = 24.0)
                .let { Pay(at, (it * 60).roundToInt(), it * ratePerHour) }
            else -> fail("Payment ${i + 1}: say \"h\", \"min\" or \"Rs\", like 2 h, 45 min or Rs 100.")
        }
    }.sortedBy { it.at }
}

data class Step(val pay: Pay, val from: Int, val until: Int)

/** Each payment adds time from the current expiry, or from the moment you pay if the meter had already run out. */
fun timeline(parked: Int, pays: List<Pay>): List<Step> {
    var until = parked
    return pays.map { p ->
        val from = maxOf(until, p.at)
        until = from + p.minutes
        Step(p, from, until)
    }
}

private val GROUPED = Regex("""^-?\d{1,3}((,\d{3})+|(,\d{2})*,\d{3})(\.\d+)?$""")

/** Like Num.parse, but "1,5" is refused instead of being read as 15; 1,500 and 24,00,000 are fine. */
fun num(s: String?, label: String, min: Double? = null, max: Double? = null): Double {
    val t = s.orEmpty().trim()
    if (t.contains(",") && !GROUPED.matches(t)) fail("$label: \"$t\" is not a number. Use a dot for decimals, like 1.5.")
    return Num.parse(t, label, min = min, max = max)
}

private fun rs(x: Double) = "Rs " + Num.fmt(x, 0)

fun buildSpec() = AppSpec(
    title = "Parking Timer",
    tagline = "Meter expiry reminder",
    fields = listOf(
        Field("parked", "Parked at", FieldType.TEXT, "14:05"),
        Field("payments", "Paid: time, amount (h, min or Rs)", FieldType.MULTILINE, "14:05, 1 h\n15:00, Rs 50", help = "One line per ticket or top-up."),
        Field("rate", "Meter rate (Rs per hour)", default = "50"),
        Field("maxStay", "Longest stay allowed (hours, 0 = no limit)", default = "3"),
        Field("freeAfter", "Meter free after (optional)", FieldType.TEXT, "", help = "Like 22:00, if parking is free in the evening."),
        Field("walk", "Minutes to walk back to the car", default = "10"),
        Field("now", "Time now", FieldType.TEXT, "15:20"),
        Field("leave", "I plan to leave at (optional)", FieldType.TEXT, "", help = "Shows how much more to pay."),
    ),
) { v ->
    val parked = parseTime(v["parked"], "the parking time")
    val rate = num(v["rate"]?.ifBlank { "0" }, "Meter rate", min = 0.0, max = 10000.0)
    val maxStay = num(v["maxStay"]?.ifBlank { "0" }, "Longest stay", min = 0.0, max = 24.0)
    val walk = Num.parseInt(v["walk"]?.ifBlank { "0" }, "Walking minutes", min = 0, max = 120)
    val now = after(parked, parseTime(v["now"], "the time now"))
    if (now - parked > 20 * 60) fail("The time now is ${span(now - parked)} after parking. If it is earlier than the parking time, check both times.")
    val freeAfter = v["freeAfter"].orEmpty().trim().takeIf { it.isNotEmpty() }?.let { after(parked, parseTime(it, "the free-after time")) }
    val leave = v["leave"].orEmpty().trim().takeIf { it.isNotEmpty() }?.let { after(parked, parseTime(it, "the time you plan to leave")) }
    val steps = timeline(parked, parsePayments(v["payments"], parked, rate))
    val expiry = steps.last().until
    // A longest-stay rule only matters while the meter is being enforced.
    val limit = if (maxStay > 0) (parked + (maxStay * 60).roundToInt()).takeIf { freeAfter == null || it < freeAfter } else null
    // The time that matters is the earliest of: paid expiry, the end of the longest stay. Paid time past the free hour does not matter.
    val covered = freeAfter != null && expiry >= freeAfter
    val mustLeave = listOfNotNull(if (covered) null else expiry, limit).minOrNull()
    val gaps = steps.mapIndexedNotNull { i, st -> val prevEnd = if (i == 0) parked else steps[i - 1].until; if (st.pay.at > prevEnd) "${clock(prevEnd)} to ${clock(st.pay.at)}" else null }
    val status = when {
        mustLeave == null -> "Covered: the meter is free from ${clock(freeAfter!!)}"
        now <= mustLeave -> "${span(mustLeave - now)} left, until ${clock(mustLeave)}"
        else -> "Over by ${span(now - mustLeave)} since ${clock(mustLeave)}: move the car or pay now"
    }
    val topUp = leave?.let { l ->
        when {
            l <= expiry || (freeAfter != null && freeAfter <= expiry) -> "Nothing more: you are paid until ${clock(expiry)}"
            limit != null && l > limit -> "You may stay only until ${clock(limit)} (longest stay ${Num.fmtSmart(maxStay)} h)"
            else -> {
                val need = (if (freeAfter != null) minOf(l, freeAfter) else l) - maxOf(expiry, now)
                if (need <= 0) "Nothing more: the meter is free from ${clock(freeAfter!!)}"
                else "${span(need)} more, about ${rs(ceil(need * rate / 60))}" + if (now > expiry) " (the meter has already run out)" else ""
            }
        }
    }
    Output(
        items = listOfNotNull(
            "Paid until" to clock(expiry) + if (covered) " (free after ${clock(freeAfter!!)})" else "",
            "Status now" to status,
            "Set your phone alarm for" to (mustLeave?.let { clock(it - walk) + if (walk > 0) " ($walk min to walk back)" else "" } ?: "No alarm needed"),
            "Longest stay ends" to (limit?.let { clock(it) + if (expiry > it) ": paid time after this cannot be used" else "" } ?: if (maxStay > 0) "Not enforced after ${clock(freeAfter!!)}" else "No limit"),
            "Total paid" to rs(steps.sumOf { it.pay.rupees }) + " for ${span(steps.sumOf { it.pay.minutes })}",
            topUp?.let { "To stay until ${clock(leave!!)}" to it },
            if (gaps.isNotEmpty()) "Unpaid gap" to gaps.joinToString(", ") else null,
        ),
        columns = listOf("Paid at", "Added", "Rs", "Runs until"),
        rows = steps.map { listOf(clock(it.pay.at), span(it.pay.minutes), Num.fmt(it.pay.rupees, 0), clock(it.until)) },
        note = "This app cannot ring an alarm or run a countdown: set your phone's alarm (or timer) for the time above. " +
            "A payment made after the meter ran out starts from the moment you pay. Times earlier than the parking time are read as after midnight.",
    )
}
