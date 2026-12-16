package com.smallapps.prayertimes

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
import kotlin.math.acos
import kotlin.math.asin
import kotlin.math.atan
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.floor
import kotlin.math.sin
import kotlin.math.tan

// Astronomy as published by praytimes.org (Hamid Zarrabi-Zadeh), the formulas most prayer timetables use.
private fun dsin(d: Double) = sin(Math.toRadians(d))
private fun dcos(d: Double) = cos(Math.toRadians(d))
private fun dtan(d: Double) = tan(Math.toRadians(d))
private fun fixAngle(a: Double) = a - 360.0 * floor(a / 360.0)
private fun fixHour(a: Double) = a - 24.0 * floor(a / 24.0)

fun julian(d: LocalDate): Double {
    var y = d.year; var m = d.monthValue
    if (m <= 2) { y -= 1; m += 12 }
    val a = floor(y / 100.0); val b = 2 - a + floor(a / 4)
    return floor(365.25 * (y + 4716)) + floor(30.6001 * (m + 1)) + d.dayOfMonth + b - 1524.5
}

/** The sun's declination (degrees) and the equation of time (hours) on Julian day [jd]. */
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

/** A calculation method: Fajr and Isha twilight angles, or Isha a fixed number of minutes after Maghrib. */
data class Method(val name: String, val fajr: Double, val isha: Double, val ishaMinutes: Int = 0, val maghribAngle: Double = 0.0)

val METHODS = listOf(
    Method("University of Islamic Sciences, Karachi (18°, 18°)", 18.0, 18.0),
    Method("Muslim World League (18°, 17°)", 18.0, 17.0),
    Method("Umm al-Qura, Makkah (18.5°, Isha 90 min)", 18.5, 0.0, ishaMinutes = 90),
    Method("Egyptian General Authority (19.5°, 17.5°)", 19.5, 17.5),
    Method("ISNA, North America (15°, 15°)", 15.0, 15.0),
    Method("Shia Ithna Ashari, Leva Institute Qum (16°, 14°, Maghrib 4°)", 16.0, 14.0, maghribAngle = 4.0),
)

data class City(val name: String, val lat: Double, val lng: Double, val tz: Double)

val CITIES = listOf(
    City("Karachi", 24.860, 67.010, 5.0), City("Lahore", 31.550, 74.343, 5.0), City("Islamabad", 33.693, 73.064, 5.0),
    City("Rawalpindi", 33.600, 73.033, 5.0), City("Faisalabad", 31.418, 73.079, 5.0), City("Multan", 30.183, 71.467, 5.0),
    City("Peshawar", 34.017, 71.583, 5.0), City("Quetta", 30.183, 67.000, 5.0), City("Hyderabad", 25.367, 68.367, 5.0),
    City("Sialkot", 32.500, 74.533, 5.0), City("Gujranwala", 32.150, 74.183, 5.0),
    City("Makkah", 21.4225, 39.8262, 3.0), City("Madinah", 24.4672, 39.6111, 3.0), City("Riyadh", 24.7136, 46.6753, 3.0), City("Dubai", 25.2048, 55.2708, 4.0),
)
const val OTHER = "Other place (enter below)"

val NAMES = listOf("Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha")

/** Six times in local clock hours (Fajr, Sunrise, Dhuhr, Asr, Maghrib, Isha) and whether a high-latitude rule was needed. */
data class Day(val date: LocalDate, val t: List<Double>, val estimated: Boolean)

/**
 * Prayer times for [date] at [lat]/[lng] in a zone [tz] hours from UTC. [asrShadow] is 1 (Shafi'i, Maliki, Hanbali) or 2 (Hanafi).
 * Each event is computed three times, feeding the last result back, so the sun's position is taken at the event itself.
 */
