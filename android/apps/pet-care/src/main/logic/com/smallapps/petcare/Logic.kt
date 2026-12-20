package com.smallapps.petcare

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.temporal.ChronoUnit

/** A repeat interval such as "3 months" or "2 weeks". */
data class Every(val n: Int, val unit: String) {
    fun after(d: LocalDate): LocalDate = when (unit) {
        "day" -> d.plusDays(n.toLong()); "week" -> d.plusWeeks(n.toLong()); "month" -> d.plusMonths(n.toLong()); else -> d.plusYears(n.toLong())
    }
    fun text() = "$n $unit" + if (n == 1) "" else "s"
}

fun parseEvery(s: String, label: String): Every {
    val m = Regex("""^(?:every\s+)?(\d{1,4})\s*(d|days?|w|weeks?|m|months?|y|years?)?$""", RegexOption.IGNORE_CASE).matchEntire(s.trim())
        ?: fail("$label: write how often, like \"3 months\", \"2 weeks\" or \"1 year\".")
    val unit = when (m.groupValues[2].lowercase().firstOrNull()) { null, 'd' -> "day"; 'w' -> "week"; 'm' -> "month"; else -> "year" }
    val n = m.groupValues[1].toInt()
    val max = mapOf("day" to 3650, "week" to 520, "month" to 120, "year" to 10).getValue(unit)
    if (n < 1 || n > max) fail("$label: the interval must be from 1 to $max ${unit}s.")
    return Every(n, unit)
}

data class Care(val name: String, val last: LocalDate, val every: Every)

/** Lines like "Rabies vaccine, 2026-01-20, 1 year". */
fun parseCare(text: String?): List<Care> =
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        if (p.size != 3) fail("Line ${i + 1} of the care list: write item, date last done, how often, like \"Deworming, 2026-09-10, 3 months\".")
        Care(p[0].ifEmpty { "Item ${i + 1}" }, Dates.parse(p[1], "the date on care line ${i + 1}"), parseEvery(p[2], "Care line ${i + 1}"))
    }

/** "08:00" or "8:30" to minutes after midnight. */
fun parseTime(s: String?, label: String): Int {
    val m = Regex("""^(\d{1,2})(?:[:.](\d{2}))?$""").matchEntire(s?.trim() ?: "") ?: fail("Enter $label as a 24-hour time, like 08:00 or 20:30.")
    val h = m.groupValues[1].toInt(); val min = m.groupValues[2].ifEmpty { "0" }.toInt()
    if (h > 23 || min > 59) fail("$label is not a real time; use 00:00 to 23:59.")
    return h * 60 + min
}

fun hhmm(min: Int) = String.format(java.util.Locale.US, "%02d:%02d", min / 60, min % 60)

/** Meals spread evenly from the first to the last meal time. */
fun mealTimes(first: Int, last: Int, meals: Int): List<Int> {
    if (meals == 1) return listOf(first)
    if (last <= first) fail("The last meal must be later in the day than the first meal.")
    return (0 until meals).map { i -> first + Math.round((last - first) * i / (meals - 1.0)).toInt() }
}

private fun days(n: Long) = "$n day" + if (n == 1L) "" else "s"

fun status(due: LocalDate, today: LocalDate): String {
    val d = ChronoUnit.DAYS.between(today, due)
    return when { d < 0 -> "${days(-d)} late"; d == 0L -> "Due today"; else -> "in ${days(d)}" }
}

fun buildSpec() = AppSpec(
    title = "Pet Care",
    tagline = "Feeding and vet reminders",
    fields = listOf(
        Field("pet", "Pet's name", FieldType.TEXT, "Billu"),
        Field("food", "Food per day (grams)", default = "70", help = "Check the feeding guide on the food bag for your pet's weight."),
        Field("meals", "Meals a day", FieldType.SELECT, "2", listOf("1", "2", "3", "4")),
        Field("first", "First meal (24-hour time)", FieldType.TEXT, "08:00"),
        Field("last", "Last meal (24-hour time)", FieldType.TEXT, "20:00"),
        Field("bag", "Food bag size (kg)", default = "1.2"),
        Field("price", "Bag price (Rs)", default = "2400"),
        Field("opened", "Bag opened on", FieldType.DATE, "2026-12-01"),
        Field("care", "Vet and care: item, last done, how often", FieldType.MULTILINE,
            "Rabies vaccine, 2026-01-20, 1 year\nDeworming, 2026-09-10, 3 months\nFlea and tick treatment, 2026-11-20, 1 month\nVet check-up, 2026-06-15, 6 months\nNail trim, 2026-12-05, 2 weeks"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val pet = v["pet"].orEmpty().trim().ifEmpty { "Your pet" }
    val food = Num.parse(v["food"], "Food per day", min = 1.0, max = 5000.0)
    val meals = Num.parseInt(v["meals"], "Meals a day", min = 1, max = 4)
    val times = mealTimes(parseTime(v["first"], "First meal"), parseTime(v["last"], "Last meal"), meals)
    val bagG = Num.parse(v["bag"], "Bag size", positive = true, max = 50.0) * 1000
    val price = Num.parse(v["price"], "Bag price", min = 0.0, max = 1e6)
    val opened = Dates.parse(v["opened"], "Bag opened on")
    if (opened.isAfter(today)) fail("The bag opened date is after today.")
    val lasts = bagG / food
    val runOut = opened.plusDays(Math.floor(lasts).toLong())
    val left = ChronoUnit.DAYS.between(today, runOut)
    parseCare(v["care"]).firstOrNull { it.last.isAfter(today) }?.let { fail("${it.name}: the last done date is after today.") }
    val care = parseCare(v["care"]).map { it to it.every.after(it.last) }.sortedBy { it.second }
    val late = care.filter { it.second.isBefore(today) }
    val soon = care.filter { ChronoUnit.DAYS.between(today, it.second) in 0..7 }
    val next = care.firstOrNull { !it.second.isBefore(today) }
    Output(
        items = listOf(
            "$pet's feeding times" to "${times.joinToString(", ") { hhmm(it) }} (${Num.fmtSmart(Num.round(food / meals, 1))} g each)",
            "Food bag" to (if (lasts < 1) "Lasts less than a day; " else "Lasts about ${days(Math.floor(lasts).toLong())}; ") + when {
                left < 0 -> "should have run out on ${Dates.long(runOut)}"
                left == 0L -> "runs out today"
                else -> "buy a new one by ${Dates.long(runOut)} (${days(left)} left)"
            },
            "Food cost per 30 days" to "Rs " + Num.fmt(food * 30 / bagG * price, 0),
            "Overdue" to if (late.isEmpty()) "Nothing" else late.joinToString(", ") { "${it.first.name} (${days(ChronoUnit.DAYS.between(it.second, today))})" },
            "Due in the next 7 days" to if (soon.isEmpty()) "Nothing" else soon.joinToString(", ") { "${it.first.name} (${status(it.second, today)})" },
            "Next due" to (next?.let { "${it.first.name}, ${Dates.long(it.second)}" } ?: "Nothing ahead"),
        ),
        columns = listOf("Care", "Last done", "Every", "Next due", "Status"),
        rows = care.map { (c, due) -> listOf(c.name, c.last.toString(), c.every.text(), due.toString(), status(due, today)) },
        note = "This list shows what is due as of the date above; the app does not send alarms, so open it every few days. " +
            "Vaccine and deworming intervals differ by pet and vaccine brand, so follow the dates your vet writes on the pet's card.",
    )
}
