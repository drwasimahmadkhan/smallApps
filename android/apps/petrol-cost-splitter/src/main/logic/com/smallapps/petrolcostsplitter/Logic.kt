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
    ),
) { v ->
    val s = split(
        Num.parse(v["km"], "Distance", positive = true), Num.parse(v["avg"], "Car average", positive = true),
        Num.parse(v["price"], "Petrol price", positive = true), Num.parse(v["extras"]?.ifBlank { "0" }, "Tolls and parking", min = 0.0),
        Num.parseInt(v["riders"], "Passengers", min = 0, max = 50), v["driver"] == "true",
    )
    Output(items = listOf("Each person pays" to Num.fmt(s.each), "Total cost" to Num.fmt(s.total), "Petrol used" to Num.fmt(s.litres) + " litres"))
}
