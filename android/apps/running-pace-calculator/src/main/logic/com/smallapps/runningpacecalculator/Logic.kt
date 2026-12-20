package com.smallapps.runningpacecalculator

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import com.smallapps.common.sentence

fun parseTime(s: String?, label: String): Double {
    val t = s?.trim() ?: ""
    if (!Regex("""^\d+(:\d{1,2}){0,2}$""").matches(t)) fail("Enter $label as h:mm:ss or mm:ss.")
    val p = t.split(":").map { it.toIntOrNull()?.takeIf { n -> n <= 100_000 } ?: fail("${sentence(label)} is too long.") }
    if (p.drop(1).any { it >= 60 }) fail("Minutes and seconds in $label must be below 60.")
    val sec = when (p.size) { 3 -> p[0] * 3600 + p[1] * 60 + p[2]; 2 -> p[0] * 60 + p[1]; else -> p[0] * 60 }
    if (sec <= 0) fail("${sentence(label)} must be more than zero.")
    if (sec > 1_000_000) fail("${sentence(label)} is too long.")
    return sec.toDouble()
}

fun hms(sec: Double): String {
    val s = Math.round(sec)
    val h = s / 3600; val m = s % 3600 / 60; val r = s % 60
    return if (h > 0) String.format(java.util.Locale.US, "%d:%02d:%02d", h, m, r) else String.format(java.util.Locale.US, "%d:%02d", m, r)
}

const val KM_PER_MILE = 1.609344

fun buildSpec() = AppSpec(
    title = "Running Pace Calculator",
    tagline = "Pace, time and distance",
    fields = listOf(
        Field("find", "Find", FieldType.SELECT, "Pace", listOf("Pace", "Time", "Distance")),
        Field("dist", "Distance (km)", default = "10"),
        Field("time", "Time (h:mm:ss, or mm:ss under an hour)", FieldType.TEXT, "55:00"),
        Field("pace", "Pace per km (mm:ss)", FieldType.TEXT, "5:30"),
    ),
) { v ->
    val km: Double
    val sec: Double
    when (v["find"]) {
        "Distance" -> { sec = parseTime(v["time"], "time"); km = sec / parseTime(v["pace"], "pace"); if (km > 1000) fail("That works out to more than 1,000 km. Check the time and pace.") }
        "Time" -> { km = Num.parse(v["dist"], "Distance", positive = true, max = 1000.0); sec = km * parseTime(v["pace"], "pace") }
        else -> { km = Num.parse(v["dist"], "Distance", positive = true, max = 1000.0); sec = parseTime(v["time"], "time") }
    }
    val perKm = sec / km
    Output(
        items = listOf(
            "Pace per km" to hms(perKm), "Pace per mile" to hms(perKm * KM_PER_MILE), "Time" to hms(sec),
            "Distance" to Num.fmt(km) + " km", "Speed" to Num.fmt(km / sec * 3600) + " km/h",
        ),
        columns = listOf("Race", "Predicted"),
        rows = listOf("5K" to 5.0, "10K" to 10.0, "Half marathon" to 21.0975, "Marathon" to 42.195)
            .map { (n, d) -> listOf(n, hms(sec * Math.pow(d / km, 1.06))) },
        note = "Race predictions use Riegel's formula, time × (new distance ÷ this distance)^1.06. They are rough guides, " +
            "less reliable far from the distance you ran, and assume you have trained for the longer race.",
    )
}
