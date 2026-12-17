package com.smallapps.receiptskeeper

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.YearMonth
import java.time.temporal.ChronoUnit

data class Receipt(val date: LocalDate, val shop: String, val item: String, val amount: Double, val warrantyMonths: Int, val returnDays: Int, val photo: String) {
    /** Last day covered: a 12-month warranty bought on 10 Jan runs to 9 Jan next year. */
    val warrantyEnds: LocalDate? get() = if (warrantyMonths > 0) date.plusMonths(warrantyMonths.toLong()).minusDays(1) else null
    /** Last day to return: bought 10 Dec with 7 days to return means 17 Dec. */
    val returnBy: LocalDate? get() = if (returnDays > 0) date.plusDays(returnDays.toLong()) else null
}

/**
 * Lines like "2026-12-10, Hafeez Centre, Phone, 85000, 12, 7, IMG_20261210_1432":
 * date, shop, item, amount, then optional warranty months, return days and the photo's name in your gallery.
 * Amounts may not contain commas (they separate the columns), so write 85000, not 85,000.
 */
fun parseReceipts(text: String?, today: LocalDate): List<Receipt> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.size > 500) fail("Keep 500 receipts or fewer; start a new list for older ones.")
    return lines.mapIndexed { i, line ->
        val p = Rows.fields(line, 4..7)
        if (p.size !in 4..7 || p[1].isEmpty() || p[2].isEmpty())
            fail("Receipt ${i + 1}: write date, shop, item, amount (then warranty months, return days, photo name), like \"2026-12-10, Hafeez Centre, Phone, 85000, 12, 7\". Write amounts without commas.")
        if (p.size >= 5 && Regex("""^\d{1,3}$""").matches(p[3]) && Regex("""^\d{3}$""").matches(p[4]))
            fail("Receipt ${i + 1}: \"${p[3]},${p[4]}\" looks like an amount with a comma. Write it without commas, like ${p[3]}${p[4]}.")
        val d = Dates.parse(p[0], "the date on receipt ${i + 1}")
        if (d.isAfter(today)) fail("Receipt ${i + 1} is dated after today. Check the date.")
        if (ChronoUnit.YEARS.between(d, today) >= 30) fail("Receipt ${i + 1} is more than 30 years old. Check the date.")
        fun opt(k: Int, label: String, max: Int) = p.getOrNull(k)?.takeIf { it.isNotEmpty() }?.let { Num.parseInt(it, "$label on receipt ${i + 1}", min = 0, max = max) } ?: 0
        Receipt(d, p[1], p[2], Num.parse(p[3], "Amount on receipt ${i + 1}", min = 0.0, max = 1e10), opt(4, "Warranty months", 240), opt(5, "Return days", 365), p.getOrNull(6).orEmpty())
    }.sortedByDescending { it.date }
}

private fun rs(x: Double) = "Rs " + Num.fmt(x, 0)

fun buildSpec() = AppSpec(
    title = "Receipts Keeper",
    tagline = "Photograph and store receipts",
    fields = listOf(
        Field("receipts", "Receipts: date, shop, item, amount, warranty months, return days, photo name", FieldType.MULTILINE,
            "2026-12-10, Hafeez Centre, Phone, 85000, 12, 7, IMG_20261210_1432\n2026-12-02, Imtiaz, Groceries, 14350\n" +
                "2026-01-20, Dawlance shop, Refrigerator, 165000, 12, 0, IMG_20260120_1810\n2025-03-05, Haier outlet, Washing machine, 72000, 24\n" +
                "2026-11-28, Outfitters, Jacket, 6500, 0, 14",
            help = "Take a photo of each receipt with your camera, then write its file name here so you can find it later. Amounts without commas."),
        Field("today", "Today", FieldType.DATE, Dates.today()),
        Field("soon", "Warn me this many days before a warranty ends", default = "60"),
        Field("search", "Search shop, item or photo", FieldType.TEXT, ""),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val soon = Num.parseInt(v["soon"], "Warning days", min = 0, max = 365)
    val all = parseReceipts(v["receipts"], today)
    if (all.isEmpty()) fail("Add your first receipt: date, shop, item, amount.")
    val q = v["search"].orEmpty().trim().lowercase()
    val shown = if (q.isEmpty()) all else all.filter { "${it.shop} ${it.item} ${it.photo}".lowercase().contains(q) }
    val active = all.filter { r -> r.warrantyEnds?.let { !it.isBefore(today) } == true }
    val ending = active.filter { ChronoUnit.DAYS.between(today, it.warrantyEnds) <= soon }.sortedBy { it.warrantyEnds }
    val returns = all.filter { r -> r.returnBy?.let { !it.isBefore(today) } == true }.sortedBy { it.returnBy }
    val month = YearMonth.from(today)
    fun left(d: LocalDate) = ChronoUnit.DAYS.between(today, d).let { when (it) { 0L -> "today"; 1L -> "tomorrow"; else -> "in $it days" } }
    Output(
        items = listOf(
            "Receipts kept" to "${all.size}, ${rs(all.sumOf { it.amount })} in all",
            "Spent this month" to rs(all.filter { YearMonth.from(it.date) == month }.sumOf { it.amount }),
            "Under warranty" to "${active.size} items worth ${rs(active.sumOf { it.amount })}",
            "Warranty ending soon" to ending.joinToString(", ") { "${it.item} (${left(it.warrantyEnds!!)})" }.ifEmpty { "None in the next $soon days" },
            "Can still return" to returns.joinToString(", ") { "${it.item} by ${it.returnBy} (${left(it.returnBy!!)})" }.ifEmpty { "Nothing" },
            "Search" to if (q.isEmpty()) "Showing all" else "${shown.size} match${if (shown.size == 1) "" else "es"}, ${rs(shown.sumOf { it.amount })}",
        ),
        columns = listOf("Date", "Shop", "Item", "Rs", "Warranty", "Return by", "Photo"),
        rows = shown.map { r ->
            listOf(r.date.toString(), r.shop, r.item, Num.fmt(r.amount, 0),
                r.warrantyEnds?.let { if (it.isBefore(today)) "Ended $it" else "To $it" } ?: "None",
                r.returnBy?.let { if (it.isBefore(today)) "Closed" else it.toString() } ?: "—", r.photo.ifEmpty { "—" })
        },
        note = "This app cannot use the camera or store pictures: photograph each receipt with your phone's camera (thermal paper fades) and note the photo's name here. " +
            "Warranty and return days are counted from the purchase date; check the shop's own terms.",
    )
}