fun prayerTimes(lat: Double, lng: Double, tz: Double, date: LocalDate, m: Method, asrShadow: Int): Day {
    val jd = julian(date) - lng / (15 * 24.0)
    fun midDay(t: Double) = fixHour(12 - sunPosition(jd + t / 24).second)
    fun angleTime(angle: Double, t: Double, before: Boolean): Double {
        val decl = sunPosition(jd + t / 24).first
        val c = (-dsin(angle) - dsin(decl) * dsin(lat)) / (dcos(decl) * dcos(lat))
        if (c < -1 || c > 1) return Double.NaN
        val h = Math.toDegrees(acos(c)) / 15
        return midDay(t) + if (before) -h else h
    }
    fun asr(t: Double): Double {
        val decl = sunPosition(jd + t / 24).first
        return angleTime(-Math.toDegrees(atan(1 / (asrShadow + dtan(abs(lat - decl))))), t, false)
    }
    val rise = 0.833 // refraction plus the sun's radius
    var t = listOf(5.0, 6.0, 12.0, 13.0, 18.0, 18.0, 18.0)
    repeat(3) {
        fun g(i: Int) = if (t[i].isNaN()) listOf(5.0, 6.0, 12.0, 13.0, 18.0, 18.0, 18.0)[i] else t[i]
        t = listOf(angleTime(m.fajr, g(0), true), angleTime(rise, g(1), true), midDay(g(2)), asr(g(3)), angleTime(rise, g(4), false),
            if (m.maghribAngle > 0) angleTime(m.maghribAngle, g(5), false) else angleTime(rise, g(5), false),
            if (m.ishaMinutes > 0) 18.0 else angleTime(m.isha, g(6), false))
    }
    val shift = tz - lng / 15
    val sunrise = t[1] + shift; val sunset = t[4] + shift
    if (sunrise.isNaN() || sunset.isNaN()) fail("On ${date} the sun does not rise or set at latitude ${Num.fmtSmart(lat, 2)}. Prayer times need a normal day and night.")
    // High-latitude rule (angle-based, as praytimes.org): twilight lasts at most angle/60 of the night.
    val night = 24 - (sunset - sunrise)
    var est = false
    fun capBefore(x: Double, angle: Double): Double { val p = angle / 60 * night; return if (x.isNaN() || sunrise - x > p) { est = true; sunrise - p } else x }
    fun capAfter(x: Double, angle: Double): Double { val p = angle / 60 * night; return if (x.isNaN() || x - sunset > p) { est = true; sunset + p } else x }
    val fajr = capBefore(t[0] + shift, m.fajr)
    val maghrib = if (m.maghribAngle > 0) capAfter(t[5] + shift, m.maghribAngle) else sunset
    val isha = if (m.ishaMinutes > 0) maghrib + m.ishaMinutes / 60.0 else capAfter(t[6] + shift, m.isha)
    return Day(date, listOf(fajr, sunrise, t[2] + shift, t[3] + shift, maghrib, isha), est)
}

/** Rounded to the nearest minute, as minutes after local midnight (0..1439). */
fun minutes(h: Double): Int = Math.floorMod(floor(h * 60 + 0.5).toInt(), 1440)

fun clock(h: Double, h24: Boolean): String {
    val m = minutes(h)
    return if (h24) String.format(Locale.US, "%02d:%02d", m / 60, m % 60)
    else String.format(Locale.US, "%d:%02d %s", (m / 60 + 11) % 12 + 1, m % 60, if (m < 720) "am" else "pm")
}

/** "14:20", "2:20 pm" or "12:05 am" to minutes after midnight. */
fun parseTime(s: String, label: String): Int {
    val m = Regex("""^(\d{1,2})[:.](\d{2})\s*([ap])\.?m?\.?$|^(\d{1,2})[:.](\d{2})$""", RegexOption.IGNORE_CASE).matchEntire(s.trim())
        ?: fail("Write $label like 14:20 or 2:20 pm.")
    val g = m.groupValues
    var h = (g[1].ifEmpty { g[4] }).toInt(); val min = (g[2].ifEmpty { g[5] }).toInt()
    if (min > 59) fail("$label: minutes must be 00 to 59.")
    if (g[3].isEmpty()) { if (h > 23) fail("$label: hours must be 0 to 23 (or add am/pm).") }
    else { if (h !in 1..12) fail("$label: with am/pm the hour must be 1 to 12."); h = h % 12 + if (g[3].equals("p", true)) 12 else 0 }
    return h * 60 + min
}

/** "33.69, 73.06" (as copied from a maps app) to latitude and longitude. */
fun parseCoords(s: String?): Pair<Double, Double> {
    val p = s.orEmpty().trim().split(",").map { it.trim() }
    if (p.size != 2 || p.any { it.isEmpty() }) fail("For another place, write latitude, longitude like 33.69, 73.06 (copy them from your maps app).")
    val lat = Num.parse(p[0], "Latitude", min = -65.0, max = 65.0)
    return lat to Num.parse(p[1], "Longitude", min = -180.0, max = 180.0)
}

private fun span(min: Int) = if (min < 60) "$min min" else "${min / 60} h ${min % 60} min"

