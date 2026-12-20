package com.smallapps.speedometergps

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import kotlin.math.abs
import kotlin.math.asin
import kotlin.math.cos
import kotlin.math.sin
import kotlin.math.sqrt

// ----- Distance and speed -----

/** Mean Earth radius (IUGG), metres. */
const val EARTH_RADIUS_M = 6371008.8

/** Great-circle distance in metres between two points (haversine). */
fun distanceM(lat1: Double, lon1: Double, lat2: Double, lon2: Double): Double {
    val dp = Math.toRadians(lat2 - lat1)
    val dl = Math.toRadians(lon2 - lon1)
    val h = sin(dp / 2) * sin(dp / 2) + cos(Math.toRadians(lat1)) * cos(Math.toRadians(lat2)) * sin(dl / 2) * sin(dl / 2)
    return 2 * EARTH_RADIUS_M * asin(sqrt(h.coerceIn(0.0, 1.0)))
}

/** Speed units: metres per second times [factor]. 1 mile = 1,609.344 m; 1 nautical mile = 1,852 m. */
enum class Units(val label: String, val factor: Double) {
    KMH("km/h", 3.6), MPH("mph", 3600 / 1609.344), MS("m/s", 1.0), KNOTS("knots", 3600 / 1852.0);
}

/** One GPS reading: [timeMs] on a steady clock (not the phone's wall clock), speed and accuracy when the phone gives them. */
data class Fix(val lat: Double, val lon: Double, val timeMs: Long, val speedMps: Double? = null, val accuracyM: Double? = null)

/** Readings vaguer than this are not used: in a city canyon or indoors they can jump by hundreds of metres. */
const val MAX_ACCURACY_M = 50.0

/** Faster than this (360 km/h) is a GPS glitch for a road trip, not a speed. */
const val MAX_SPEED_MPS = 100.0

/** Below this (1.8 km/h) the phone is treated as standing still: GPS wanders by a few metres even then. */
const val MOVING_MPS = 0.5

/** Distance is added only in steps of at least this many metres (or the reading's accuracy, if larger). */
const val MIN_STEP_M = 5.0

/**
 * A trip measured from GPS readings while the screen is open. The speed shown is the phone's own Doppler
 * speed when it gives one; otherwise it is worked out from distance over time between places at least
 * [MIN_STEP_M] (or the accuracy, if larger) apart. Distance grows in those same steps, so GPS wander while
 * standing still does not add up, and a jump faster than [MAX_SPEED_MPS] is skipped.
 */
class Trip(var distanceM: Double = 0.0, var maxMps: Double = 0.0, var movingMs: Long = 0L) {
    private var last: Fix? = null
    private var anchor: Fix? = null
    private var fallbackMps = 0.0

    /** The current speed in m/s, or null when the reading is not usable (vague, out of order or impossible). */
    fun add(f: Fix): Double? {
        if (abs(f.lat) > 90 || abs(f.lon) > 180) return null
        if ((f.accuracyM ?: 0.0) > MAX_ACCURACY_M) return null
        val prev = last
        if (prev != null && f.timeMs <= prev.timeMs) return null
        val measured = f.speedMps?.takeIf { it >= 0 && !it.isNaN() }
        if (measured != null && measured > MAX_SPEED_MPS) return null
        val a = anchor
        if (a == null) anchor = f
        else {
            val step = distanceM(a.lat, a.lon, f.lat, f.lon)
            val span = (f.timeMs - a.timeMs) / 1000.0
            if (step >= maxOf(MIN_STEP_M, f.accuracyM ?: 0.0)) {
                if (step / span <= MAX_SPEED_MPS) { distanceM += step; fallbackMps = step / span }
                anchor = f // after a jump the trip carries on from the new place
            } else if (span > 10) fallbackMps = 0.0 // no real movement for 10 s: standing still
        }
        val speed = measured ?: fallbackMps
        if (prev != null && speed >= MOVING_MPS) movingMs += minOf(f.timeMs - prev.timeMs, 10_000L)
        if (speed > maxMps) maxMps = speed
        last = f
        return speed
    }

    /** Forget the last place (after a pause), so the gap is not counted as a straight line. */
    fun pause() { last = null; anchor = null; fallbackMps = 0.0 }

    /** Average speed while moving, m/s (0 before any movement). */
    val averageMps: Double get() = if (movingMs <= 0) 0.0 else distanceM / (movingMs / 1000.0)
}

// ----- The trip calculator -----

