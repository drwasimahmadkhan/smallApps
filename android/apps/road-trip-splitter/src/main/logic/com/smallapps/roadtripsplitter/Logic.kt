package com.smallapps.roadtripsplitter

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

data class Rider(val name: String, val km: Double)

/** Fuel and tolls are shared by distance ridden; fixed costs (parking, driver tip) equally. */
fun shares(riders: List<Rider>, fuelPerKm: Double, tolls: Double, fixed: Double): List<Pair<String, Double>> {
    val totalKm = riders.sumOf { it.km }
    return riders.map { r -> r.name to (r.km * fuelPerKm + tolls * r.km / totalKm + fixed / riders.size) }
}

fun parseRiders(text: String?): List<Rider> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        if (p.size != 2) fail("Line ${i + 1}: write name, km ridden.")
        Rider(p[0].ifEmpty { "Rider ${i + 1}" }, Num.parse(p[1], "km on line ${i + 1}", positive = true))
    }
    if (out.size < 2) fail("Add at least two riders.")
    return out
}

fun buildSpec() = AppSpec(
    title = "Road Trip Splitter",
    tagline = "Share costs among riders",
    fields = listOf(
        Field("riders", "Riders: name, km ridden", FieldType.MULTILINE, "Ali, 380\nSara, 380\nUsman, 190", help = "Someone who got off halfway pays for the km they rode."),
        Field("avg", "Car average (km per litre)", default = "13"),
        Field("price", "Fuel price per litre", default = "265"),
        Field("tolls", "Tolls (shared by distance)", default = "900"),
        Field("fixed", "Other shared costs (split equally)", default = "600"),
    ),
) { v ->
    val riders = parseRiders(v["riders"])
    val fuelPerKm = Num.parse(v["price"], "Price", min = 0.0) / Num.parse(v["avg"], "Average", min = 1.0, max = 100.0)
    val s = shares(riders, fuelPerKm, Num.parse(v["tolls"].orEmpty().ifBlank { "0" }, "Tolls", min = 0.0), Num.parse(v["fixed"].orEmpty().ifBlank { "0" }, "Other costs", min = 0.0))
    Output(items = listOf("Trip total" to Num.fmt(s.sumOf { it.second }, 0), "Fuel cost per km" to Num.fmt(fuelPerKm)),
        columns = listOf("Rider", "Pays"), rows = s.map { listOf(it.first, Num.fmt(it.second, 0)) },
        note = "Fuel is per km ridden, so it assumes the car runs the whole way. Round up so the driver isn't short.")
}