fun buildSpec() = AppSpec(
    title = "Prayer Times",
    tagline = "Accurate prayer times by location",
    fields = listOf(
        Field("city", "City", FieldType.SELECT, "Lahore", options = CITIES.map { it.name } + OTHER),
        Field("coords", "Other place: latitude, longitude", FieldType.TEXT, "", help = "Only used with \"Other place\". Copy the numbers from your maps app, like 33.69, 73.06."),
        Field("tz", "Other place: hours ahead of UTC", default = "5", help = "Pakistan is 5. Add 1 in summer where clocks change."),
        Field("date", "Date", FieldType.DATE, Dates.today()),
        Field("method", "Calculation method", FieldType.SELECT, METHODS[0].name, options = METHODS.map { it.name }),
        Field("asr", "Asr", FieldType.SELECT, "Hanafi (shadow twice the length)", options = listOf("Hanafi (shadow twice the length)", "Shafi'i, Maliki, Hanbali (shadow equal)")),
        Field("now", "Time now (optional, for the next prayer)", FieldType.TEXT, "", help = "Like 14:20 or 2:20 pm."),
        Field("days", "Days to show in the table", default = "7"),
        Field("h24", "24-hour clock", FieldType.CHECK, "false"),
    ),
) { v ->
    val cityName = v["city"].orEmpty()
    val (lat, lng, tz) = if (cityName == OTHER) {
        val c = parseCoords(v["coords"])
        val z = Num.parse(v["tz"], "Hours ahead of UTC", min = -12.0, max = 14.0)
        if (Math.round(z * 4).toDouble() != z * 4) fail("Hours ahead of UTC must be whole, half or quarter hours, like 5 or 5.5.")
        Triple(c.first, c.second, z)
    } else CITIES.firstOrNull { it.name == cityName }?.let { Triple(it.lat, it.lng, it.tz) } ?: fail("Pick a city.")
    // The clock zone should be within about 3 hours of the sun's time at that longitude.
    if (abs(tz - lng / 15) > 3.5) fail("${Num.fmtSmart(tz)} hours from UTC does not fit longitude ${Num.fmtSmart(lng, 2)}. Check the time zone.")
    val date = Dates.parse(v["date"], "Date")
    if (date.year !in 1900..2200) fail("Use a date between 1900 and 2200.")
    val method = METHODS.firstOrNull { it.name == v["method"] } ?: fail("Pick a calculation method.")
    val shadow = if (v["asr"].orEmpty().startsWith("Hanafi")) 2 else 1
    val days = Num.parseInt(v["days"], "Days to show", min = 1, max = 31)
    val h24 = v["h24"] == "true"
    val today = prayerTimes(lat, lng, tz, date, method, shadow)
    val items = NAMES.indices.map { i -> NAMES[i] to clock(today.t[i], h24) }.toMutableList()
    val nowText = v["now"].orEmpty().trim()
    if (nowText.isNotEmpty()) {
        val now = parseTime(nowText, "the time now")
        val prayers = listOf(0, 2, 3, 4, 5).map { NAMES[it] to minutes(today.t[it]) }
        val next = prayers.firstOrNull { it.second > now }
        items += "Next prayer" to if (next != null) "${next.first} at ${clock(next.second / 60.0, h24)}, in ${span(next.second - now)}"
        else prayerTimes(lat, lng, tz, date.plusDays(1), method, shadow).let { "Fajr tomorrow at ${clock(it.t[0], h24)}, in ${span(1440 - now + minutes(it.t[0]))}" }
    }
    items += "Fasting day (Fajr to Maghrib)" to span(minutes(today.t[4]) - minutes(today.t[0]))
    val table = (0 until days).map { prayerTimes(lat, lng, tz, date.plusDays(it.toLong()), method, shadow) }
    Output(
        items = items,
        columns = listOf("Date") + NAMES,
        rows = table.map { d -> listOf(d.date.toString()) + d.t.map { clock(it, h24) } },
        note = String.format(Locale.US, "Computed for %.3f, %.3f at UTC%+.2f with the %s method and %s Asr. ", lat, lng, tz, method.name.substringBefore(" ("), if (shadow == 2) "Hanafi" else "standard") +
            "Dhuhr is shown at solar noon (zawal); many mosques begin it a few minutes later, and local timetables may add a few minutes of caution. " +
            (if (table.any { it.estimated }) "Some Fajr or Isha times use the high-latitude rule because twilight does not end that night. " else "") +
            "Check against your local mosque's timetable.",
    )
}
