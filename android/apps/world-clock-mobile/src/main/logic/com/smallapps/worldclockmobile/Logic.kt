package com.smallapps.worldclockmobile

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDateTime
import java.time.ZoneId
import java.time.ZonedDateTime
import java.time.format.DateTimeFormatter
import java.time.temporal.ChronoUnit
import java.util.Locale

/** Cities people in Pakistan most often need, mapped to their time zones. Any IANA zone (like Europe/Oslo) also works. */
val CITIES: Map<String, String> = linkedMapOf(
    "Karachi" to "Asia/Karachi", "Lahore" to "Asia/Karachi", "Islamabad" to "Asia/Karachi", "Peshawar" to "Asia/Karachi", "Quetta" to "Asia/Karachi",
    "Dubai" to "Asia/Dubai", "Abu Dhabi" to "Asia/Dubai", "Sharjah" to "Asia/Dubai", "Riyadh" to "Asia/Riyadh", "Jeddah" to "Asia/Riyadh",
    "Makkah" to "Asia/Riyadh", "Madinah" to "Asia/Riyadh", "Doha" to "Asia/Qatar", "Kuwait" to "Asia/Kuwait", "Muscat" to "Asia/Muscat",
    "Manama" to "Asia/Bahrain", "Tehran" to "Asia/Tehran", "Kabul" to "Asia/Kabul", "Delhi" to "Asia/Kolkata", "Mumbai" to "Asia/Kolkata",
    "Dhaka" to "Asia/Dhaka", "Kathmandu" to "Asia/Kathmandu", "Colombo" to "Asia/Colombo", "Kuala Lumpur" to "Asia/Kuala_Lumpur",
    "Singapore" to "Asia/Singapore", "Jakarta" to "Asia/Jakarta", "Beijing" to "Asia/Shanghai", "Shanghai" to "Asia/Shanghai",
    "Hong Kong" to "Asia/Hong_Kong", "Tokyo" to "Asia/Tokyo", "Seoul" to "Asia/Seoul", "Sydney" to "Australia/Sydney",
    "Melbourne" to "Australia/Melbourne", "Perth" to "Australia/Perth", "Auckland" to "Pacific/Auckland", "Istanbul" to "Europe/Istanbul",
    "Baku" to "Asia/Baku", "Cairo" to "Africa/Cairo", "Nairobi" to "Africa/Nairobi", "Johannesburg" to "Africa/Johannesburg",
    "Moscow" to "Europe/Moscow", "Athens" to "Europe/Athens", "Berlin" to "Europe/Berlin", "Paris" to "Europe/Paris", "Rome" to "Europe/Rome",
    "Madrid" to "Europe/Madrid", "Amsterdam" to "Europe/Amsterdam", "Oslo" to "Europe/Oslo", "Stockholm" to "Europe/Stockholm",
    "London" to "Europe/London", "Manchester" to "Europe/London", "Birmingham" to "Europe/London", "Glasgow" to "Europe/London",
    "Dublin" to "Europe/Dublin", "Lisbon" to "Europe/Lisbon", "New York" to "America/New_York", "Toronto" to "America/Toronto",
    "Washington" to "America/New_York", "Chicago" to "America/Chicago", "Houston" to "America/Chicago", "Denver" to "America/Denver",
    "Los Angeles" to "America/Los_Angeles", "San Francisco" to "America/Los_Angeles", "Vancouver" to "America/Vancouver",
    "Calgary" to "America/Edmonton", "Sao Paulo" to "America/Sao_Paulo",
)

data class Clock(val label: String, val zone: ZoneId)

fun zoneFor(name: String, where: String): ZoneId {
    val key = CITIES.keys.firstOrNull { it.equals(name.trim(), ignoreCase = true) }
    if (key != null) return ZoneId.of(CITIES.getValue(key))
    if (name.contains("/")) {
        return try { ZoneId.of(name.trim()) } catch (e: Exception) { fail("$where: \"${name.trim()}\" is not a known time zone.") }
    }
    fail("$where: \"${name.trim()}\" is not in the city list. Use a nearby big city, or a time zone like Europe/Oslo.")
}

