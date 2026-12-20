package com.smallapps.homeinventorymobile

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
import kotlin.math.pow

data class Valuable(val name: String, val room: String, val paid: Double, val bought: LocalDate, val rate: Double?, val proof: String)

/** Lines like "LED TV, Lounge, 145000, 2024-12-16, serial 0A7Z3CNX, receipt". A "10%" adds this item's own yearly loss of value. */
fun parseItems(text: String?, today: LocalDate): List<Valuable> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add a valuable, like \"LED TV, Lounge, 145000, 2024-12-16, receipt\".")
    if (lines.size > 500) fail("Keep the list to 500 items or fewer.")
    return lines.mapIndexed { i, line ->
        val n = i + 1
        val p = Rows.fields(line)
        if (p.size < 4 || p[0].isEmpty() || p[1].isEmpty()) fail("Line $n: write item, room, price paid, date bought, like \"LED TV, Lounge, 145000, 2024-12-16\".")
        val paid = Num.parse(p[2], "Price on line $n", positive = true, max = 1e11)
        val bought = Dates.parse(p[3], "the date bought on line $n")
        if (bought.isAfter(today)) fail("Line $n: the date bought ${p[3]} is after today.")
        var rate: Double? = null
        val notes = mutableListOf<String>()
        for (x in p.drop(4).filter { it.isNotEmpty() }) {
            if (x.endsWith("%")) {
                if (rate != null) fail("Line $n: give the yearly loss of value (%) only once.")
                rate = Num.parse(x.dropLast(1), "Yearly loss of value on line $n", min = 0.0, max = 100.0)
            } else notes += x
        }
        Valuable(p[0], p[1], paid, bought, rate, notes.joinToString(", "))
    }
}

/** Value now after losing [rate]% of its value each year (reducing balance), counted in whole months since purchase. */
fun worthNow(paid: Double, rate: Double, bought: LocalDate, today: LocalDate): Double =
    paid * (1 - rate / 100).pow(ChronoUnit.MONTHS.between(bought, today) / 12.0)

private fun rs(x: Double) = "Rs " + Num.fmt(x, 0)

fun buildSpec() = AppSpec(
    title = "Home Inventory (mobile)",
    tagline = "Valuables list",
    fields = listOf(
        Field("list", "Valuables: item, room, price paid, date bought, proof / serial", FieldType.MULTILINE,
            "LED TV 55 inch, Lounge, 145000, 2024-12-16, serial 0A7Z3CNX, receipt\nRefrigerator, Kitchen, 120000, 2023-12-01, receipt\n" +
                "Gold set (2 tola), Bedroom, 900000, 2022-05-01, 0%, jeweller bill\nLaptop, Study, 180000, 2025-12-16, 25%\n" +
                "Split AC 1.5 ton, Bedroom, 165000, 2025-06-16, serial GR-2231\nMotorcycle 125, Porch, 230000, 2024-12-16, 15%, registration book",
            help = "Add \"0%\" for gold or anything that does not lose value, or another % for that item. Any other note is kept as proof (receipt, serial, bill)."),
        Field("rate", "Yearly loss of value for other items (%)", default = "10"),
        Field("insured", "Home contents insurance cover (Rs, 0 if none)", default = "1200000"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val list = parseItems(v["list"], today)
    val rate = Num.parse(v["rate"], "Yearly loss of value", min = 0.0, max = 100.0)
    val insured = Num.parse(v["insured"], "Insurance cover", min = 0.0, max = 1e12)
    val worth = list.map { it to worthNow(it.paid, it.rate ?: rate, it.bought, today) }.sortedByDescending { it.second }
    val total = worth.sumOf { it.second }
    val rooms = worth.groupBy { it.first.room.lowercase() }.map { (_, w) -> w[0].first.room to w.sumOf { it.second } }.sortedByDescending { it.second }
    val noProof = list.filter { it.proof.isEmpty() }
    Output(
        items = listOf(
            "Worth now (estimate)" to rs(total),
            "Paid in total" to "${rs(list.sumOf { it.paid })} for ${list.size} ${if (list.size == 1) "item" else "items"}",
            "Insurance" to when {
                insured == 0.0 -> "Not insured"
                insured + 0.5 >= total -> "Covered, with ${rs(insured - total)} to spare"
                else -> "Short by ${rs(total - insured)}"
            },
            "By room" to rooms.joinToString(", ") { "${it.first} ${Num.fmt(it.second, 0)}" },
            "No receipt or serial noted" to noProof.joinToString(", ") { it.name }.ifEmpty { "None" },
        ),
        columns = listOf("Item", "Room", "Bought", "Paid", "Worth now", "Proof"),
        rows = worth.map { (it, w) -> listOf(it.name, it.room, it.bought.toString(), Num.fmt(it.paid, 0), Num.fmt(w, 0), it.proof.ifEmpty { "—" }) },
        note = "Worth now is a rough guide: each item loses its yearly % of value on what is left, counted in whole months. Keep photos and receipts for an insurance or police claim.",
    )
}
