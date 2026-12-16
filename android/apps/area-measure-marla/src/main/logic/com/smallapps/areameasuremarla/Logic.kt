package com.smallapps.areameasuremarla

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

/** Square feet per unit. A kanal is 20 marla; a revenue acre is 8 kanal. */
fun units(marla: Double) = linkedMapOf(
    "Square feet" to 1.0, "Square yards (gaz)" to 9.0, "Square metres" to 10.763910416709722, "Marla" to marla, "Kanal" to marla * 20,
    "Acre (8 kanal)" to marla * 160, "Acre (43,560 sq ft)" to 43560.0, "Hectare" to 107639.10416709722,
)

fun convert(value: Double, from: String, marla: Double): Map<String, Double> {
    val u = units(marla); val sqft = value * (u[from] ?: fail("Pick a unit."))
    return u.mapValues { sqft / it.value }
}

val MARLA = linkedMapOf("225 sq ft (most housing schemes)" to 225.0, "250 sq ft (some schemes)" to 250.0, "272.25 sq ft (revenue record)" to 272.25)

fun buildSpec() = AppSpec(
    title = "Area Measure (Marla)",
    tagline = "Land area in local units",
    fields = listOf(
        Field("len", "Plot length (feet, optional)", default = "30"),
        Field("wid", "Plot width (feet, optional)", default = "60"),
        Field("value", "Or an area", default = ""),
        Field("from", "Area unit", FieldType.SELECT, "Marla", units(225.0).keys.toList()),
        Field("marla", "Marla size", FieldType.SELECT, MARLA.keys.first(), MARLA.keys.toList()),
    ),
) { v ->
    val marla = MARLA[v["marla"]] ?: 225.0
    val res = if (!v["value"].isNullOrBlank()) convert(Num.parse(v["value"], "Area", min = 0.0, max = 1e9), v["from"] ?: "Marla", marla)
    else convert(Num.parse(v["len"], "Length", positive = true, max = 1e5) * Num.parse(v["wid"], "Width", positive = true, max = 1e5), "Square feet", marla)
    Output(
        items = listOf("Marla" to Num.fmtSmart(res["Marla"]!!, 3), "Kanal" to Num.fmtSmart(res["Kanal"]!!, 3), "Square feet" to Num.fmtSmart(res["Square feet"]!!, 2)),
        columns = listOf("Unit", "Value"), rows = res.map { listOf(it.key, Num.fmtSmart(it.value, 4)) },
        note = "Marla size differs between schemes and the revenue record. Check the size used in your plot's papers.",
    )
}
