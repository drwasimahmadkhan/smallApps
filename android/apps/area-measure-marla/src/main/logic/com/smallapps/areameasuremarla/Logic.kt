package com.smallapps.areameasuremarla

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

/**
 * Square feet per unit. A kanal is 20 marla. An acre is always 43,560 sq ft, which is exactly 8 kanal only with the
 * revenue marla of 272.25 sq ft (a 225 sq ft marla makes 8 kanal = 36,000 sq ft, not an acre).
 */
fun units(marla: Double) = linkedMapOf(
    "Square feet" to 1.0, "Square yards (gaz)" to 9.0, "Square metres" to 10.763910416709722, "Marla" to marla, "Kanal" to marla * 20,
    "Acre (43,560 sq ft)" to 43560.0, "Hectare" to 107639.10416709722,
)

private val GROUPED = Regex("""^\d{1,3}((,\d{3})+|(,\d{2})*,\d{3})(\.\d+)?$""")

/** Like Num.parse, but "30,5" is refused instead of being read as 305; 1,800 and 1,00,000 are fine. */
fun num(s: String?, label: String, min: Double? = null, max: Double? = null, positive: Boolean = false): Double {
    val t = s.orEmpty().trim()
    if (t.contains(",") && !GROUPED.matches(t)) fail("$label: \"$t\" is not a number. Use a dot for decimals, like 30.5.")
    return Num.parse(t, label, min = min, max = max, positive = positive)
}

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
    val byArea = !v["value"].isNullOrBlank()
    val res: Map<String, Double>
    val from: String
    if (byArea) {
        val a = num(v["value"], "Area", min = 0.0, max = 1e9)
        val unit = v["from"]?.takeIf { it in units(marla) } ?: fail("Pick the unit of the area.")
        res = convert(a, unit, marla); from = "${Num.fmtSmart(a, 4)} ${unit.substringBefore(" (").lowercase()}"
    } else {
        if (v["len"].isNullOrBlank() || v["wid"].isNullOrBlank()) fail("Enter the plot's length and width in feet, or an area below.")
        val l = num(v["len"], "Length", positive = true, max = 1e5); val w = num(v["wid"], "Width", positive = true, max = 1e5)
        res = convert(l * w, "Square feet", marla); from = "${Num.fmtSmart(l, 2)} x ${Num.fmtSmart(w, 2)} ft plot"
    }
    Output(
        items = listOf("Marla" to Num.fmtSmart(res["Marla"]!!, 3), "Kanal" to Num.fmtSmart(res["Kanal"]!!, 3), "Square feet" to Num.fmtSmart(res["Square feet"]!!, 2),
            "Worked out from" to from + ", marla of ${Num.fmtSmart(marla)} sq ft"),
        columns = listOf("Unit", "Value"), rows = res.map { listOf(it.key, Num.fmtSmart(it.value, 4)) },
        note = "Marla size differs between schemes and the revenue record. Check the size used in your plot's papers.",
    )
}
