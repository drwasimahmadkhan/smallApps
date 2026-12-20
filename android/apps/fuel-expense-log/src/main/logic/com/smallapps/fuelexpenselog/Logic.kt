package com.smallapps.fuelexpenselog

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.LocalDate

data class Fill(val date: LocalDate, val odo: Double, val litres: Double, val price: Double?)

/** Lines like "2026-12-01, 45200, 35, 265" (date, odometer km, litres, price per litre optional). Fill the tank fully each time. */
fun parseFills(text: String?): List<Fill> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.fields(line, 3..4)
        if (p.size !in 3..4) fail("Line ${i + 1}: write date, odometer, litres (and price per litre).")
        Fill(Dates.parse(p[0], "the date on line ${i + 1}"), Num.parse(p[1], "Odometer on line ${i + 1}", min = 0.0, max = 1e7),
            Num.parse(p[2], "Litres on line ${i + 1}", positive = true, max = 1000.0), p.getOrNull(3)?.let { Num.parse(it, "Price on line ${i + 1}", positive = true, max = 1e5) })
    }.sortedBy { it.odo }
    if (out.size < 2) fail("Add at least two fill-ups.")
    out.zipWithNext().forEach { (a, b) ->
        if (b.odo == a.odo) fail("Two fill-ups have the same odometer reading.")
        if (b.date.isBefore(a.date)) fail("The fill-up on ${b.date} has a higher odometer reading than the one on ${a.date}. Check the dates and readings.")
    }
    return out
}

fun buildSpec() = AppSpec(
    title = "Fuel Expense Log",
    tagline = "Fill-ups and mileage",
    fields = listOf(
        Field("fills", "Fill-ups: date, odometer km, litres, price per litre", FieldType.MULTILINE,
            "2026-11-02, 45200, 30, 262\n2026-11-16, 45620, 32, 265\n2026-12-01, 46010, 29, 268"),
        Field("price", "Petrol price now (Rs per litre, optional)", default = "268", help = "Used to estimate what driving costs at today's rate."),
        Field("monthly", "Km you drive in a month (optional)", default = "1200"),
    ),
) { v ->
    val f = parseFills(v["fills"])
    val legs = f.zipWithNext().map { (a, b) -> Triple(b, b.odo - a.odo, (b.odo - a.odo) / b.litres) }
    val km = f.last().odo - f.first().odo
    val litres = f.drop(1).sumOf { it.litres }
    val spent = f.filter { it.price != null }.sumOf { it.litres * it.price!! }
    val legCost = f.drop(1).takeIf { l -> l.all { it.price != null } }?.sumOf { it.litres * it.price!! }
    val price = v["price"]?.takeIf { it.isNotBlank() }?.let { Num.parse(it, "Petrol price now", positive = true, max = 1e5) }
    val monthly = v["monthly"]?.takeIf { it.isNotBlank() }?.let { Num.parse(it, "Km a month", min = 0.0, max = 100000.0) }
    val perKmNow = price?.let { it * litres / km }
    Output(
        items = listOf("Average" to "${Num.fmt(km / litres, 1)} km/L (${Num.fmt(litres / km * 100, 1)} L/100 km)", "Distance" to "${Num.fmtSmart(km)} km",
            "Last fill-up" to "${Num.fmt(legs.last().third, 1)} km/L", (if (f.all { it.price != null }) "Total spent" else "Spent on fill-ups with a price") to "Rs ${Num.fmt(spent)}") +
            (if (legCost != null) listOf("Cost per km" to "Rs ${Num.fmt(legCost / km)}") else emptyList()) +
            (if (perKmNow != null) listOf("Cost per km at today's price" to "Rs ${Num.fmt(perKmNow)}") else emptyList()) +
            (if (perKmNow != null && monthly != null) listOf("Fuel for ${Num.fmtSmart(monthly)} km a month" to
                "Rs ${Num.fmt(perKmNow * monthly, 0)} (${Num.fmt(monthly * litres / km, 0)} L)") else emptyList()),
        columns = listOf("Date", "km", "Litres", "km/L"), rows = legs.map { (b, d, e) -> listOf(b.date.toString(), Num.fmtSmart(d), Num.fmtSmart(b.litres, 2), Num.fmt(e, 1)) },
        note = "Fill the tank to full each time. Mileage for a fill-up is the distance since the previous one divided by the litres it took.",
    )
}
