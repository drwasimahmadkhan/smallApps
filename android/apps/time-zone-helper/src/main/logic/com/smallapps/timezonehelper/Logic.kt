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
    val t = try { LocalDateTime.parse(whenText.trim().replace(" ", "T")) } catch (e: Exception) { fail("Write the time as YYYY-MM-DD HH:MM, or leave it empty for now.") }
    return t.atZone(zone)
}

fun buildSpec() = AppSpec(
    title = "Time Zone Helper",
    tagline = "Times at home and away",
    fields = listOf(
        Field("home", "Your city", FieldType.SELECT, "Karachi / Lahore", CITIES.keys.toList()),
        Field("when", "Time there (YYYY-MM-DD HH:MM, empty for now)", FieldType.TEXT, ""),
    ),
) { v ->
    val t = at(v["home"] ?: "", v["when"])
    val rows = CITIES.map { (name, id) ->
        val o = t.withZoneSameInstant(ZoneId.of(id)); val h = o.hour
        val diff = (o.offset.totalSeconds - t.offset.totalSeconds) / 60
        listOf(name, o.format(FMT), (if (diff >= 0) "+" else "-") + "${Math.abs(diff) / 60}:" + String.format(Locale.US, "%02d", Math.abs(diff) % 60), if (h in 9..17) "work hours" else if (h in 7..21) "awake" else "night")
    }
    Output(items = listOf("Your time" to t.format(FMT)), columns = listOf("City", "Time", "Difference", "Good to call?"), rows = rows,
        note = "Daylight saving is applied automatically for each city on that date.")
}
