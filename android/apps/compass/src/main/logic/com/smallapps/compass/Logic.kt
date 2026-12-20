package com.smallapps.compass

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import kotlin.math.abs
import kotlin.math.asin
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.sin
import kotlin.math.sqrt

/** An angle folded into 0 <= a < 360. */
fun norm360(a: Double): Double {
    val r = a % 360.0
    val f = if (r < 0) r + 360.0 else r
    return if (f >= 360.0) 0.0 else f
}

/** Signed turn from [from] to [to], in -180 < d <= 180 (positive = turn right / clockwise). */
fun turn(from: Double, to: Double): Double {
    val d = norm360(to - from)
    return if (d > 180.0) d - 360.0 else d
}

private val POINTS = listOf("N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW")

/** The nearest of the 16 compass points (each covers 22.5°, N from 348.75° to 11.25°). */
fun point16(deg: Double): String = POINTS[(Math.floor(norm360(deg) / 22.5 + 0.5).toInt()) % 16]

/**
 * Compass heading of the top of the phone, in degrees from magnetic north, from the accelerometer
 * reading [a] (gravity, pointing up out of a phone lying flat) and the magnetometer reading [m], both in
 * the phone's own axes (x right, y up the screen, z out of the screen). This is the same maths as
 * Android's SensorManager.getRotationMatrix + getOrientation: east = m × a, north = a × east.
 * Null when the reading cannot give a direction (phone in free fall, or the field along gravity).
 */
fun heading(a: DoubleArray, m: DoubleArray): Double? {
    val ex = m[1] * a[2] - m[2] * a[1]
    val ey = m[2] * a[0] - m[0] * a[2]
    val ez = m[0] * a[1] - m[1] * a[0]
    val normA = sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])
    val normM = sqrt(m[0] * m[0] + m[1] * m[1] + m[2] * m[2])
    val normE = sqrt(ex * ex + ey * ey + ez * ez)
    if (normA < 1.0 || normM < 1.0 || normE < 0.1 * normA * normM) return null
    val hx = ex / normE; val hy = ey / normE; val hz = ez / normE
    val ax = a[0] / normA; val ay = a[1] / normA; val az = a[2] / normA
    val ny = az * hx - ax * hz // y part of north = a × east
    return norm360(Math.toDegrees(atan2(hy, ny)))
}

/** Heading of the top of the screen when the screen is turned [quarterTurns] × 90° (Display.getRotation). */
fun screenHeading(phoneHeading: Double, quarterTurns: Int) = norm360(phoneHeading + 90.0 * quarterTurns)

/** Moves [prev] a fraction [k] of the way to [next] the short way round, so 359° then 1° averages to 0°, not 180°. */
fun smooth(prev: Double?, next: Double, k: Double): Double = if (prev == null) norm360(next) else norm360(prev + k * turn(prev, next))

/** Total strength of a magnetometer reading in microtesla. */
fun fieldStrength(m: DoubleArray) = sqrt(m[0] * m[0] + m[1] * m[1] + m[2] * m[2])

/** Earth's field at the surface is about 25 to 65 µT; much outside that, metal or a magnet is disturbing the reading. */
fun fieldDisturbed(microtesla: Double) = microtesla < 20.0 || microtesla > 70.0

/** Initial great-circle bearing from point 1 to point 2, degrees clockwise from true north. */
fun bearing(lat1: Double, lon1: Double, lat2: Double, lon2: Double): Double {
    val p1 = Math.toRadians(lat1); val p2 = Math.toRadians(lat2)
    val dl = Math.toRadians(lon2 - lon1)
    val y = sin(dl) * cos(p2)
    val x = cos(p1) * sin(p2) - sin(p1) * cos(p2) * cos(dl)
    return norm360(Math.toDegrees(atan2(y, x)))
}

