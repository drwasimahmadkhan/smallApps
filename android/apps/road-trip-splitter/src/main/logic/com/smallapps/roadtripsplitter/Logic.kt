package com.smallapps.roadtripsplitter

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail

data class Rider(val name: String, val km: Double)

/**
 * Everyone starts together; the car drives as far as the longest rider. Each stretch of road costs its fuel
 * plus its share of the tolls (spread evenly along the route), split among the riders still in the car.
 * Fixed costs (parking, driver tip) are split equally.
 */
fun shares(riders: List<Rider>, fuelPerKm: Double, tolls: Double, fixed: Double): List<Pair<String, Double>> {
    val route = riders.maxOf { it.km }
    val perKm = fuelPerKm + tolls / route
    val owe = DoubleArray(riders.size) { fixed / riders.size }
    var from = 0.0
    for (to in riders.map { it.km }.distinct().sorted()) {
        val on = riders.indices.filter { riders[it].km >= to }
        on.forEach { owe[it] += (to - from) * perKm / on.size }
        from = to
    }
    return riders.mapIndexed { i, r -> r.name to owe[i] }
}

fun parseRiders(text: String?): List<Rider> {
    val out = text.orEmpty().lines().withIndex().filter { it.value.isNotBlank() }.map { (i, line) ->
        val p = Rows.fields(line.trim(), 2)
        if (p.size != 2) fail("Line ${i + 1}: write name, km ridden, like \"Ali, 380\".")
        Rider(p[0].ifEmpty { "Rider ${i + 1}" }, Num.parse(p[1], "km on line ${i + 1}", positive = true, max = 50000.0))
    }
    if (out.size < 2) fail("Add at least two riders.")
    if (out.size > 50) fail("Add at most 50 riders.")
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
    val fuelPerKm = Num.parse(v["price"], "Price", min = 0.0, max = 1e5) / Num.parse(v["avg"], "Average", min = 1.0, max = 100.0)
    val s = shares(riders, fuelPerKm, Num.parse(v["tolls"].orEmpty().ifBlank { "0" }, "Tolls", min = 0.0, max = 1e9), Num.parse(v["fixed"].orEmpty().ifBlank { "0" }, "Other costs", min = 0.0, max = 1e9))
    val route = riders.maxOf { it.km }
    val total = s.sumOf { it.second }
    Output(items = listOf("Trip total" to Num.fmt(total, 0), "Fuel cost per km" to Num.fmt(fuelPerKm), "Car drives" to "${Num.fmtSmart(route, 1)} km",
            "Equal split would be" to Num.fmt(total / riders.size, 0)),
        columns = listOf("Rider", "Km", "Pays"), rows = riders.zip(s).map { (r, x) -> listOf(r.name, Num.fmtSmart(r.km, 1), Num.fmt(x.second, 0)) },
        note = "Everyone starts together and the car goes as far as the longest rider. Each stretch's fuel and tolls are split among the people in the car on it. Round up so the driver isn't short.")
}