/** "4:30" (hours:minutes) or a plain number of minutes ("270"), as minutes. */
fun parseDuration(s: String?, label: String): Double {
    val t = s?.trim().orEmpty()
    val m = Regex("""^(\d{1,2}):([0-5]\d)$""").matchEntire(t)
    val minutes = if (m != null) m.groupValues[1].toInt() * 60.0 + m.groupValues[2].toInt()
    else if (':' in t) fail("Write ${label} as hours:minutes, like 4:30, or as minutes, like 270.")
    else Num.parse(t, label, max = 99 * 60.0)
    if (minutes <= 0) fail("${label.replaceFirstChar { it.uppercase() }} must be more than 0 minutes.")
    return minutes
}

/** "3 h 8 min", "45 min" (rounded to the minute). */
fun hm(minutes: Double): String {
    val m = Math.round(minutes)
    return if (m < 60) "$m min" else if (m % 60 == 0L) "${m / 60} h" else "${m / 60} h ${m % 60} min"
}

/** "0:42:05" for a running clock. */
fun clock(ms: Long): String {
    val s = ms / 1000
    return String.format(java.util.Locale.US, "%d:%02d:%02d", s / 3600, s / 60 % 60, s % 60)
}

private fun optional(v: String?, label: String): Double? =
    if (v.isNullOrBlank()) null else Num.parse(v, label, 1.0, 400.0)

fun units(v: Map<String, String>): Units = Units.values().firstOrNull { it.label == v["units"] } ?: fail("Choose the units for the live speed.")

fun buildSpec() = AppSpec(
    title = "Speedometer (GPS)",
    tagline = "Speed with GPS",
    fields = listOf(
        Field("units", "Live speed units", FieldType.SELECT, Units.KMH.label, Units.values().map { it.label }),
        Field("limit", "Speed limit (km/h)", default = "120",
            help = "The live speed turns red above it. 120 km/h is the car limit on Pakistan's motorways; check the signs on your road."),
        Field("distance", "Trip distance (km)", default = "375", help = "Lahore to Islamabad on the M-2 is about 375 km."),
        Field("time", "Trip time (h:mm, or minutes)", default = "4:30"),
        Field("dash", "To check your speedometer: it showed (km/h)", default = "100",
            help = "Optional. Read the car's speedometer and the live GPS speed above at the same moment, on a straight, level road at a steady speed."),
        Field("gps", "…and the GPS showed (km/h)", default = "95"),
    ),
) { v ->
    units(v)
    val limit = Num.parse(v["limit"], "the speed limit", 5.0, 300.0)
    val km = Num.parse(v["distance"], "the trip distance", positive = true, max = 20_000.0)
    val minutes = parseDuration(v["time"], "the trip time")
    val avg = km / (minutes / 60)
    if (avg > 1000) fail("That is ${Num.fmt(avg, 0)} km/h, faster than an airliner. Check the distance and time.")
    val dash = optional(v["dash"], "the speedometer reading")
    val gps = optional(v["gps"], "the GPS reading")
    if ((dash == null) != (gps == null)) fail("To check the speedometer, fill in both readings (or leave both empty).")
    val items = mutableListOf(
        "Average speed" to "${Num.fmt(avg, 1)} km/h (${Num.fmt(avg * Units.MPH.factor / 3.6, 1)} mph)",
        "Shortest time at the ${Num.fmtSmart(limit)} km/h limit (no stops)" to hm(km / limit * 60),
        "Your average against the limit" to if (avg > limit + 1e-9) "${Num.fmt(avg - limit, 1)} km/h over: the average alone breaks the limit"
            else "${Num.fmt(limit - avg, 1)} km/h under",
    )
    if (dash != null && gps != null) {
        val err = (dash - gps) / gps * 100
        items += "Speedometer error" to when {
            abs(err) < 0.05 -> "Reads the same as GPS"
            err > 0 -> "Reads ${Num.fmt(err, 1)}% high (${Num.fmtSmart(Num.round(dash - gps, 1))} km/h at this speed)"
            else -> "Reads ${Num.fmt(-err, 1)}% low (${Num.fmtSmart(Num.round(gps - dash, 1))} km/h at this speed): you are faster than it shows"
        }
        items += "When it shows ${Num.fmtSmart(limit)} km/h, you are really doing" to "about ${Num.fmt(limit * gps / dash, 0)} km/h"
    }
    Output(
        items = items,
        note = "GPS speed is usually within 1 to 2 km/h on open roads with a clear sky, but it lags a second or two, needs a minute " +
            "for the first fix, and is poor in tunnels, under bridges and between tall buildings. Car speedometers are allowed to read " +
            "high, never low. The live speed works only while this screen is open: nothing is tracked in the background, saved " +
            "as a route or sent anywhere. Keep your eyes on the road; let a passenger read it.",
    )
}
