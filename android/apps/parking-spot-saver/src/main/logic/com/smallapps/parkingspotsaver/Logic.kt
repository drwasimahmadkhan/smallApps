package com.smallapps.parkingspotsaver

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalTime
import java.util.Locale
import kotlin.math.asin
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.roundToInt
import kotlin.math.sin
import kotlin.math.sqrt

private val GROUPED = Regex("""^-?\d{1,3}((,\d{3})+|(,\d{2})*,\d{3})(\.\d+)?$""")

/** A number that may use thousands commas; "1,5" is refused instead of being read as 15. */
fun num(s: String?, label: String, max: Double): Double {
    val t = s.orEmpty().trim()
    if (t.contains(",") && !GROUPED.matches(t)) fail("$label: \"$t\" is not a number. Use a dot for decimals, like 1.5.")
    return Num.parse(t, label, min = 0.0, max = max)
}

/** "14:20", "2:20 pm" or "12:05 am" to minutes after midnight. */
fun parseTime(s: String?, label: String): Int {
    val m = Regex("""^(\d{1,2})[:.](\d{2})\s*([ap]\.?m\.?)?$""", RegexOption.IGNORE_CASE).matchEntire(s.orEmpty().trim())
        ?: fail("Write $label like 14:20 or 2:20 pm.")
    var h = m.groupValues[1].toInt(); val min = m.groupValues[2].toInt()
    val ampm = m.groupValues[3].lowercase().replace(".", "")
    if (min > 59) fail("$label: minutes must be 00 to 59.")
    if (ampm.isEmpty()) { if (h > 23) fail("$label: hours must be 0 to 23 (or add am/pm).") }
    else { if (h !in 1..12) fail("$label: with am/pm the hour must be 1 to 12."); h = h % 12 + if (ampm == "pm") 12 else 0 }
    return h * 60 + min
}

fun clock(minutes: Int): String {
    val m = ((minutes % 1440) + 1440) % 1440
    return String.format(Locale.US, "%02d:%02d", m / 60, m % 60) + if (minutes >= 1440) " (next day)" else ""
}

fun span(min: Int): String = when {
    min < 60 -> "$min min"
    min % 60 == 0 -> "${min / 60} h"
    else -> "${min / 60} h ${String.format(Locale.US, "%02d", min % 60)} min"
}

/** "31.4697, 74.2728" (as copied from a maps app) to latitude and longitude; null when left empty. */
fun parseCoords(s: String?, label: String): Pair<Double, Double>? {
    val t = s.orEmpty().trim()
    if (t.isEmpty()) return null
    val p = t.split(",").map { it.trim() }
    if (p.size != 2) fail("$label: write latitude, longitude, like 31.4697, 74.2728.")
    return Num.parse(p[0], "$label latitude", min = -90.0, max = 90.0) to Num.parse(p[1], "$label longitude", min = -180.0, max = 180.0)
}

/** Great-circle distance in metres (haversine, mean Earth radius 6,371 km) and the compass bearing from [a] to [b]. */
fun distanceAndBearing(a: Pair<Double, Double>, b: Pair<Double, Double>): Pair<Double, Double> {
    val r = 6_371_008.8
    val p1 = Math.toRadians(a.first); val p2 = Math.toRadians(b.first)
    val dp = p2 - p1; val dl = Math.toRadians(b.second - a.second)
    val h = sin(dp / 2) * sin(dp / 2) + cos(p1) * cos(p2) * sin(dl / 2) * sin(dl / 2)
    val d = 2 * r * asin(sqrt(minOf(1.0, h)))
    val y = sin(dl) * cos(p2); val x = cos(p1) * sin(p2) - sin(p1) * cos(p2) * cos(dl)
    return d to (Math.toDegrees(atan2(y, x)) + 360) % 360
}

private val POINTS = listOf("north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west")
fun compass(deg: Double) = POINTS[((deg + 22.5) / 45).toInt() % 8]

/** Pay-on-exit fee: the first hour (or part of it), then each started hour, up to the daily cap (0 = no cap). */
fun fee(minutes: Int, first: Double, extra: Double, cap: Double): Double {
    val hours = maxOf(1, (minutes + 59) / 60)
    val f = first + (hours - 1) * extra
    return if (cap > 0) minOf(f, cap) else f
}

