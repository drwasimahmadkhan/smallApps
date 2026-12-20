package com.smallapps.qiblafinder

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.util.Locale
import kotlin.math.abs
import kotlin.math.asin
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.floor
import kotlin.math.sin
import kotlin.math.sqrt
import kotlin.math.tan

/** The Kaaba, Makkah (21.4225 N, 39.8262 E). */
const val KAABA_LAT = 21.4225
const val KAABA_LNG = 39.8262

private fun dsin(d: Double) = sin(Math.toRadians(d))
private fun dcos(d: Double) = cos(Math.toRadians(d))
private fun fixAngle(a: Double) = a - 360.0 * floor(a / 360.0)
private fun fixHour(a: Double) = a - 24.0 * floor(a / 24.0)

/** Great-circle direction from a place to the Kaaba, in degrees clockwise from true north. */
fun qibla(lat: Double, lng: Double): Double {
    val dl = Math.toRadians(KAABA_LNG - lng)
    val y = sin(dl)
    val x = dcos(lat) * tan(Math.toRadians(KAABA_LAT)) - dsin(lat) * cos(dl)
    if (abs(x) < 1e-12 && abs(y) < 1e-12) fail("You are at the Kaaba: every direction faces it.")
    return fixAngle(Math.toDegrees(atan2(y, x)))
}

/** Great-circle distance to the Kaaba in km (haversine, mean Earth radius 6,371 km). */
fun distanceKm(lat: Double, lng: Double): Double {
    val dp = Math.toRadians(KAABA_LAT - lat); val dl = Math.toRadians(KAABA_LNG - lng)
    val h = sin(dp / 2) * sin(dp / 2) + dcos(lat) * dcos(KAABA_LAT) * sin(dl / 2) * sin(dl / 2)
    return 2 * 6371.0088 * asin(sqrt(minOf(1.0, h)))
}

/** "2.3° south of west": the angle from the nearest of north, east, south and west. */
fun describe(bearing: Double): String {
    val names = listOf("north", "east", "south", "west")
    val k = Math.floorMod(Math.round(bearing / 90).toInt(), 4)
    val off = ((bearing - k * 90 + 540) % 360) - 180 // + is clockwise from that point
    if (abs(off) < 0.05) return "due ${names[k]}"
    val side = names[Math.floorMod(k + if (off > 0) 1 else -1, 4)]
    return "${Num.fmt(abs(off), 1)}° ${side} of ${names[k]}"
}

fun julianUt(d: LocalDate, hourUt: Double): Double {
    var y = d.year; var m = d.monthValue
    if (m <= 2) { y -= 1; m += 12 }
    val a = floor(y / 100.0); val b = 2 - a + floor(a / 4)
    return floor(365.25 * (y + 4716)) + floor(30.6001 * (m + 1)) + d.dayOfMonth + b - 1524.5 + hourUt / 24
}

/** The sun's declination (degrees) and equation of time (hours), praytimes.org / US Naval Observatory approximation. */
fun sunPosition(jd: Double): Pair<Double, Double> {
    val d = jd - 2451545.0
    val g = fixAngle(357.529 + 0.98560028 * d)
    val q = fixAngle(280.459 + 0.98564736 * d)
    val l = fixAngle(q + 1.915 * dsin(g) + 0.020 * dsin(2 * g))
    val e = 23.439 - 0.00000036 * d
    val ra = fixHour(Math.toDegrees(atan2(dcos(e) * dsin(l), dcos(l))) / 15.0)
    var eqt = q / 15.0 - ra
    if (eqt > 12) eqt -= 24 else if (eqt < -12) eqt += 24
    return Math.toDegrees(asin(dsin(e) * dsin(l))) to eqt
}

/** The sun's azimuth (from true north) and altitude, both in degrees, at local clock hour [h] in zone [tz]. */
fun sunAzAlt(lat: Double, lng: Double, tz: Double, date: LocalDate, h: Double): Pair<Double, Double> {
    val ut = h - tz
    val (decl, eqt) = sunPosition(julianUt(date, ut))
    val ha = (ut + lng / 15 + eqt - 12) * 15
    val alt = Math.toDegrees(asin(dsin(lat) * dsin(decl) + dcos(lat) * dcos(decl) * dcos(ha)))
    val az = fixAngle(Math.toDegrees(atan2(dsin(ha), dcos(ha) * dsin(lat) - tan(Math.toRadians(decl)) * dcos(lat))) + 180)
    return az to alt
}

