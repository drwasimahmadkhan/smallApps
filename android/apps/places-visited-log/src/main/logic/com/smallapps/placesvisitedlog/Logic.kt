package com.smallapps.placesvisitedlog

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.temporal.ChronoUnit

data class Visit(val date: LocalDate, val city: String, val country: String, val rating: Int?, val note: String)

data class Place(val city: String, val country: String, val visits: List<Visit>) {
    val last: LocalDate get() = visits.maxOf { it.date }
    val rating: Double? get() = visits.mapNotNull { it.rating }.takeIf { it.isNotEmpty() }?.average()
}

/** Lines like "2026-11-05, Istanbul, Turkey, 5, Blue Mosque, ferry ride": date, city, country, stars 1-5 (optional), notes. */
fun parseVisits(text: String?, today: LocalDate): List<Visit> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add at least one place, like \"2026-11-05, Istanbul, Turkey, 5, Blue Mosque\".")
    if (lines.size > 1000) fail("Keep the log to 1,000 visits or fewer.")
    return lines.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        if (p.size < 3 || p[1].isEmpty() || p[2].isEmpty()) fail("Line ${i + 1}: write date, city, country, stars, notes, like \"2026-11-05, Istanbul, Turkey, 5, Blue Mosque\".")
        val d = Dates.parse(p[0], "the date on line ${i + 1}")
        if (d.isAfter(today)) fail("Line ${i + 1}: the date is after today. Log a place once you have been.")
        val stars = p.getOrNull(3)?.takeIf { it.isNotEmpty() }?.let { Num.parseInt(it, "Stars on line ${i + 1}", min = 1, max = 5) }
        Visit(d, p[1], p[2], stars, p.drop(4).joinToString(", ").trim())
    }
}

/** One place per city and country, ignoring capitals; the name is written as on its first line. */
fun places(visits: List<Visit>): List<Place> =
    visits.groupBy { "${it.city.lowercase()}|${it.country.lowercase()}" }.values.map { Place(it[0].city, it[0].country, it.sortedByDescending { v -> v.date }) }

private fun times(n: Int) = if (n == 1) "1 visit" else "$n visits"

fun buildSpec() = AppSpec(
    title = "Places Visited Log",
    tagline = "Cities visited with notes",
    fields = listOf(
        Field("log", "Visits: date, city, country, stars (1-5), notes", FieldType.MULTILINE,
            "2024-06-14, Murree, Pakistan, 4, Mall Road was crowded but the pines were lovely\n2024-12-28, Lahore, Pakistan, 5, Badshahi Mosque at night, food street\n2025-03-10, Dubai, UAE, 4, Visited cousins; desert safari\n2025-08-02, Skardu, Pakistan, 5, Shangrila lake, cold desert\n2026-04-20, Lahore, Pakistan, 4, Wedding, Anarkali shopping\n2026-11-05, Istanbul, Turkey, 5, Blue Mosque, ferry on the Bosphorus",
            help = "Stars and notes are optional. Add a new line each time you visit, even the same city."),
        Field("search", "Show only places matching (city, country or a word in the notes)", FieldType.TEXT, ""),
        Field("sort", "Sort by", FieldType.SELECT, "Most recent", listOf("Most recent", "Most visited", "Best rated", "A to Z")),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val today = Dates.parse(v["today"], "today")
    val visits = parseVisits(v["log"], today)
    val all = places(visits)
    val q = v["search"].orEmpty().trim().lowercase()
    val shown = all.filter { p -> q.isEmpty() || p.city.lowercase().contains(q) || p.country.lowercase().contains(q) || p.visits.any { it.note.lowercase().contains(q) } }
    val sorted = when (v["sort"]) {
        "Most visited" -> shown.sortedWith(compareByDescending<Place> { it.visits.size }.thenByDescending { it.last })
        "Best rated" -> shown.sortedWith(compareByDescending<Place> { it.rating ?: 0.0 }.thenByDescending { it.last })
        "A to Z" -> shown.sortedBy { it.city.lowercase() }
        else -> shown.sortedByDescending { it.last }
    }
    val countries = all.groupBy { it.country.lowercase() }.values.map { it[0].country to it.size }.sortedByDescending { it.second }
    val year = visits.filter { it.date.year == today.year }.sortedBy { it.date }
    val most = all.maxOf { it.visits.size }
    val best = all.mapNotNull { it.rating }.maxOrNull()
    val latest = visits.maxByOrNull { it.date }!!; val first = visits.minByOrNull { it.date }!!
    val ago = ChronoUnit.DAYS.between(latest.date, today)
    Output(
        items = listOf(
            "Places" to "${all.size} ${if (all.size == 1) "city" else "cities"} in ${countries.size} ${if (countries.size == 1) "country" else "countries"}, ${times(visits.size)}",
            "This year (${today.year})" to if (year.isEmpty()) "No trips yet" else "${times(year.size)}: " + year.joinToString(", ") { it.city },
            "Most visited" to if (most == 1) "Every place once so far" else all.filter { it.visits.size == most }.joinToString(", ") { it.city } + " ($most visits)",
            "Best rated" to if (best == null) "No stars given yet" else all.filter { it.rating == best }.sortedByDescending { it.last }.joinToString(", ") { it.city } + " (${Num.fmtSmart(best, 1)} of 5)",
            "Last trip" to "${latest.city}, " + (if (ago == 0L) "today" else "$ago ${if (ago == 1L) "day" else "days"} ago") + " (${latest.date})",
            "First trip logged" to "${first.city}, ${first.date}",
            "By country" to countries.joinToString(", ") { "${it.first} (${it.second} ${if (it.second == 1) "city" else "cities"})" },
        ) + (if (q.isNotEmpty()) listOf("Showing" to "${shown.size} of ${all.size} places match \"${v["search"]!!.trim()}\"") else emptyList()),
        columns = listOf("City", "Country", "Visits", "Last visit", "Stars", "Notes (newest first)"),
        rows = sorted.map { p -> listOf(p.city, p.country, "${p.visits.size}", "${p.last}", p.rating?.let { Num.fmtSmart(it, 1) } ?: "—", p.visits.map { it.note }.filter { it.isNotEmpty() }.joinToString(" / ")) },
        note = if (shown.isEmpty()) "Nothing matches that search." else "Stars are the average of your visits.",
    )
}
