package com.smallapps.unitconverter

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

data class Unit(val name: String, val factor: Double)

val CATEGORIES: Map<String, List<Unit>> = linkedMapOf(
    "Length" to listOf(Unit("Metres", 1.0), Unit("Kilometres", 1000.0), Unit("Centimetres", 0.01), Unit("Millimetres", 0.001), Unit("Inches", 0.0254), Unit("Feet", 0.3048), Unit("Yards (gaz)", 0.9144), Unit("Miles", 1609.344)),
    "Weight" to listOf(Unit("Kilograms", 1000.0), Unit("Grams", 1.0), Unit("Pounds", 453.59237), Unit("Ounces", 28.349523125), Unit("Tola", 11.6638038), Unit("Seer", 933.104304), Unit("Maund", 37324.17216)),
    "Area" to listOf(Unit("Square feet", 0.09290304), Unit("Square metres", 1.0), Unit("Square yards", 0.83612736), Unit("Marla (225 sq ft)", 20.903184), Unit("Kanal (4,500 sq ft)", 418.06368), Unit("Marla (272.25 sq ft)", 25.29285264), Unit("Kanal (5,445 sq ft)", 505.8570528), Unit("Acres", 4046.8564224), Unit("Hectares", 10000.0)),
    "Volume" to listOf(Unit("Litres", 1.0), Unit("Millilitres", 0.001), Unit("US gallons", 3.785411784), Unit("UK gallons", 4.54609), Unit("Cups (250 ml)", 0.25), Unit("Cubic metres", 1000.0)),
    "Speed" to listOf(Unit("km/h", 1 / 3.6), Unit("mph", 0.44704), Unit("m/s", 1.0), Unit("Knots", 1852.0 / 3600)),
    "Temperature" to listOf(Unit("Celsius", 1.0), Unit("Fahrenheit", 1.0), Unit("Kelvin", 1.0)),
    "Data" to listOf(Unit("Bytes", 1.0), Unit("KB", 1e3), Unit("MB", 1e6), Unit("GB", 1e9), Unit("TB", 1e12), Unit("KiB", 1024.0), Unit("MiB", 1048576.0), Unit("GiB", 1073741824.0)),
)

/** Temperatures have an offset, so they go through Celsius instead of a factor. */
fun temperature(value: Double, from: String): List<Pair<String, Double>> {
    val c = when (from) { "Fahrenheit" -> (value - 32) * 5 / 9; "Kelvin" -> value - 273.15; else -> value }
    if (c < -273.15 - 1e-9) fail("That is below absolute zero (-273.15 °C).")
    return listOf("Celsius" to c, "Fahrenheit" to c * 9 / 5 + 32, "Kelvin" to c + 273.15)
}

fun convert(category: String, value: Double, from: String): List<Pair<String, Double>> {
    val units = CATEGORIES[category] ?: fail("Choose a category.")
    val f = units.firstOrNull { it.name == from } ?: fail("\"$from\" is not a ${category.lowercase()} unit. Pick one from the list.")
    if (category == "Temperature") return temperature(value, from)
    if (value < 0) fail("Enter a value of 0 or more.")
    val base = value * f.factor
    return units.map { it.name to base / it.factor }
}

/** Very small or very large results keep 4 significant digits instead of rounding to 0. */
fun show(x: Double): String = if (x != 0.0 && (Math.abs(x) < 1e-4 || Math.abs(x) >= 1e15)) String.format(java.util.Locale.US, "%.4g", x) else Num.fmtSmart(x, 6)

/** Every unit as "Category · Unit", so one list picks both and can never mismatch. */
val CHOICES = CATEGORIES.flatMap { (c, us) -> us.map { "$c · ${it.name}" } }

const val ALL = "All units of that kind"

fun buildSpec() = AppSpec(
    title = "Unit Converter",
    tagline = "Length, weight, area and more",
    fields = listOf(
        Field("value", "Value", default = "1"),
        Field("from", "Convert from", FieldType.SELECT, CHOICES[0], CHOICES),
        Field("to", "Convert to", FieldType.SELECT, ALL, listOf(ALL) + CHOICES),
    ),
) { v ->
    val pick = v["from"]?.takeIf { it in CHOICES } ?: fail("Pick a unit to convert from.")
    val cat = pick.substringBefore(" · ")
    val unit = pick.substringAfter(" · ")
    val target = v["to"] ?: ALL
    if (target != ALL && target !in CHOICES) fail("Pick a unit to convert to.")
    if (target != ALL && target.substringBefore(" · ") != cat) fail("${unit} is a ${cat.lowercase()} unit, so convert it to another ${cat.lowercase()} unit, not ${target.substringAfter(" · ")}.")
    val value = Num.parse(v["value"], "Value", min = -1e15, max = 1e15)
    val rows = convert(cat, value, unit)
    val toUnit = target.substringAfter(" · ")
    val head = if (target == ALL) emptyList() else listOf("${Num.fmtSmart(value)} $unit" to "${show(rows.first { it.first == toUnit }.second)} $toUnit")
    Output(items = head + rows.filter { it.first != unit && it.first != toUnit }.map { it.first to show(it.second) },
        note = "Land units differ by area: a marla is 225 sq ft in most housing societies and 272.25 sq ft in older revenue records, so both are listed. Check which one your papers use.")
}