/** Great-circle distance in km (haversine, mean Earth radius 6,371 km). */
fun distanceKm(lat1: Double, lon1: Double, lat2: Double, lon2: Double): Double {
    val dp = Math.toRadians(lat2 - lat1); val dl = Math.toRadians(lon2 - lon1)
    val h = sin(dp / 2) * sin(dp / 2) + cos(Math.toRadians(lat1)) * cos(Math.toRadians(lat2)) * sin(dl / 2) * sin(dl / 2)
    return 2 * 6371.0 * asin(sqrt(minOf(1.0, h)))
}

/** "Turn 12° right", or "Straight ahead" within half a degree. */
fun turnHint(headingTrue: Double, targetTrue: Double): String {
    val d = turn(headingTrue, targetTrue)
    if (abs(d) < 0.5) return "Straight ahead"
    if (abs(d) > 179.5) return "Turn round (180°)"
    return "Turn ${Num.fmt(abs(d), 0)}° ${if (d > 0) "right" else "left"}"
}

fun deg(d: Double) = "${Num.fmt(d, 1)}° ${point16(d)}"

data class Plan(
    val targetTrue: Double?, val targetMagnetic: Double?, val km: Double?,
    val declination: Double, val reading: Double,
)

fun plan(v: Map<String, String>): Plan {
    val lat = Num.parse(v["lat"], "your latitude", -90.0, 90.0)
    val lon = Num.parse(v["lon"], "your longitude", -180.0, 180.0)
    val tlat = Num.parse(v["tlat"], "the target latitude", -90.0, 90.0)
    val tlon = Num.parse(v["tlon"], "the target longitude", -180.0, 180.0)
    val decl = Num.parse(v["decl"], "the magnetic declination", -60.0, 60.0)
    val reading = Num.parse(v["reading"], "the compass reading", 0.0, 360.0)
    if (abs(lat) == 90.0) fail("At a pole every direction is south or north; type a latitude between -89.99 and 89.99.")
    val km = distanceKm(lat, lon, tlat, tlon)
    val t = if (km < 0.001) null else bearing(lat, lon, tlat, tlon)
    return Plan(t, t?.let { norm360(it - decl) }, km, decl, norm360(reading))
}

fun describe(p: Plan): Output = Output(
    items = listOf(
        "Direction to the target (from true north)" to (p.targetTrue?.let { deg(it) } ?: "You are at the target"),
        "Same direction on a magnetic compass" to (p.targetMagnetic?.let { deg(it) } ?: "—"),
        "Distance to the target (straight line)" to "${Num.fmt(p.km ?: 0.0, if ((p.km ?: 0.0) < 10) 2 else 0)} km",
        "Your compass reading, from true north" to deg(norm360(p.reading + p.declination)),
        "Back bearing of your reading (magnetic)" to deg(norm360(p.reading + 180.0)),
    ),
    note = "True = magnetic + declination (east positive). The live compass above uses your declination for its true heading " +
        "and points to the target. Phone compasses are disturbed by metal, magnets and phone covers with magnets: " +
        "hold the phone flat, away from them, and move it in a figure 8 if the reading looks wrong.",
)

fun buildSpec() = AppSpec(
    title = "Compass",
    tagline = "Digital compass with heading",
    fields = listOf(
        Field("lat", "Your latitude (°, north +)", default = "31.5204", help = "From a map app. Default: Lahore."),
        Field("lon", "Your longitude (°, east +)", default = "74.3587"),
        Field("tlat", "Target latitude (°)", default = "21.4225", help = "Default target: the Kaaba, Makkah (21.4225, 39.8262). Type any place to get its direction."),
        Field("tlon", "Target longitude (°)", default = "39.8262"),
        Field("decl", "Magnetic declination (°, east +)", default = "0",
            help = "From a declination calculator such as NOAA's for your place. In Pakistan it is a few degrees; 0 if unsure."),
        Field("reading", "A compass reading to convert (° magnetic)", default = "90"),
    ),
) { v -> describe(plan(v)) }
