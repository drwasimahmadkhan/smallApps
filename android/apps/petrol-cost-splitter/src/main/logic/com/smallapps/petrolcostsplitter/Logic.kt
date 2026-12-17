package com.smallapps.petrolcostsplitter

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

data class Split(val litres: Double, val fuelCost: Double, val total: Double, val each: Double)

fun split(km: Double, kmPerLitre: Double, price: Double, extras: Double, riders: Int, driverPays: Boolean): Split {
    val litres = km / kmPerLitre
    val fuel = litres * price
    val total = fuel + extras
    val payers = if (driverPays) riders + 1 else riders
    if (payers < 1) fail("At least one person must share the cost.")
    return Split(litres, fuel, total, total / payers)
}

fun buildSpec() = AppSpec(
    title = "Petrol Cost Splitter",
    tagline = "Share ride fuel costs",
    fields = listOf(
        Field("km", "Distance driven (km)", default = "60"),
        Field("avg", "Car average (km per litre)", default = "12"),
        Field("price", "Petrol price per litre", default = "265"),
        Field("extras", "Tolls and parking", default = "0"),
        Field("riders", "Passengers sharing", default = "3"),
        Field("driver", "Driver also pays a share", FieldType.CHECK, "true"),
        Field("round", "Round trip (double the distance)", FieldType.CHECK, "false"),
    ),
) { v ->
    val km = Num.parse(v["km"], "Distance", positive = true, max = 100_000.0) * (if (v["round"] == "true") 2 else 1)
    val s = split(
        km, Num.parse(v["avg"], "Car average", positive = true, max = 200.0),
        Num.parse(v["price"], "Petrol price", positive = true, max = 1e5), Num.parse(v["extras"]?.ifBlank { "0" }, "Tolls and parking", min = 0.0, max = 1e8),
        Num.parseInt(v["riders"], "Passengers", min = 0, max = 50), v["driver"] == "true",
    )
    val riders = Num.parseInt(v["riders"], "Passengers", min = 0, max = 50)
    // Shares are rounded up to whole rupees so the driver is never short; the few rupees over are shown.
    val rounded = Math.ceil(Num.round(s.each, 6))
    Output(items = listOf("Each person pays" to Num.fmt(s.each), "Each, rounded up to whole rupees" to Num.fmt(rounded, 0),
        "Driver collects from passengers" to Num.fmt(rounded * riders, 0),
        "Total cost" to Num.fmt(s.total), "Petrol used" to Num.fmt(s.litres) + " litres",
        "Distance counted" to Num.fmtSmart(km) + " km", "Fuel cost per km" to Num.fmt(s.fuelCost / km)),
        note = "Fuel cost uses your car's average; city traffic and air-conditioning use more petrol than highway driving.")
}