/** Local clock hours on [date] when the sun stands in direction [target] at least 5° above the horizon, minute by minute. */
fun sunInDirection(lat: Double, lng: Double, tz: Double, date: LocalDate, target: Double): List<Pair<Double, Double>> {
    val out = ArrayList<Pair<Double, Double>>()
    var prev: Pair<Double, Double>? = null
    for (i in 0..1440) {
        val h = i / 60.0
        val (az, alt) = sunAzAlt(lat, lng, tz, date, h)
        val diff = ((az - target + 540) % 360) - 180
        val p = prev
        if (p != null && alt >= 5 && p.second >= 5 && p.first * diff <= 0 && abs(p.first - diff) < 30 && p.first != 0.0) {
            val frac = p.first / (p.first - diff) // where the difference reached 0 between the two minutes
            out += (h - 1 / 60.0 + frac / 60) to alt
        }
        prev = diff to alt
    }
    return out
}

/** The day (in [month]) and time in UTC hours when the sun stands closest to straight over the Kaaba at Makkah's noon. */
fun sunOverKaaba(year: Int, month: Int): Pair<LocalDate, Double> {
    var best: Triple<LocalDate, Double, Double>? = null
    for (day in 1..LocalDate.of(year, month, 1).lengthOfMonth()) {
        val d = LocalDate.of(year, month, day)
        var noon = 12 - KAABA_LNG / 15
        repeat(3) { noon = 12 - KAABA_LNG / 15 - sunPosition(julianUt(d, noon)).second }
        val gap = abs(sunPosition(julianUt(d, noon)).first - KAABA_LAT)
        if (best == null || gap < best.second) best = Triple(d, gap, noon)
    }
    return best!!.first to best.third
}

fun clock(h: Double, h24: Boolean): String {
    val m = Math.floorMod(floor(h * 60 + 0.5).toInt(), 1440)
    return if (h24) String.format(Locale.US, "%02d:%02d", m / 60, m % 60)
    else String.format(Locale.US, "%d:%02d %s", (m / 60 + 11) % 12 + 1, m % 60, if (m < 720) "am" else "pm")
}

data class City(val name: String, val lat: Double, val lng: Double, val tz: Double)

val CITIES = listOf(
    City("Karachi", 24.860, 67.010, 5.0), City("Lahore", 31.550, 74.343, 5.0), City("Islamabad", 33.693, 73.064, 5.0),
    City("Rawalpindi", 33.600, 73.033, 5.0), City("Faisalabad", 31.418, 73.079, 5.0), City("Multan", 30.183, 71.467, 5.0),
    City("Peshawar", 34.017, 71.583, 5.0), City("Quetta", 30.183, 67.000, 5.0), City("Hyderabad", 25.367, 68.367, 5.0),
    City("Sialkot", 32.500, 74.533, 5.0), City("Gujranwala", 32.150, 74.183, 5.0), City("Dubai", 25.2048, 55.2708, 4.0),
)
const val OTHER = "Other place (enter below)"

fun parseCoords(s: String?): Pair<Double, Double> {
    val p = s.orEmpty().trim().split(",").map { it.trim() }
    if (p.size != 2 || p.any { it.isEmpty() }) fail("For another place, write latitude, longitude like 33.69, 73.06 (copy them from your maps app).")
    return Num.parse(p[0], "Latitude", min = -89.0, max = 89.0) to Num.parse(p[1], "Longitude", min = -180.0, max = 180.0)
}

private val GROUPED = Regex("""^-?\d{1,3}((,\d{3})+|(,\d{2})*,\d{3})(\.\d+)?$""")

/** Like Num.parse, but "1,5" is refused instead of being read as 15; 1,500 and 24,00,000 are fine. */
fun num(s: String?, label: String, min: Double? = null, max: Double? = null): Double {
    val t = s.orEmpty().trim()
    if (t.contains(",") && !GROUPED.matches(t)) fail("$label: \"$t\" is not a number. Use a dot for decimals, like 1.5.")
    return Num.parse(t, label, min = min, max = max)
}

