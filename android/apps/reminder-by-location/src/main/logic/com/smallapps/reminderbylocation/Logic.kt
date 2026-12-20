package com.smallapps.reminderbylocation

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.PlaceAlerts
import com.smallapps.common.PlaceZone
import com.smallapps.common.Reminders
import com.smallapps.common.Rows
import com.smallapps.common.SavedPlace
import com.smallapps.common.fail
import com.smallapps.common.sentence
import java.time.LocalDate
import java.time.LocalDateTime
import java.util.Locale

const val PLACE_EXAMPLE = "Office, 31.5204, 74.3587, 200, Hand in the leave form"
const val LOG_EXAMPLE = "2026-12-18 08:30, Office"

private val coordinate = Regex("""^([+-]?[0-9.]+)\s*°?\s*([NSEWnsew])?$""")

/**
 * A latitude ([isLat]) or longitude in decimal degrees: "31.5204", "-33.86", or with a compass letter, "31.5204 N" / "74.3587 E"
 * (S and W make it negative). Latitude must be -90 to 90 and longitude -180 to 180.
 */
fun parseCoordinate(text: String?, label: String, isLat: Boolean): Double {
    val s = text?.trim().orEmpty()
    if (s.isEmpty()) fail("Enter $label in decimal degrees, like ${if (isLat) "31.5204" else "74.3587"}.")
    val m = coordinate.matchEntire(s) ?: fail("Enter $label in decimal degrees, like ${if (isLat) "31.5204" else "74.3587"} (not \"$s\").")
    val letter = m.groupValues[2].uppercase(Locale.US)
    if (letter.isNotEmpty() && (letter in setOf("N", "S")) != isLat) {
        fail("${sentence(label)}: use N or S for a latitude and E or W for a longitude.")
    }
    val n = Num.parse(m.groupValues[1], label, if (isLat) -90.0 else -180.0, if (isLat) 90.0 else 180.0)
    if (letter.isNotEmpty() && n < 0) fail("${sentence(label)}: write either a minus sign or $letter, not both.")
    return if (letter == "S" || letter == "W") -n else n
}

/** "31.5210, 74.3600" (as a map app copies it), "31.5210 74.3600" or "31.5210 N, 74.3600 E" as (latitude, longitude). */
fun parsePosition(text: String?, label: String): Pair<Double, Double> {
    val s = text?.trim().orEmpty()
    val parts = (if (',' in s) s.split(',') else s.split(Regex("""\s+"""))).map { it.trim() }.filter { it.isNotEmpty() }
    if (parts.size != 2) fail("Enter $label as latitude, longitude, like 31.5210, 74.3600.")
    return parseCoordinate(parts[0], "the latitude of $label", true) to parseCoordinate(parts[1], "the longitude of $label", false)
}

/** A radius in metres: "200", "200 m" or "1.5 km"; 50 m to 10 km (Android's position is rarely better than tens of metres). */
fun parseRadius(text: String?, label: String): Double {
    val s = text?.trim()?.lowercase(Locale.US).orEmpty()
    val km = s.endsWith("km")
    val number = s.removeSuffix("km").removeSuffix("m").trim()
    val m = Num.parse(number, label) * (if (km) 1000.0 else 1.0)
    if (m < PlaceAlerts.MIN_RADIUS_M) fail("${sentence(label)} must be at least 50 m: a phone's position is often 10 to 50 m off.")
    if (m > PlaceAlerts.MAX_RADIUS_M) fail("${sentence(label)} must be at most 10 km.")
    return m
}

/** The places list: one "name, latitude, longitude, radius in metres, note" a line (the note may contain commas). */
fun parsePlaces(text: String?): List<SavedPlace> {
    val lines = text.orEmpty().lines().map { it.trim() }.withIndex().filter { it.value.isNotEmpty() }
    if (lines.isEmpty()) fail("Add at least one place, like \"$PLACE_EXAMPLE\" (name, latitude, longitude, radius in metres, note).")
    if (lines.size > PlaceAlerts.MAX_PLACES) fail("List ${PlaceAlerts.MAX_PLACES} places or fewer.")
    val seen = HashSet<String>()
    return lines.map { (i, line) ->
        val n = i + 1
        val f = Rows.fields(line, 4..5, limit = 5)
        if (f.size < 4) fail("Line $n: write name, latitude, longitude, radius in metres and a note, like \"$PLACE_EXAMPLE\".")
        val name = f[0]
        if (name.isEmpty()) fail("Line $n: the place needs a name.")
        if (name.length > 40) fail("Line $n: keep the name to 40 characters or fewer.")
        if (!seen.add(name.lowercase(Locale.US))) fail("Line $n: \"$name\" is listed twice. Give each place its own name.")
        val lat = parseCoordinate(f[1], "the latitude on line $n", true)
        val lon = parseCoordinate(f[2], "the longitude on line $n", false)
        if (lat == 0.0 && lon == 0.0) fail("Line $n: 0, 0 is in the ocean off Africa. Check the latitude and longitude.")
        val radius = parseRadius(f[3], "the radius on line $n")
        SavedPlace(name, lat, lon, radius, f.getOrNull(4).orEmpty())
    }
}

