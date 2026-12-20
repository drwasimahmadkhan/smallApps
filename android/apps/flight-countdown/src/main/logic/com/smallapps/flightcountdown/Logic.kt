package com.smallapps.flightcountdown

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.Duration
import java.time.LocalDateTime

fun clock(s: String?, label: String): Pair<Int, Int> {
    val m = Regex("""^(\d{1,2}):(\d{2})$""").matchEntire(s?.trim() ?: "") ?: fail("Enter $label as HH:MM (24-hour), for example 21:40.")
    val h = m.groupValues[1].toInt(); val mi = m.groupValues[2].toInt()
    if (h > 23 || mi > 59) fail("$label is not a real time; use 00:00 to 23:59.")
    return h to mi
}

fun span(d: Duration): String {
    val m = d.toMinutes(); val a = kotlin.math.abs(m)
    val s = (if (a >= 1440) "${a / 1440} d " else "") + "${(a % 1440) / 60} h ${a % 60} min"
    return if (m < 0) "$s ago" else s
}

fun buildSpec() = AppSpec(
    title = "Flight Countdown",
    tagline = "Time to departure",
    fields = listOf(
        Field("date", "Departure date", FieldType.DATE, Dates.today()),
        Field("time", "Departure time (HH:MM)", FieldType.TEXT, "21:40"),
        Field("early", "Be at the airport this many hours before", FieldType.SELECT, "3 (international)", listOf("2 (domestic)", "3 (international)", "4 (Hajj, Umrah or busy season)")),
        Field("drive", "Travel time to the airport (minutes)", default = "45"),
        Field("nowDate", "Now: date (blank for now)", FieldType.TEXT, ""),
        Field("nowTime", "Now: time (blank for now)", FieldType.TEXT, ""),
    ),
) { v ->
    val (h, m) = clock(v["time"], "Departure time")
    val dep = Dates.parse(v["date"], "Departure date").atTime(h, m)
    val now = if (v["nowDate"].isNullOrBlank() && v["nowTime"].isNullOrBlank()) LocalDateTime.now().withSecond(0).withNano(0)
    else { val (nh, nm) = clock(v["nowTime"], "Now time"); Dates.parse(v["nowDate"], "Now date").atTime(nh, nm) }
    val early = v["early"].orEmpty().substringBefore(" ").toLongOrNull() ?: 3
    val drive = Num.parseInt(v["drive"], "Travel time", min = 0, max = 24 * 60).toLong()
    val reach = dep.minusHours(early); val leave = reach.minusMinutes(drive)
    val fmt = java.time.format.DateTimeFormatter.ofPattern("EEE d MMM, HH:mm", java.util.Locale.US)
    Output(
        items = listOf("Departure in" to when { dep.isAfter(now) -> span(Duration.between(now, dep)); dep == now -> "Departing now"; else -> "Departed " + span(Duration.between(now, dep)) },
            "Leave home by" to leave.format(fmt),
            "Time until you leave" to when {
                !dep.isAfter(now) -> "—"
                leave.isAfter(now) -> span(Duration.between(now, leave))
                leave == now -> "Leave now"
                else -> "Leave now (" + span(Duration.between(leave, now)) + " late)"
            },
            "Reach airport by" to reach.format(fmt),
            "Online check-in usually opens" to dep.minusHours(24).format(fmt),
            "Counter check-in usually closes" to dep.minusHours(1).format(fmt)),
        note = "Times are local. Check your airline's check-in closing time on the ticket; it can be earlier for some routes.",
    )
}
