package com.smallapps.plantcare

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.time.temporal.ChronoUnit
import java.util.Locale

data class Plant(val name: String, val every: Int, val last: LocalDate)

/** Lines like "Money plant, 4, 2026-12-13": plant, water every N days, date last watered. */
fun parsePlants(text: String?, today: LocalDate): List<Plant> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        if (p.size != 3) fail("Line ${i + 1}: write plant, every how many days, date last watered, like \"Tulsi, 2, 2026-12-15\".")
        val last = Dates.parse(p[2], "the date on line ${i + 1}")
        if (last.isAfter(today)) fail("Line ${i + 1}: the last watering date is after today.")
        Plant(p[0].ifEmpty { "Plant ${i + 1}" }, Num.parseInt(p[1].removeSuffix("days").trim(), "Days on line ${i + 1}", min = 1, max = 365), last)
    }
    if (out.isEmpty()) fail("Add at least one plant.")
    if (out.size > 200) fail("Keep the list to 200 plants or fewer.")
    return out
}

/** Hot, dry spells dry pots out faster; cool or rainy weeks slower. A rule of thumb: about a third sooner or later. */
fun adjusted(every: Int, weather: String?): Int = when {
    weather?.startsWith("Hot") == true -> Math.max(1, Math.round(every * 2 / 3.0).toInt())
    weather?.startsWith("Cool") == true -> Math.round(every * 4 / 3.0).toInt()
    else -> every
}

private fun days(n: Long) = "$n day" + if (n == 1L) "" else "s"
private val dayFmt = DateTimeFormatter.ofPattern("EEE d MMM", Locale.US)

fun buildSpec() = AppSpec(
    title = "Plant Care",
    tagline = "Watering schedule",
    fields = listOf(
        Field("plants", "Plants: name, water every N days, last watered", FieldType.MULTILINE,
            "Money plant, 4, 2026-12-13\nTulsi, 2, 2026-12-15\nAloe vera, 14, 2026-11-25\nRose, 3, 2026-12-12\nSnake plant, 12, 2026-12-10",
            help = "When you water a plant, change its date to today."),
        Field("weather", "Weather", FieldType.SELECT, "Normal", listOf("Normal", "Hot and dry (water a third sooner)", "Cool or rainy (water a third later)")),
        Field("span", "Show schedule for", FieldType.SELECT, "7 days", listOf("7 days", "14 days", "30 days")),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val span = Num.parseInt(v["span"]?.substringBefore(" "), "Schedule length", min = 1, max = 30)
    val plants = parsePlants(v["plants"], today).map { it to adjusted(it.every, v["weather"]) }
    val next = plants.map { (p, n) -> Triple(p, n, p.last.plusDays(n.toLong())) }
    val late = next.filter { it.third.isBefore(today) }.sortedBy { it.third }
    // The schedule: a late plant is watered today, then every N days from there.
    val calendar = (0 until span).map { k ->
        val d = today.plusDays(k.toLong())
        d to next.filter { (_, n, due) -> val first = if (due.isBefore(today)) today else due; !d.isBefore(first) && ChronoUnit.DAYS.between(first, d) % n == 0L }.map { it.first.name }
    }
    val todayList = calendar[0].second
    Output(
        items = listOf(
            "Water today" to todayList.joinToString(", ").ifEmpty { "Nothing; all plants are fine" },
            "Overdue" to if (late.isEmpty()) "None" else late.joinToString(", ") { "${it.first.name} (${days(ChronoUnit.DAYS.between(it.third, today))})" },
            "Tomorrow" to (calendar.getOrNull(1)?.second?.joinToString(", ")?.ifEmpty { "Nothing" } ?: "—"),
            "Waterings in the next $span days" to "${calendar.sumOf { it.second.size }}",
        ),
        text = calendar.joinToString("\n") { (d, names) -> "${d.format(dayFmt)}: ${names.joinToString(", ").ifEmpty { "-" }}" },
        columns = listOf("Plant", "Every", "Last watered", "Next", "Status"),
        rows = next.sortedBy { it.third }.map { (p, n, due) ->
            val d = ChronoUnit.DAYS.between(today, due)
            listOf(p.name, if (n == p.every) "${days(n.toLong())}" else "${days(n.toLong())} (normally ${p.every})", p.last.toString(), due.toString(),
                when { d < 0 -> "${days(-d)} late"; d == 0L -> "Today"; else -> "in ${days(d)}" })
        },
        note = "Push a finger 2 to 3 cm into the soil before watering: if it is still damp, wait a day. " +
            "Pots in direct summer sun can need water every day; succulents like aloe need far less, especially in winter. The app shows what is due; it does not send alarms.",
    )
}