/** One recorded arrival: when, at which place, and its line number for messages. */
data class Arrival(val at: LocalDateTime, val place: String, val line: Int)

/** The arrival log, one "YYYY-MM-DD HH:MM, place" a line (the app's "Copy arrivals" button writes these lines). */
fun parseLog(text: String?, today: LocalDate): List<Arrival> {
    val lines = text.orEmpty().lines().map { it.trim() }.withIndex().filter { it.value.isNotEmpty() }
    if (lines.size > 3000) fail("The arrival log has more than 3,000 lines. Remove old lines.")
    return lines.map { (i, line) ->
        val n = i + 1
        val comma = line.indexOf(',')
        if (comma < 0) fail("Log line $n: write date and time, then the place, like \"$LOG_EXAMPLE\".")
        val dt = line.substring(0, comma).trim().split(Regex("""\s+"""), limit = 2)
        if (dt.size != 2) fail("Log line $n: give the date and the time, like 2026-12-18 08:30.")
        val date = Dates.parse(dt[0], "the date on log line $n")
        if (date.isAfter(today)) fail("Log line $n: the date is after today.")
        val time = Reminders.parseTime(dt[1], "the time on log line $n")
        val place = line.substring(comma + 1).trim()
        if (place.isEmpty()) fail("Log line $n: name the place.")
        Arrival(date.atStartOfDay().plusMinutes(time.toLong()), place, n)
    }
}

/** "850 m", "1.43 km" or "123 km". */
fun fmtDistance(m: Double): String = when {
    m < 1000 -> "${Num.fmt(m, 0)} m"
    m < 100_000 -> "${Num.fmt(m / 1000, 2)} km"
    else -> "${Num.fmt(m / 1000, 0)} km"
}

/** Where a position stands for each place: distance (m), bearing (degrees) and zone. */
data class PlaceView(val place: SavedPlace, val distanceM: Double, val bearingDeg: Double, val zone: PlaceZone)

fun viewFrom(places: List<SavedPlace>, lat: Double, lon: Double): List<PlaceView> = places.map { p ->
    val d = PlaceAlerts.distanceM(lat, lon, p.lat, p.lon)
    PlaceView(p, d, PlaceAlerts.bearingDeg(lat, lon, p.lat, p.lon), PlaceAlerts.zone(d, p.radiusM))
}

/** The zone of each place from a position, to start watching without reminding you of the place you are already at. */
fun zonesFrom(places: List<SavedPlace>, lat: Double, lon: Double): List<PlaceZone> = viewFrom(places, lat, lon).map { it.zone }

fun statusText(v: PlaceView): String = when (v.zone) {
    PlaceZone.INSIDE -> "Inside"
    PlaceZone.EDGE -> "Just outside (in the ${Num.fmt(PlaceAlerts.marginM(v.place.radiusM), 0)} m margin)"
    PlaceZone.OUTSIDE -> "Outside, ${fmtDistance(v.distanceM - v.place.radiusM)} to the edge"
}

/** A position as the app writes it into the form: 5 decimals (about 1 m). */
fun positionText(lat: Double, lon: Double): String = String.format(Locale.US, "%.5f, %.5f", lat, lon)

/** A new places line for the spot you stand on ("Place 4, ..."), with a name not yet used and a 150 m radius. */
fun newPlaceLine(placesText: String?, lat: Double, lon: Double): String {
    val used = placesText.orEmpty().lines().map { it.substringBefore(',').trim().lowercase(Locale.US) }.toSet()
    val n = (1..100).first { "place $it" !in used }
    return "Place $n, ${positionText(lat, lon)}, 150, "
}

/** The gap from the form: at least 5 minutes, at most a day, between two reminders for the same place. */
fun gapMinutes(v: Map<String, String>): Int = Num.parseInt(v["gap"], "the minimum gap", min = 5, max = 1440)

private fun day(d: LocalDateTime) = d.format(java.time.format.DateTimeFormatter.ofPattern("EEE d MMM HH:mm", Locale.US))

