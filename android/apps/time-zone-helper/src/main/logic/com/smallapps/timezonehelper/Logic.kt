package com.smallapps.timezonehelper

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import java.time.LocalDateTime
import java.time.ZoneId
import java.time.ZonedDateTime
import java.time.format.DateTimeFormatter
import java.util.Locale

val CITIES = linkedMapOf(
    "Karachi / Lahore" to "Asia/Karachi", "Dubai" to "Asia/Dubai", "Riyadh / Makkah" to "Asia/Riyadh", "Doha" to "Asia/Qatar",
    "Delhi / Mumbai" to "Asia/Kolkata", "Dhaka" to "Asia/Dhaka", "Kuala Lumpur" to "Asia/Kuala_Lumpur", "Beijing" to "Asia/Shanghai",
    "Tokyo" to "Asia/Tokyo", "Sydney" to "Australia/Sydney", "Istanbul" to "Europe/Istanbul", "Berlin / Paris" to "Europe/Berlin",
    "London" to "Europe/London", "New York / Toronto" to "America/New_York", "Chicago" to "America/Chicago", "Los Angeles" to "America/Los_Angeles",
)
private val FMT = DateTimeFormatter.ofPattern("EEE d MMM, h:mm a", Locale.US)

fun at(home: String, whenText: String?): ZonedDateTime {
    val zone = ZoneId.of(CITIES[home] ?: fail("Pick your city."))
    if (whenText.isNullOrBlank()) return ZonedDateTime.now(zone)
    val t = try { LocalDateTime.parse(whenText.trim().replace(Regex("""\s+"""), "T")) } catch (e: Exception) { fail("Write the time as YYYY-MM-DD HH:MM, like 2026-01-15 14:00, or leave it empty for now.") }
    if (t.year !in 1970..2200) fail("Pick a year between 1970 and 2200.")
    return t.atZone(zone)
}

private val HM = DateTimeFormatter.ofPattern("h:mm a", Locale.US)

/** Half-hour blocks of the home day when both places are between 9:00 and 17:00, joined into ranges in home time. */
fun overlap(home: ZonedDateTime, other: ZoneId): List<String> {
    val start = home.toLocalDate().atStartOfDay(home.zone)
    fun ok(z: ZonedDateTime) = z.hour in 9..16
    val ranges = mutableListOf<Pair<ZonedDateTime, ZonedDateTime>>()
    var s = start
    while (s.toLocalDate() == home.toLocalDate()) {
        val e = s.plusMinutes(30)
        if (ok(s) && ok(s.withZoneSameInstant(other))) {
            if (ranges.isNotEmpty() && ranges.last().second == s) ranges[ranges.size - 1] = ranges.last().first to e else ranges += s to e
        }
        s = e
    }
    return ranges.map { (a, b) -> "${a.format(HM)} to ${b.format(HM)}" }
}

fun buildSpec() = AppSpec(
    title = "Time Zone Helper",
    tagline = "Times at home and away",
    fields = listOf(
        Field("home", "Your city", FieldType.SELECT, "Karachi / Lahore", CITIES.keys.toList()),
        Field("when", "Time in your city (YYYY-MM-DD HH:MM, empty for now)", FieldType.TEXT, ""),
        Field("other", "City to plan a call with", FieldType.SELECT, "London", CITIES.keys.toList()),
    ),
) { v ->
    val t = at(v["home"] ?: "", v["when"])
    val otherName = v["other"]?.takeIf { it in CITIES } ?: fail("Pick the city to plan a call with.")
    val slots = overlap(t, ZoneId.of(CITIES.getValue(otherName)))
    val other = t.withZoneSameInstant(ZoneId.of(CITIES.getValue(otherName)))
    val rows = CITIES.map { (name, id) ->
        val o = t.withZoneSameInstant(ZoneId.of(id)); val h = o.hour
        val diff = (o.offset.totalSeconds - t.offset.totalSeconds) / 60
        listOf(name, o.format(FMT), (if (diff >= 0) "+" else "-") + "${Math.abs(diff) / 60}:" + String.format(Locale.US, "%02d", Math.abs(diff) % 60), if (h in 9..16) "work hours" else if (h in 7..21) "awake" else "night")
    }
    Output(items = listOf("Your time" to t.format(FMT), "Time in $otherName" to other.format(FMT),
            "Both in 9 AM to 5 PM hours (your time)" to if (slots.isEmpty()) "No overlap that day" else slots.joinToString(" and ")), columns = listOf("City", "Time", "Difference", "Good to call?"), rows = rows,
        note = "Daylight saving is applied automatically for each city on that date. Work hours are 9 AM to 5 PM." +
            (if (!v["when"].isNullOrBlank() && t.toLocalDateTime() != LocalDateTime.parse(v["when"]!!.trim().replace(Regex("""\s+"""), "T")))
                " The time you typed does not exist on that day (the clocks jump forward), so the first time after the jump is shown." else ""))
}
