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
        Field("price", "Fuel price per litre", default = "265"),
    ),
) { v ->
    val km = Num.parse(v["km"], "Distance", positive = true, max = 50000.0)
    val p = plan(km, Num.parse(v["avg"], "Average", min = 1.0, max = 100.0), Num.parse(v["tank"], "Tank size", min = 5.0, max = 500.0),
        Num.parse(v["start"], "Start"), Num.parse(v["reserve"], "Reserve"), Num.parse(v["price"], "Price", min = 0.0))
    Output(
        items = listOf("Fuel stops" to "${p.stops}", "Fuel needed" to "${Num.fmt(p.litres, 1)} L", "Fuel cost" to Num.fmt(p.cost, 0),
            "Refill at least every" to "${Num.fmt(p.stopEvery, 0)} km"),
        note = "Hills, AC, traffic and heavy loads lower the average. On long empty roads, fill up when you can.",
    )
}
