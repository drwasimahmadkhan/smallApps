package com.smallapps.nightlight

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.util.Locale
import kotlin.math.ln
import kotlin.math.pow

data class Rgb(val r: Int, val g: Int, val b: Int) {
    /** Android colour int, fully opaque. */
    fun argb(): Int = (0xFF shl 24) or (r shl 16) or (g shl 8) or b
    fun hex(): String = String.format(Locale.US, "#%02X%02X%02X", r, g, b)
}

/**
 * The colour of light at a colour temperature, using Tanner Helland's widely used fit to the blackbody
 * colour table (good from 1,000 K to 40,000 K). 2,700 K gives 255, 167, 87; 6,500 K gives 255, 254, 250.
 */
fun kelvinRgb(kelvin: Double): Rgb {
    val t = kelvin / 100
    fun c(x: Double) = Math.round(x).toInt().coerceIn(0, 255)
    val r = if (t <= 66) 255.0 else 329.698727446 * (t - 60).pow(-0.1332047592)
    val g = if (t <= 66) 99.4708025861 * ln(t) - 161.1195681661 else 288.1221695283 * (t - 60).pow(-0.0755148492)
    val b = when { t >= 66 -> 255.0; t <= 19 -> 0.0; else -> 138.5177312231 * ln(t - 10) - 305.0447927307 }
    return Rgb(c(r), c(g), c(b))
}

data class Colour(val label: String, val kelvin: Double?)

/** Deep red has no temperature (kelvin null); the last entry uses the typed temperature. */
val COLOURS = listOf(
    Colour("Deep red", null), Colour("Candle 1,900 K", 1900.0), Colour("Warm white 2,700 K", 2700.0),
    Colour("Soft white 3,500 K", 3500.0), Colour("Daylight 6,500 K", 6500.0), Colour("My own colour temperature below", -1.0),
)

val DEEP_RED = Rgb(255, 0, 0)

/** What the light shows: its colour, screen brightness (1-100 %) and minutes until it turns off. */
data class Light(val name: String, val rgb: Rgb, val brightness: Int, val minutes: Int)

/** Reads the light from the form (also used by the light on the screen). */
fun light(v: Map<String, String>): Light {
    val c = COLOURS.firstOrNull { it.label == v["colour"] } ?: COLOURS[0]
    val rgb = when {
        c.kelvin == null -> DEEP_RED
        c.kelvin > 0 -> kelvinRgb(c.kelvin)
        else -> kelvinRgb(Num.parse(v["kelvin"], "Own colour temperature", min = 1000.0, max = 10000.0))
    }
    val name = if (c.kelvin != null && c.kelvin < 0) "${Num.fmt(Num.parse(v["kelvin"], "Own colour temperature"), 0)} K" else c.label
    return Light(name, rgb, Num.parseInt(v["brightness"], "Brightness", min = 1, max = 100),
        Num.parseInt(v["minutes"], "Minutes until it turns off", min = 1, max = 480))
}

/** Window brightness for the screen (0.01 to 1; Android treats a value below 0 as "use the phone's setting"). */
fun windowBrightness(percent: Int): Float = (percent / 100f).coerceIn(0.01f, 1f)

/** "22:00" -> minutes after midnight. */
fun parseTime(s: String?, label: String): Int {
    val m = Regex("""^(\d{1,2})[:.](\d{2})$""").matchEntire(s.orEmpty().trim())
        ?: fail("Enter $label as HH:MM in 24-hour time, like 22:00.")
    val h = m.groupValues[1].toInt(); val min = m.groupValues[2].toInt()
    if (h > 23 || min > 59) fail("${label.replaceFirstChar { it.uppercase() }} is not a real time. Use 00:00 to 23:59.")
    return h * 60 + min
}

fun clockTime(min: Int): String {
    val t = String.format(Locale.US, "%02d:%02d", (min % 1440) / 60, min % 60)
    return if (min >= 1440) "$t (next day)" else t
}

/** 90 -> "1 h 30 min". */
fun hm(min: Long): String = when { min < 60 -> "$min min"; min % 60 == 0L -> "${min / 60} h"; else -> "${min / 60} h ${min % 60} min" }

fun buildSpec() = AppSpec(
    title = "Night Light",
    tagline = "Dim screen light",
    fields = listOf(
        Field("colour", "Colour", FieldType.SELECT, COLOURS[2].label, COLOURS.map { it.label },
            help = "Lower K is warmer and has less blue. Deep red is the gentlest on eyes used to the dark."),
        Field("kelvin", "Own colour temperature (K, 1,000 to 10,000)", default = "2200"),
        Field("brightness", "Brightness (%)", default = "20"),
        Field("minutes", "Turn off after (minutes)", default = "30"),
        Field("start", "Light on at (HH:MM)", FieldType.TEXT, "22:00"),
        Field("battery", "Battery now (%)", default = "80"),
        Field("drain", "Battery used in an hour with the light on (%)", default = "5",
            help = "Example figure only: it depends on the phone and the brightness. Check your phone's battery screen after an hour with the light on."),
    ),
) { v ->
    val l = light(v)
    val start = parseTime(v["start"], "the start time")
    val battery = Num.parse(v["battery"], "Battery now", min = 1.0, max = 100.0)
    val drain = Num.parse(v["drain"], "Battery used in an hour", min = 0.1, max = 50.0)
    val hoursLeft = battery / drain
    val after = battery - drain * l.minutes / 60.0
    Output(
        items = listOf(
            "Light colour" to "${l.name}: RGB ${l.rgb.r}, ${l.rgb.g}, ${l.rgb.b} (${l.rgb.hex()}) at ${l.brightness}% brightness",
            "Turns off at" to "${clockTime(start + l.minutes)}, after ${hm(l.minutes.toLong())}",
            "Battery when it turns off" to if (after > 0) "About ${Num.fmtSmart(Num.round(after, 1))}%"
            else "Runs out first, after about ${hm(Math.round(hoursLeft * 60))}",
            "Battery would last" to "About ${hm(Math.round(hoursLeft * 60))} at ${Num.fmtSmart(drain)}% an hour",
            "Blue in the light" to "${l.rgb.b} of 255" + if (l.rgb.b < 255) " (daylight 6,500 K has 250)" else "",
        ),
        columns = listOf("Colour", "RGB", "Blue"),
        rows = COLOURS.dropLast(1).map { c ->
            val rgb = c.kelvin?.let { kelvinRgb(it) } ?: DEEP_RED
            listOf(c.label, "${rgb.r}, ${rgb.g}, ${rgb.b}", "${rgb.b}")
        },
        note = "Press Turn on above: the screen fills with the colour at the brightness you set, stays on for the minutes you chose, then goes back to normal so the phone can sleep. It works only while this app is open. Very low brightness may still look bright on some phones, whose screens cannot go lower.",
    )
}