/** Lines like "Ahmed bhai = Dubai", or just "Dubai", or a time zone "Asia/Tokyo". */
fun parseClocks(text: String?): List<Clock> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add a city, like \"Dubai\" or \"Ahmed bhai = Dubai\".")
    if (lines.size > 40) fail("Keep the list to 40 clocks or fewer.")
    return lines.mapIndexed { i, line ->
        val parts = line.split("=")
        if (parts.size > 2) fail("Line ${i + 1}: write name = city, like \"Ahmed bhai = Dubai\".")
        val city = parts.last().trim()
        val label = if (parts.size == 2) parts[0].trim().ifEmpty { city } else city
        if (city.isEmpty()) fail("Line ${i + 1}: the city is missing.")
        Clock(label, zoneFor(city, "Line ${i + 1}"))
    }
}

/** The moment to show: the typed home time, or now when it is left empty. */
fun homeTime(zone: ZoneId, text: String?): ZonedDateTime {
    if (text.isNullOrBlank()) return ZonedDateTime.now(zone).truncatedTo(ChronoUnit.MINUTES)
    val t = try { LocalDateTime.parse(text.trim().replace(" ", "T")) } catch (e: Exception) { fail("Write the time as YYYY-MM-DD HH:MM, like 2026-12-16 15:30, or leave it empty for now.") }
    if (t.year !in 1900..2100) fail("Pick a year between 1900 and 2100.")
    return t.atZone(zone)
}

fun diff(home: ZonedDateTime, other: ZonedDateTime): String {
    val m = (other.offset.totalSeconds - home.offset.totalSeconds) / 60
    return (if (m < 0) "-" else "+") + "${Math.abs(m) / 60}:" + String.format(Locale.US, "%02d", Math.abs(m) % 60)
}

fun mood(t: ZonedDateTime) = when (t.hour) { in 9..16 -> "Work hours"; in 7..21 -> "Awake"; else -> "Probably asleep" }

fun buildSpec() = AppSpec(
    title = "World Clock (mobile)",
    tagline = "Times in several cities",
    fields = listOf(
        Field("home", "My city", FieldType.SELECT, "Karachi", CITIES.keys.toList()),
        Field("when", "Time in my city (YYYY-MM-DD HH:MM, empty for now)", FieldType.TEXT, ""),
        Field("list", "Clocks: name = city, one per line", FieldType.MULTILINE,
            "Ammi Abbu = Lahore\nAhmed bhai = Dubai\nSara = London\nOffice client = New York\nCousin Hina = Toronto\nRiyadh\nSydney",
            help = "Just a city works too. For a place not in the list, write its time zone, like Europe/Oslo."),
        Field("h24", "24-hour clock", FieldType.CHECK, "false"),
    ),
) { v ->
    val homeName = v["home"]?.takeIf { it in CITIES } ?: fail("Pick your city.")
    val home = homeTime(ZoneId.of(CITIES.getValue(homeName)), v["when"])
    val clocks = parseClocks(v["list"])
    val fmt = DateTimeFormatter.ofPattern(if (v["h24"] == "true") "EEE d MMM, HH:mm" else "EEE d MMM, h:mm a", Locale.US)
    val times = clocks.map { it to home.withZoneSameInstant(it.zone) }
    fun day(t: ZonedDateTime) = when (ChronoUnit.DAYS.between(home.toLocalDate(), t.toLocalDate())) { 0L -> "Today"; 1L -> "Tomorrow"; -1L -> "Yesterday"; else -> "" }
    val ahead = times.maxByOrNull { it.second.offset.totalSeconds }!!
    val behind = times.minByOrNull { it.second.offset.totalSeconds }!!
    Output(
        items = listOf(
            "My time" to "${home.format(fmt)} ($homeName)",
            "Good time to call" to times.filter { mood(it.second) != "Probably asleep" }.joinToString(", ") { it.first.label }.ifEmpty { "Nobody: it is night everywhere on your list" },
            "Probably asleep" to times.filter { mood(it.second) == "Probably asleep" }.joinToString(", ") { it.first.label }.ifEmpty { "Nobody" },
            "Furthest ahead / behind" to "${ahead.first.label} (${diff(home, ahead.second)}), ${behind.first.label} (${diff(home, behind.second)})",
        ),
        columns = listOf("Name", "Their time", "Day", "Difference", "Now there"),
        rows = times.map { (c, t) -> listOf(c.label, t.format(fmt), day(t), diff(home, t), mood(t)) },
        note = "Daylight saving is applied for each city on that date. Times are worked out when you open the app or change a field; this is not a ticking clock.",
    )
}
