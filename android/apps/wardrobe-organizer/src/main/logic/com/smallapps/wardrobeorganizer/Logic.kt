package com.smallapps.wardrobeorganizer

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail
import java.time.LocalDate

data class Cloth(val name: String, val category: String, val season: String, val lastWorn: LocalDate?, val wears: Int?, val price: Double?) {
    /** Price divided by times worn; null when either is unknown or it was never worn. */
    val perWear: Double? get() = if (price != null && wears != null && wears > 0) price / wears else null
}

private val SEASONS = mapOf("summer" to "Summer", "winter" to "Winter", "all" to "All", "all season" to "All", "both" to "All", "any" to "All")

/** Lines like "White lawn suit, Shalwar kameez, Summer, 2026-10-02, 18, 3600": name, category, season, last worn (or never), times worn, price. */
fun parseClothes(text: String?, today: LocalDate): List<Cloth> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add a piece of clothing, like \"Black jeans, Western, All, 2026-12-12, 40, 4000\".")
    if (lines.size > 500) fail("Keep the list to 500 items or fewer.")
    return lines.mapIndexed { i, line ->
        val n = i + 1
        val p = Rows.fields(line, 4..6)
        if (p.size !in 4..6 || p[0].isEmpty() || p[1].isEmpty())
            fail("Line $n: write name, category, season, last worn, times worn, price, like \"Black jeans, Western, All, 2026-12-12, 40, 4000\".")
        val season = SEASONS[p[2].lowercase()] ?: fail("Line $n: season should be Summer, Winter or All (not \"${p[2]}\").")
        val last = if (p[3].lowercase() in setOf("never", "not yet", "-")) null else Dates.parse(p[3], "the last-worn date on line $n")
        if (last != null && last.isAfter(today)) fail("Line $n: the last-worn date ${p[3]} is after today.")
        val wears = p.getOrNull(4)?.takeIf { it.isNotEmpty() }?.let { Num.parseInt(it, "Times worn on line $n", min = 0, max = 10000) }
        if (last == null && wears != null && wears > 0) fail("Line $n: worn $wears times but last worn \"never\". Give the last date it was worn.")
        val price = p.getOrNull(5)?.takeIf { it.isNotEmpty() }?.let { Num.parse(it, "Price on line $n", min = 0.0, max = 1e8) }
        Cloth(p[0], p[1], season, last, wears, price)
    }
}

/** Not worn for at least [months] months up to [today] (or never worn at all). */
fun idle(c: Cloth, today: LocalDate, months: Int) = c.lastWorn == null || !c.lastWorn.plusMonths(months.toLong()).isAfter(today)

private fun rs(x: Double) = "Rs " + Num.fmt(x, 0)

fun buildSpec() = AppSpec(
    title = "Wardrobe Organizer",
    tagline = "Clothes inventory",
    fields = listOf(
        Field("list", "Clothes: name, category, season, last worn, times worn, price", FieldType.MULTILINE,
            "White lawn suit, Shalwar kameez, Summer, 2026-10-02, 18, 3600\nEmbroidered party suit, Formal, All, 2025-08-14, 2, 12000\n" +
                "Grey wool shawl, Shawl, Winter, 2026-12-10, 30, 6000\nBlack jeans, Western, All, 2026-12-12, 40, 4000\nKhussa (golden), Shoes, All, never, 0, 2500\n" +
                "Blue sweater, Western, Winter, 2025-01-20, 8, 2400\nJoggers, Sportswear, All, 2026-11-30, 15",
            help = "Season is Summer, Winter or All. Last worn is a date or \"never\". Times worn and price are optional."),
        Field("today", "Today", FieldType.DATE, Dates.today()),
        Field("months", "Not worn for this many months = think about giving away", default = "12"),
        Field("season", "Season now", FieldType.SELECT, "Winter", listOf("Winter", "Summer")),
        Field("show", "Show in the table", FieldType.SELECT, "All clothes", listOf("All clothes", "Not worn lately", "For this season")),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val list = parseClothes(v["list"], today)
    val months = Num.parseInt(v["months"], "Months", min = 1, max = 120)
    val season = v["season"]?.takeIf { it == "Summer" || it == "Winter" } ?: "Winter"
    val stale = list.filter { idle(it, today, months) }
    val inSeason = list.filter { it.season == season || it.season == "All" }
    val byCat = list.groupBy { it.category.lowercase() }.map { (_, c) -> c[0].category to c.size }.sortedWith(compareBy({ -it.second }, { it.first.lowercase() }))
    val priced = list.filter { it.price != null }
    val best = list.filter { it.perWear != null }.minByOrNull { it.perWear!! }
    val worst = list.filter { it.perWear != null }.maxByOrNull { it.perWear!! }
    val shown = when (v["show"]) { "Not worn lately" -> stale; "For this season" -> inSeason; else -> list }
    Output(
        items = listOf(
            "Clothes" to "${list.size} ${if (list.size == 1) "item" else "items"} in ${byCat.size} ${if (byCat.size == 1) "category" else "categories"}",
            "By category" to byCat.joinToString(", ") { "${it.first} ${it.second}" },
            "Not worn in $months months (give away?)" to if (stale.isEmpty()) "None" else "${stale.size}: " + stale.joinToString(", ") { it.name },
            "Ready for ${season.lowercase()}" to "${inSeason.size} ${if (inSeason.size == 1) "item" else "items"}",
            "Wardrobe value" to if (priced.isEmpty()) "No prices given" else rs(priced.sumOf { it.price!! }) + " (${priced.size} of ${list.size} priced)",
            "Best value" to (best?.let { "${it.name}: ${rs(it.perWear!!)} a wear" } ?: "Add times worn and price"),
            "Costliest per wear" to (worst?.takeIf { it !== best }?.let { "${it.name}: ${rs(it.perWear!!)} a wear" } ?: "—"),
        ),
        columns = listOf("Item", "Category", "Season", "Last worn", "Worn", "Per wear"),
        rows = shown.map { c ->
            listOf(c.name, c.category, c.season, c.lastWorn?.toString() ?: "Never", c.wears?.toString() ?: "—", c.perWear?.let { rs(it) } ?: "—")
        },
        note = "Cost per wear is the price divided by the times worn: the lower, the better the buy.",
    )
}