fun buildSpec(today: LocalDate = LocalDate.now()) = AppSpec(
    title = "Reminder by Location",
    tagline = "Reminders when you reach a place",
    fields = listOf(
        Field("places", "Places: name, latitude, longitude, radius in metres, note", FieldType.MULTILINE,
            "Home, 31.4697, 74.2728, 150, Switch off the geyser\n$PLACE_EXAMPLE\nPharmacy, 31.5102, 74.3441, 100, Collect the prescription",
            help = "One place a line. Copy latitude and longitude from a map app (press and hold the spot), or use \"Add this spot\" above. " +
                "The radius is how close counts as arrived (50 m to 10 km; 100 to 300 m suits most places). These are examples: replace them."),
        Field("here", "Your position now: latitude, longitude", FieldType.TEXT, "31.5210, 74.3600",
            help = "Typed, or filled by \"Use my position\" above. Leave blank to skip distances."),
        Field("gap", "Minimum minutes between two reminders for the same place", default = "60"),
        Field("log", "Arrival log: date and time, place", FieldType.MULTILINE,
            "${today.minusDays(2)} 09:05, Office\n${today.minusDays(1)} 08:55, Office\n${today.minusDays(1)} 18:40, Pharmacy",
            help = "\"Copy arrivals here\" above adds the arrivals the phone recorded. You can also type or delete lines."),
        Field("today", "Today", FieldType.DATE, today.toString()),
        Field("days", "Count arrivals in the last N days", default = "30"),
    ),
) { v ->
    val places = parsePlaces(v["places"])
    val here = v["here"]?.takeIf { it.isNotBlank() }?.let { parsePosition(it, "your position") }
    val gap = gapMinutes(v)
    val today = Dates.parse(v["today"], "today")
    val days = Num.parseInt(v["days"], "the number of days", min = 1, max = 3650)
    val log = parseLog(v["log"], today)
    val from = today.minusDays(days - 1L).atStartOfDay()
    val recent = log.filter { !it.at.isBefore(from) }
    val names = places.associateBy { it.name.lowercase(Locale.US) }
    val countBy = recent.groupingBy { it.place.lowercase(Locale.US) }.eachCount()
    val lastBy = log.groupBy { it.place.lowercase(Locale.US) }.mapValues { (_, a) -> a.maxOf { it.at } }
    val views = here?.let { viewFrom(places, it.first, it.second) }

    val items = ArrayList<Pair<String, String>>()
    if (views == null) {
        items += "Nearest place" to "Type your position to see distances"
    } else {
        val near = views.minByOrNull { it.distanceM }!!
        items += "Nearest place" to "${near.place.name}: ${fmtDistance(near.distanceM)}, ${statusText(near).replaceFirstChar { it.lowercase(Locale.US) }}"
        val inside = views.filter { it.zone == PlaceZone.INSIDE }.map { it.place.name }
        items += "Places you are inside now" to (inside.joinToString(", ").ifEmpty { "None" })
    }
    items += "Places saved" to "${places.size} (a reminder comes again only after you go past the margin and $gap min have passed)"
    val top = countBy.entries.sortedByDescending { it.value }.take(3)
        .joinToString(", ") { (k, c) -> "${names[k]?.name ?: recent.first { it.place.lowercase(Locale.US) == k }.place} $c" }
    items += "Arrivals in the last $days ${if (days == 1) "day" else "days"}" to (if (recent.isEmpty()) "None" else "${recent.size} ($top)")
    val unknown = log.map { it.place }.filter { it.lowercase(Locale.US) !in names }.distinct()
    if (unknown.isNotEmpty()) items += "Log places not in your list" to unknown.joinToString(", ")

    val rows = places.mapIndexed { i, p ->
        val view = views?.get(i)
        val key = p.name.lowercase(Locale.US)
        listOf(
            p.name, fmtDistance(p.radiusM),
            view?.let { fmtDistance(it.distanceM) } ?: "—",
            view?.let { if (it.distanceM < 1) "here" else "${Num.fmt(it.bearingDeg, 0)}° ${PlaceAlerts.compassPoint(it.bearingDeg)}" } ?: "—",
            view?.let { statusText(it) } ?: "—",
            (countBy[key] ?: 0).toString(),
            lastBy[key]?.let { day(it) } ?: "never",
        )
    }
    Output(
        items = items,
        columns = listOf("Place", "Radius", "Distance", "Direction", "Status", "Arrivals ($days d)", "Last arrival"),
        rows = rows,
        note = "Distances are straight-line (great-circle) from your position; direction is the compass bearing to the place. " +
            "An arrival counts when you come inside the radius after being outside it plus the margin (25% of the radius, at least 50 m), " +
            "so standing at the edge does not remind you again and again. Places and arrivals stay on this phone and are never sent anywhere.",
    )
}
