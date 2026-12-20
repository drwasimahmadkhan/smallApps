package com.smallapps.fuelstopsplanner

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

data class FuelPlan(val litres: Double, val cost: Double, val stops: Int, val stopEvery: Double)

/** Stops are planned so you never run below the reserve. */
fun plan(km: Double, kmPerL: Double, tank: Double, startFull: Double, reservePct: Double, price: Double): FuelPlan {
    val litres = km / kmPerL
    val usable = tank * (1 - reservePct / 100) * kmPerL // km per full tank before reserve
    val firstLeg = (startFull / 100 * tank - tank * reservePct / 100).coerceAtLeast(0.0) * kmPerL
    val stops = if (km <= firstLeg) 0 else Math.ceil((km - firstLeg) / usable - 1e-9).toInt()
    return FuelPlan(litres, litres * price, stops, usable)
}

fun buildSpec() = AppSpec(
    title = "Fuel Stops Planner",
    tagline = "Fuel needed for a route",
    fields = listOf(
        Field("km", "Trip distance (km)", default = "1200"),
        Field("avg", "Car average (km per litre)", default = "13"),
        Field("tank", "Tank size (litres)", default = "40"),
        Field("start", "Tank at start (%)", FieldType.SELECT, "100", listOf("100", "75", "50", "25")),
        Field("reserve", "Keep in reserve (%)", FieldType.SELECT, "15", listOf("10", "15", "20", "25")),
        Field("price", "Fuel price per litre (Rs)", default = "265", help = "Example price; enter today's pump price."),
    ),
) { v ->
    val km = Num.parse(v["km"], "Distance", positive = true, max = 50000.0)
    val avg = Num.parse(v["avg"], "Car average", min = 1.0, max = 100.0)
    val tank = Num.parse(v["tank"], "Tank size", min = 5.0, max = 500.0)
    val start = Num.parse(v["start"], "Tank at start", min = 0.0, max = 100.0)
    val reserve = Num.parse(v["reserve"], "Reserve", min = 0.0, max = 90.0)
    val price = Num.parse(v["price"], "Fuel price", min = 0.0, max = 1e5)
    val p = plan(km, avg, tank, start, reserve, price)
    val firstLeg = ((start - reserve) / 100 * tank).coerceAtLeast(0.0) * avg
    val toBuy = (p.litres - (start - reserve).coerceAtLeast(0.0) / 100 * tank).coerceAtLeast(0.0)
    val shown = minOf(p.stops, 30)
    val stopsAt = (0 until shown).map { firstLeg + it * p.stopEvery }
    Output(
        items = listOf("Fuel stops" to "${p.stops}", "Fuel needed for the trip" to "${Num.fmt(p.litres, 1)} L", "Fuel cost for the trip" to Num.fmt(p.cost, 0),
            "Refill at least every" to "${Num.fmt(p.stopEvery, 0)} km",
            "First fill-up by" to if (p.stops == 0) "Not needed" else if (firstLeg <= 0.0) "Before you leave" else "km ${Num.fmt(firstLeg, 0)}",
            "Fuel to buy on the way (at least)" to "${Num.fmt(toBuy, 1)} L"),
        columns = if (p.stops > 0) listOf("Stop", "Latest at km") else emptyList(),
        rows = stopsAt.mapIndexed { i, k -> listOf("${i + 1}", if (k <= 0.0) "0 (before you leave)" else Num.fmt(k, 0)) },
        note = (if (p.stops > shown) "First $shown of ${p.stops} stops shown. " else "") +
            "Assumes you fill the tank to full at each stop. Hills, AC, traffic and heavy loads lower the average. On long empty roads, fill up when you can.",
    )
}