fun buildSpec() = AppSpec(
    title = "Qibla Finder",
    tagline = "Direction of Qibla with compass",
    fields = listOf(
        Field("city", "City", FieldType.SELECT, "Lahore", options = CITIES.map { it.name } + OTHER),
        Field("coords", "Other place: latitude, longitude", FieldType.TEXT, "", help = "Only used with \"Other place\". Copy the numbers from your maps app, like 33.69, 73.06."),
        Field("tz", "Other place: hours ahead of UTC", default = "5", help = "Pakistan is 5. Used for the sun times."),
        Field("decl", "Magnetic declination (degrees, east is +)", default = "0",
            help = "A compass points to magnetic north. Find your city's declination on a geomagnetic calculator (NOAA or BGS); in Pakistan it is a few degrees east."),
        Field("date", "Date for the sun method", FieldType.DATE, Dates.today()),
        Field("h24", "24-hour clock", FieldType.CHECK, "false"),
    ),
) { v ->
    val cityName = v["city"].orEmpty()
    val (lat, lng, tz) = if (cityName == OTHER) {
        val c = parseCoords(v["coords"])
        val z = Num.parse(v["tz"], "Hours ahead of UTC", min = -12.0, max = 14.0)
        if (Math.round(z * 4).toDouble() != z * 4) fail("Hours ahead of UTC must be whole, half or quarter hours, like 5 or 5.5.")
        if (abs(z - c.second / 15) > 3.5) fail("${Num.fmtSmart(z)} hours from UTC does not fit longitude ${Num.fmtSmart(c.second, 2)}. Check the time zone.")
        Triple(c.first, c.second, z)
    } else CITIES.firstOrNull { it.name == cityName }?.let { Triple(it.lat, it.lng, it.tz) } ?: fail("Pick a city.")
    val decl = num(v["decl"]?.ifBlank { "0" }, "Magnetic declination", min = -30.0, max = 30.0)
    val date = Dates.parse(v["date"], "Date")
    if (date.year !in 1900..2200) fail("Use a date between 1900 and 2200.")
    val h24 = v["h24"] == "true"
    val q = qibla(lat, lng)
    val compass = fixAngle(q - decl)
    fun sunText(d: LocalDate, dir: Double) = sunInDirection(lat, lng, tz, d, dir).joinToString(" and ") {
        clock(it.first, h24) + if (it.second > 70) " (sun very high)" else ""
    }.ifEmpty { "—" }
    val face = sunText(date, q); val back = sunText(date, fixAngle(q + 180))
    val over = listOf(5, 7).map { m -> sunOverKaaba(date.year, m) }.joinToString(" and ") { (d, ut) ->
        "${d.dayOfMonth} ${if (d.monthValue == 5) "May" else "July"} at ${clock(ut + tz, h24)}"
    }
    Output(
        items = listOf(
            "Qibla direction" to "${Num.fmt(q, 1)}° from true north (${describe(q)})",
            "Your compass should read" to "${Num.fmt(compass, 1)}°" + if (decl == 0.0) " (no declination set: add yours for accuracy)" else "",
            "Distance to the Kaaba" to "${Num.fmt(distanceKm(lat, lng), 0)} km",
            "Face the sun at" to if (face == "—") "Not on this date: the sun does not stand in the Qibla direction" else face,
            "Your shadow points to Qibla at" to if (back == "—") "Not on this date" else back,
            "Sun straight over the Kaaba in ${date.year}" to "$over your time: then every shadow in daylight points away from the Qibla",
        ),
        columns = listOf("Date", "Sun in the Qibla direction", "Shadow points to Qibla"),
        rows = (0L until 14L).map { i -> val d = date.plusDays(i); listOf(d.toString(), sunText(d, q), sunText(d, fixAngle(q + 180))) },
        note = "Direction is the great-circle (shortest) route to the Kaaba, as used by Islamic authorities. This app cannot read your phone's compass sensor: " +
            "open any compass app, keep the phone flat and away from metal, and turn until it reads the number above. " +
            "The sun method needs no compass: at the listed time, face the sun (or follow your shadow). Times are when the sun is at least 5° above the horizon.",
    )
}