private fun rs(x: Double) = "Rs " + Num.fmt(x, 0)

fun buildSpec() = AppSpec(
    title = "Parking Spot Saver",
    tagline = "Save where you parked",
    fields = listOf(
        Field("place", "Where is the car?", FieldType.MULTILINE, "Packages Mall, basement 2, pillar C-14, near the lift. White Corolla LEB-1234",
            help = "Level, row or pillar, gate, a shop nearby: whatever will help you find it."),
        Field("parked", "Parked at", FieldType.TEXT, "14:20", help = "Change to the time you parked."),
        Field("now", "Time now", FieldType.TEXT, LocalTime.now().let { String.format(Locale.US, "%02d:%02d", it.hour, it.minute) }),
        Field("paid", "Ticket or meter paid for (hours, 0 = no limit)", default = "3"),
        Field("first", "Fee for the first hour (Rs)", default = "50"),
        Field("extra", "Fee for each extra hour (Rs)", default = "30"),
        Field("cap", "Most you pay in a day (Rs, 0 = no cap)", default = "0"),
        Field("car", "Car location: latitude, longitude (optional)", FieldType.TEXT, "31.4697, 74.2728",
            help = "In your maps app, long-press where the car is and copy the numbers."),
        Field("me", "Where I am now: latitude, longitude (optional)", FieldType.TEXT, ""),
    ),
) { v ->
    val place = v["place"].orEmpty().trim()
    if (place.isEmpty()) fail("Write where the car is, like \"Basement 2, pillar C-14\".")
    if (place.length > 1000) fail("Keep the note on where the car is under 1,000 characters.")
    val parked = parseTime(v["parked"], "the time you parked")
    var now = parseTime(v["now"], "the time now")
    if (now < parked) now += 1440 // parked before midnight
    val stay = now - parked
    val paid = num(v["paid"], "Hours paid for", 24.0)
    val first = num(v["first"], "First-hour fee", 100000.0)
    val extra = num(v["extra"], "Extra-hour fee", 100000.0)
    val cap = num(v["cap"], "Daily cap", 1000000.0)
    val car = parseCoords(v["car"], "Car location")
    val me = parseCoords(v["me"], "Where I am")
    if (me != null && car == null) fail("Add the car's location too, to see how far it is.")
    val ends = parked + (paid * 60).roundToInt()
    val walk = if (car != null && me != null) distanceAndBearing(me, car) else null
    val started = maxOf(1, (stay + 59) / 60)
    Output(
        items = listOf(
            "Your car" to place,
            "Parked for" to "${span(stay)} (since ${clock(parked)})",
            "Fee if you leave now" to rs(fee(stay, first, extra, cap)) + if (cap > 0 && fee(stay, first, extra, 0.0) > cap) " (daily cap)" else "",
            "Ticket" to when {
                paid == 0.0 -> "No time limit"
                now <= ends -> "${span(ends - now)} left, until ${clock(ends)}"
                else -> "Ran out ${span(now - ends)} ago, at ${clock(ends)}"
            },
            "Walk back" to when {
                walk == null -> if (car == null) "Add the car's location to see a map link" else "Add where you are to see the distance"
                walk.first < 15 -> "You are at the car"
                else -> "${Num.fmt(Math.round(walk.first / 10) * 10.0, 0)} m to the ${compass(walk.second)}, about ${Math.ceil(walk.first / 83.3).toInt()} min on foot" +
                    if (walk.first > 50_000) ". That is far: check the numbers." else ""
            },
        ),
        text = car?.let { String.format(Locale.US, "Map link to the car:\nhttps://maps.google.com/?q=%.6f,%.6f", it.first, it.second) },
        columns = listOf("Leave by", "Hours", "Fee"),
        rows = (started until minOf(started + 4, 25)).map { k -> listOf(clock(parked + k * 60), "$k", rs(fee(k * 60, first, extra, cap))) },
        note = "Walking time assumes 5 km/h in a straight line. A time now earlier than the parking time is read as after midnight. " +
            "This app cannot use GPS or set alarms: copy the location from your maps app and set your phone's alarm for the ticket.",
    )
}
