package com.smallapps.inventorymobile

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.temporal.ChronoUnit
import kotlin.math.ceil
import kotlin.math.floor

data class Item(val name: String, val start: Double, val reorderAt: Double, val cost: Double)
data class Move(val date: LocalDate, val item: String, val qty: Double, val line: Int)

/** Lines like "Sugar 1 kg, 40, 15, 150": item, stock at start, reorder at, cost price per unit. */
fun parseItems(text: String?): List<Item> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.fields(line, 4)
        if (p.size != 4 || p[0].isEmpty()) fail("Item line ${i + 1}: write item, stock at start, reorder at, cost price, like \"Sugar 1 kg, 40, 15, 150\".")
        Item(p[0], Num.parse(p[1], "Stock on item line ${i + 1}", min = 0.0, max = 1e9),
            Num.parse(p[2], "Reorder level on item line ${i + 1}", min = 0.0, max = 1e9),
            Num.parse(p[3], "Cost price on item line ${i + 1}", min = 0.0, max = 1e9))
    }
    if (out.isEmpty()) fail("Add at least one item.")
    out.groupBy { it.name.lowercase() }.values.firstOrNull { it.size > 1 }?.let { fail("${it[0].name} is listed twice. Give each item one line.") }
    return out
}

/** Lines like "2026-12-05, Sugar 1 kg, -12": + is stock received, - is stock sold or used. */
fun parseMoves(text: String?, items: List<Item>, today: LocalDate): List<Move> =
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.fields(line, 3)
        if (p.size != 3 || (!p[2].startsWith("+") && !p[2].startsWith("-")))
            fail("Stock line ${i + 1}: write date, item, +received or -sold, like \"2026-12-05, Sugar 1 kg, -12\".")
        val d = Dates.parse(p[0], "the date on stock line ${i + 1}")
        if (d.isAfter(today)) fail("Stock line ${i + 1}: the date is after today.")
        val item = items.firstOrNull { it.name.equals(p[1], true) } ?: fail("Stock line ${i + 1}: \"${p[1]}\" is not in your item list.")
        val n = Num.parse(p[2].drop(1), "Quantity on stock line ${i + 1}", positive = true, max = 1e9)
        Move(d, item.name, if (p[2].startsWith("-")) -n else n, i + 1)
    }

data class StockRow(val item: Item, val stock: Double, val avg: Double, val daysLeft: Long?, val order: Double, val status: String)

fun stockRows(items: List<Item>, moves: List<Move>, today: LocalDate, window: Int, cover: Int): List<StockRow> = items.map { item ->
    // Within one day, stock received is counted before stock sold, whatever order the lines were typed in.
    val mine = moves.filter { m -> m.item == item.name }.sortedWith(compareBy<Move> { m -> m.date }.thenBy { m -> if (m.qty > 0) 0 else 1 }.thenBy { m -> m.line })
    var stock = item.start
    mine.forEach { m ->
        stock += m.qty
        if (stock < -1e-9) fail("Stock line ${m.line}: that takes ${item.name} below zero. Check the start stock or add the stock you received first.")
    }
    if (stock < 1e-9) stock = 0.0
    val sold = -mine.filter { m -> m.qty < 0 && ChronoUnit.DAYS.between(m.date, today) < window }.sumOf { m -> m.qty }
    val avg = sold / window
    val daysLeft = if (sold > 0) floor(stock * window / sold + 1e-9).toLong() else null
    val low = stock <= item.reorderAt + 1e-9
    // Order up to: what sells in the cover period plus the reorder level kept as a safety stock.
    val order = if (low) maxOf(0.0, ceil(sold * cover / window - 1e-9) + item.reorderAt - stock) else 0.0
    val status = when { stock == 0.0 -> "Out of stock"; low -> "Low, reorder"; else -> "OK" }
    StockRow(item, stock, avg, daysLeft, order, status)
}.sortedWith(compareBy<StockRow> { if (it.status == "OK") 1 else 0 }.thenBy { if (it.stock == 0.0) 0 else 1 }.thenBy { it.daysLeft ?: Long.MAX_VALUE })

fun buildSpec() = AppSpec(
    title = "Inventory (mobile)",
    tagline = "Stock with low alerts",
    fields = listOf(
        Field("items", "Items: name, stock at start, reorder at, cost price", FieldType.MULTILINE,
            "Sugar 1 kg, 40, 15, 150\nCooking oil 1 L, 24, 10, 560\nTea 190 g, 30, 12, 380\nRice 5 kg, 8, 5, 1600\nSoap, 60, 20, 95",
            help = "Put the unit in the name (1 kg pack, carton, piece). Reorder at is the stock level that should trigger a new order."),
        Field("moves", "Stock in and out: date, item, +received / -sold", FieldType.MULTILINE,
            "2026-12-01, Sugar 1 kg, -10\n2026-12-05, Sugar 1 kg, -12\n2026-12-10, Sugar 1 kg, +20\n2026-12-14, Sugar 1 kg, -25\n" +
                "2026-12-03, Cooking oil 1 L, -6\n2026-12-12, Cooking oil 1 L, -9\n2026-12-08, Tea 190 g, -10\n2026-12-15, Rice 5 kg, -8\n2026-12-02, Soap, -15"),
        Field("window", "Average sales over the last (days)", default = "14"),
        Field("cover", "Order enough to last (days)", default = "14"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val items = parseItems(v["items"])
    val moves = parseMoves(v["moves"], items, today)
    val window = Num.parseInt(v["window"], "Days for the average", min = 1, max = 365)
    val cover = Num.parseInt(v["cover"], "Days to order for", min = 1, max = 365)
    val rows = stockRows(items, moves, today, window, cover)
    val need = rows.filter { it.status != "OK" }
    val usedValue = rows.sumOf { it.avg * window * it.item.cost }
    Output(
        items = listOf(
            "Need reordering" to if (need.isEmpty()) "None, all items above their reorder level" else "${need.size} of ${rows.size}: ${need.joinToString(", ") { it.item.name }}",
            "Out of stock" to rows.filter { it.stock == 0.0 }.joinToString(", ") { it.item.name }.ifEmpty { "None" },
            "Stock value at cost" to Num.fmt(rows.sumOf { it.stock * it.item.cost }, 0),
            "Cost of the suggested order" to Num.fmt(rows.sumOf { it.order * it.item.cost }, 0),
            "Sold or used in the last $window days (at cost)" to Num.fmt(usedValue, 0),
        ),
        columns = listOf("Item", "In stock", "Reorder at", "Sold per day", "Days left", "Order", "Status"),
        rows = rows.map {
            listOf(it.item.name, Num.fmtSmart(Num.round(it.stock, 3)), Num.fmtSmart(it.item.reorderAt), Num.fmtSmart(Num.round(it.avg, 2)),
                it.daysLeft?.toString() ?: "No recent sales", if (it.order > 0) Num.fmtSmart(Num.round(it.order, 3)) else "—", it.status)
        },
        note = "Days left = stock ÷ average daily sales over the last $window days. Suggested order = expected sales for $cover days + the reorder level − stock now, " +
            "for items at or below their reorder level. Alerts show here when you open the app; it does not send notifications.",
    )
}
