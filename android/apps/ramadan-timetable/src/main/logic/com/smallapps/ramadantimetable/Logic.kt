package com.smallapps.ramadantimetable

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.DateTimeException
import java.time.LocalDate
import java.time.chrono.HijrahChronology
import java.time.chrono.HijrahDate
import java.time.temporal.ChronoField
import java.time.temporal.ChronoUnit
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

private fun span(min: Int) = "${min / 60} h ${String.format(Locale.US, "%02d", min % 60)} min"

/** 1 Ramadan of Hijri [year] in Saudi Arabia's Umm al-Qura calendar, moved [later] days for local moon sighting, and that month's length. */
fun ramadanStart(year: Int, later: Int): Pair<LocalDate, Int> {
    if (year !in 1400..1500) fail("Use a Hijri year from 1400 to 1500 (Ramadan 1448 is in February 2027).")
    val h = try { HijrahChronology.INSTANCE.date(year, 9, 1) } catch (e: DateTimeException) { fail("That Hijri year is outside the calendar this app knows.") }
    return LocalDate.from(h).plusDays(later.toLong()) to h.lengthOfMonth()
}

/** The Hijri year of the next Ramadan on or after [d] (this year's if Ramadan has not ended yet). */
fun nextRamadanYear(d: LocalDate): Int {
    val h = HijrahDate.from(d)
    return h.get(ChronoField.YEAR) + if (h.get(ChronoField.MONTH_OF_YEAR) > 9) 1 else 0
}

fun ashra(day: Int) = when (day) { in 1..10 -> "Rehmat"; in 11..20 -> "Maghfirat"; else -> "Nijaat" }

private fun defaultYear() = try { nextRamadanYear(LocalDate.now()).toString() } catch (e: Exception) { "1448" }

fun buildSpec() = AppSpec(
    title = "Ramadan Timetable",
    tagline = "Sehri and iftar times",
    fields = listOf(
        Field("city", "City", FieldType.SELECT, "Lahore", options = CITIES.map { it.name } + OTHER),
        Field("coords", "Other place: latitude, longitude", FieldType.TEXT, "", help = "Only used with \"Other place\". Copy the numbers from your maps app, like 33.69, 73.06."),
        Field("tz", "Other place: hours ahead of UTC", default = "5", help = "Pakistan is 5."),
        Field("year", "Ramadan of Hijri year", default = defaultYear(), help = "1448 begins about 8 February 2027."),
        Field("later", "Days after Saudi Arabia's start", default = "0",
            help = "0 follows the Umm al-Qura calendar. Pakistan's Ruet-e-Hilal often starts one day later: enter 1 once the moon is announced."),
        Field("method", "Fajr method", FieldType.SELECT, METHODS[0].name, options = METHODS.map { it.name }),
        Field("sehriCaution", "Stop eating this many minutes before Fajr", default = "0"),
        Field("iftarCaution", "Open the fast this many minutes after sunset", default = "0"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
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
    if (abs(tz - lng / 15) > 3.5) fail("${Num.fmtSmart(tz)} hours from UTC does not fit longitude ${Num.fmtSmart(lng, 2)}. Check the time zone.")
    val year = Num.parseInt(v["year"], "Hijri year", min = 1400, max = 1500)
    val later = Num.parseInt(v["later"], "Days after Saudi Arabia", min = -1, max = 2)
    val method = METHODS.firstOrNull { it.name == v["method"] } ?: fail("Pick a Fajr method.")
    val sc = Num.parseInt(v["sehriCaution"], "Minutes before Fajr", min = 0, max = 30)
    val ic = Num.parseInt(v["iftarCaution"], "Minutes after sunset", min = 0, max = 15)
    val today = Dates.parse(v["today"], "Today")
    val h24 = v["h24"] == "true"
    val (start, length) = ramadanStart(year, later)
    var estimated = false
    val days = (1..30).map { n ->
        val d = start.plusDays(n - 1L)
        val p = prayerTimes(lat, lng, tz, d, method, 1)
        if (p.estimated) estimated = true
        val sehri = minutes(p.t[0]) - sc
        val iftar = minutes(p.t[4]) + ic
        Triple(d, sehri, iftar)
    }
    fun hm(m: Int) = clock(m / 60.0, h24)
    val counted = days.take(length)
    val longest = counted.maxBy { it.third - it.second }
    val shortest = counted.minBy { it.third - it.second }
    val dayNo = ChronoUnit.DAYS.between(start, today).toInt() + 1
    val status = when {
        dayNo < 1 -> "Ramadan starts in ${1 - dayNo} ${if (dayNo == 0) "day" else "days"} (first sehri on the morning of ${start})"
        dayNo <= length -> days[dayNo - 1].let { "Fast $dayNo: sehri ends ${hm(it.second)}, iftar ${hm(it.third)}" }
        dayNo == 30 -> days[29].let { "If the Shawwal moon was not seen: fast 30, sehri ends ${hm(it.second)}, iftar ${hm(it.third)}" }
        else -> "Ramadan $year is over"
    }
    Output(
        items = listOf(
            "1st Ramadan $year" to Dates.long(start),
            "Expected Eid ul Fitr" to Dates.long(start.plusDays(length.toLong())) + " ($length fasts)",
            "Today" to status,
            "First sehri / iftar" to "${hm(days[0].second)} / ${hm(days[0].third)}",
            "Longest fast" to "${span(longest.third - longest.second)} on ${longest.first}",
            "Shortest fast" to "${span(shortest.third - shortest.second)} on ${shortest.first}",
        ),
        columns = listOf("Roza", "Date", "Day", "Sehri ends", "Iftar", "Fast", "Ashra"),
        rows = days.mapIndexed { i, (d, s, f) ->
            listOf(if (i + 1 > length) "30 (if no moon)" else "${i + 1}", d.toString(), d.dayOfWeek.toString().take(3).lowercase().replaceFirstChar { it.uppercase() },
                hm(s), hm(f), span(f - s), ashra(i + 1))
        },
        note = String.format(Locale.US, "Sehri ends at Fajr (%s) and iftar is at Maghrib (sunset), for %.3f, %.3f at UTC%+.2f. ", method.name.substringBefore(" ("), lat, lng, tz) +
            (if (estimated) "Some sehri times use the high-latitude rule because twilight does not end that night. " else "") +
            "Start dates follow Saudi Arabia's Umm al-Qura calendar moved by the days you set; the real start and Eid depend on the moon sighting announced in your country. " +
            "Check against your local mosque's timetable.",
    )
}
