package com.smallapps.altimeter

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import kotlin.math.log10
import kotlin.math.pow

const val STANDARD_HPA = 1013.25
private const val K = 44330.8 // m; ISA troposphere: T0 / L = 288.15 K / 0.0065 K/m
private const val E = 0.190263 // R L / (g M)

/** Altitude in metres from air pressure [p] and sea-level pressure [p0] (International Standard Atmosphere). */
fun altitude(p: Double, p0: Double): Double = K * (1 - (p / p0).pow(E))

/** The sea-level pressure (QNH) that makes pressure [p] read as altitude [h]. */
fun seaLevelFor(p: Double, h: Double): Double = p / (1 - h / K).pow(1 / E)

/** Boiling point of water in °C at pressure [p] hPa (Antoine equation, water, 1 to 100 °C; 1 hPa = 0.750062 mmHg). */
fun boilingC(p: Double): Double = 1730.63 / (8.07131 - log10(p * 0.750062)) - 233.426

fun feet(m: Double) = m / 0.3048

/** A blank optional box is null; anything else must be a valid number in range. */
private fun optional(s: String?, label: String, min: Double, max: Double): Double? =
    if (s.isNullOrBlank()) null else Num.parse(s, label, min, max)

data class Reading(val p: Double, val p0: Double, val start: Double?, val known: Double?)

fun reading(v: Map<String, String>): Reading {
    val p = Num.parse(v["pressure"], "the air pressure", 300.0, 1100.0)
    val p0 = Num.parse(v["sea"], "the sea-level pressure", 870.0, 1090.0)
    val start = optional(v["start"], "the start pressure", 300.0, 1100.0)
    val known = optional(v["known"], "the known altitude", -500.0, 9000.0)
    return Reading(p, p0, start, known)
}

fun describe(r: Reading): Output {
    val h = altitude(r.p, r.p0)
    val items = ArrayList<Pair<String, String>>()
    items += "Altitude" to "${Num.fmt(h, 0)} m"
    items += "Altitude in feet" to "${Num.fmt(feet(h), 0)} ft"
    r.start?.let { s ->
        val climb = h - altitude(s, r.p0)
        items += "Climb since the start" to when {
            climb >= 0.5 -> "Up ${Num.fmt(climb, 0)} m"
            climb <= -0.5 -> "Down ${Num.fmt(-climb, 0)} m"
            else -> "No change"
        }
    }
    items += "Water boils at" to "${Num.fmt(boilingC(r.p), 1)} °C"
    r.known?.let { k ->
        val q = seaLevelFor(r.p, k)
        items += "Sea-level pressure that matches ${Num.fmtSmart(k)} m" to "${Num.fmt(q, 1)} hPa"
        if (q < 870 || q > 1090) fail("A sea-level pressure of ${Num.fmt(q, 0)} hPa is not possible on Earth; check the pressure and the known altitude.")
    }
    return Output(
        items = items,
        note = "Altitude from pressure assumes the standard atmosphere; weather moves it by tens of metres a day, " +
            "so set today's sea-level pressure (QNH) from a weather report, or type a known altitude here to get it. " +
            "This app cannot read GPS (it asks for no location permission), so the live reading above uses the pressure sensor only. " +
            "Higher up, water boils cooler, so dal and rice need longer cooking.",
    )
}

fun buildSpec() = AppSpec(
    title = "Altimeter",
    tagline = "Altitude from GPS and pressure",
    fields = listOf(
        Field("pressure", "Air pressure now (hPa)", default = "950", help = "Tap \"Use this reading\" above, or type it from a barometer."),
        Field("sea", "Sea-level pressure today (hPa)", default = "1013.25",
            help = "1013.25 is the standard average. Today's value (QNH) is in airport and weather reports."),
        Field("start", "Pressure at the start of a walk (hPa, optional)", default = "", help = "Tap \"Mark start\" above at the bottom of a hike or stairs."),
        Field("known", "Known altitude here (m, optional)", default = "", help = "From a map, sign board or GPS elsewhere, to work out today's sea-level pressure."),
    ),
) { v -> describe(reading(v)) }
