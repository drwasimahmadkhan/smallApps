package com.smallapps.soundmeter

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail
import kotlin.math.abs
import kotlin.math.log10
import kotlin.math.pow
import kotlin.math.sqrt

// ----- The live meter: microphone samples to a level -----

/** 16-bit full scale: a square wave from -32768 to 32767 has an RMS of about 32768, which is 0 dBFS here. */
const val FULL_SCALE = 32768.0

/** The quietest level shown; a silent (all-zero) block reads as this instead of minus infinity. */
const val FLOOR_DBFS = -100.0

/**
 * Default calibration: Android's compatibility rules ask phone makers for an RMS of about 2,500 on the
 * voice-recognition input for a 1 kHz tone at 94 dB SPL. 20·log10(2500 / 32768) = −22.35 dBFS, so
 * dB ≈ dBFS + 94 + 22.35 = dBFS + 116.4. Real phones differ by several dB, so this is a starting point only.
 */
const val DEFAULT_OFFSET = 116.4

/** Root-mean-square of [s] (0 for an empty block). */
fun rms(s: ShortArray): Double {
    if (s.isEmpty()) return 0.0
    var sum = 0.0
    for (x in s) sum += x.toDouble() * x
    return sqrt(sum / s.size)
}

/** Level relative to full scale in dB: 20·log10(rms / 32768), never below [FLOOR_DBFS]. */
fun dbfs(rms: Double): Double = if (rms <= 0.0 || rms.isNaN()) FLOOR_DBFS else maxOf(FLOOR_DBFS, 20 * log10(rms / FULL_SCALE))

/** Share of samples at the very ends of the range: the microphone is overloaded and the real sound is louder. */
fun clippedShare(s: ShortArray): Double = if (s.isEmpty()) 0.0 else s.count { it >= 32766 || it <= -32767 }.toDouble() / s.size

/** Sound energy of a level (10^(dB/10)) and back; levels are averaged as energy, never as plain dB numbers. */
fun energy(db: Double) = 10.0.pow(db / 10)
fun fromEnergy(e: Double) = if (e <= 0.0) FLOOR_DBFS else 10 * log10(e)

/** A steadier display: moves a share [k] of the way from [prev] to [next] in energy (a "slow" meter). */
fun smoothDb(prev: Double?, next: Double, k: Double): Double =
    if (prev == null) next else fromEnergy(energy(prev) + k * (energy(next) - energy(prev)))

/** Minimum, maximum and energy average (Leq) of equal-length blocks since the meter was (re)started. */
class LevelStats(private val blockSeconds: Double) {
    var min = Double.NaN; private set
    var max = Double.NaN; private set
    var blocks = 0; private set
    private var energySum = 0.0

    fun add(db: Double) {
        if (blocks == 0 || db < min) min = db
        if (blocks == 0 || db > max) max = db
        energySum += energy(db)
        blocks++
    }

    val leq: Double get() = if (blocks == 0) Double.NaN else fromEnergy(energySum / blocks)
    val seconds: Double get() = blocks * blockSeconds
}

// ----- The exposure log -----

/** Daily noise limits: [criterion] dB allowed for 8 hours, and every [exchange] dB more halves the time. */
enum class Limit(val label: String, val criterion: Double, val exchange: Double, val twa: (Double) -> Double) {
    NIOSH("NIOSH (85 dB for 8 h, halve the time every 3 dB)", 85.0, 3.0, { dose -> 85 + 10 * log10(dose) }),
    OSHA("OSHA (90 dB for 8 h, halve the time every 5 dB)", 90.0, 5.0, { dose -> 90 + 16.61 * log10(dose) }),
}

/** Both standards count only sound of 80 dB(A) or more towards the daily dose. */
const val THRESHOLD_DB = 80.0

/** Above this, NIOSH allows no exposure at all, however short. */
const val CEILING_DB = 140.0

/** Minutes a day allowed at [db] under [limit] (480 at the criterion level), or null below the 80 dB threshold. */
fun allowedMinutes(db: Double, limit: Limit): Double? =
    if (db < THRESHOLD_DB) null else 480.0 / 2.0.pow((db - limit.criterion) / limit.exchange)

data class Reading(val source: String, val db: Double, val minutes: Double)

fun parseLog(text: String?): List<Reading> {
    val out = text.orEmpty().lines().withIndex().filter { it.value.isNotBlank() }.map { (i, line) ->
        val p = Rows.fields(line.trim(), 3)
        if (p.size != 3 || p[0].isEmpty()) fail("Line ${i + 1}: write source, dB, minutes, like \"Generator next door, 92, 30\".")
        Reading(p[0], Num.parse(p[1], "the dB on line ${i + 1}", 0.0, 150.0),
            Num.parse(p[2], "the minutes on line ${i + 1}", positive = true, max = 1440.0))
    }
    if (out.isEmpty()) fail("Add at least one reading: source, dB, minutes.")
    if (out.sumOf { it.minutes } > 1440.0 + 1e-9) fail("The minutes add up to more than a day (1,440). Log one day at a time.")
    return out
}

data class Exposure(val dose: Double, val twa: Double?, val leq: Double, val minutes: Double, val shares: List<Double?>)

/** Daily dose (1.0 = 100 %) = sum of minutes / allowed minutes; Leq over all logged time; 8-hour TWA from the dose. */
fun exposure(log: List<Reading>, limit: Limit): Exposure {
    val parts = log.map { r -> allowedMinutes(r.db, limit)?.let { r.minutes / it } }
    val dose = parts.sumOf { it ?: 0.0 }
    val minutes = log.sumOf { it.minutes }
    val leq = 10 * log10(log.sumOf { it.minutes * energy(it.db) } / minutes)
    return Exposure(dose, if (dose > 0) limit.twa(dose) else null, leq, minutes, parts)
}

/** "1 h 45 min", "15 min", "53 s". */
fun duration(minutes: Double): String {
    if (minutes < 1.0) {
        val s = Math.round(minutes * 60)
        return if (s < 1) "under 1 s" else "$s s"
    }
    val m = Math.round(minutes)
    return if (m < 60) "$m min" else if (m % 60 == 0L) "${m / 60} h" else "${m / 60} h ${m % 60} min"
}

fun percent(share: Double): String = Num.fmt(share * 100, if (share * 100 < 9.95) 1 else 0) + "%"

private fun optional(v: String?, label: String): Double? =
    if (v.isNullOrBlank()) null else Num.parse(v, label, 0.0, 150.0)

/** The calibration offset after comparing with a real meter: offset + (real − app). */
fun corrected(offset: Double, real: Double, app: Double): Double {
    if (abs(real - app) > 40) fail("The two readings differ by more than 40 dB. Measure the same steady sound at the same moment.")
    return offset + (real - app)
}

fun buildSpec() = AppSpec(
    title = "Sound Meter",
    tagline = "Measure noise level in dB",
    fields = listOf(
        Field("log", "Noise log: source, dB, minutes", FieldType.MULTILINE,
            "Traffic on the main road, 78, 60\nGenerator next door, 92, 30\nWedding music, 100, 15",
            help = "One line each. \"Add to log\" on the meter above writes a line for you."),
        Field("limit", "Daily limit to compare with", FieldType.SELECT, Limit.NIOSH.label, Limit.values().map { it.label }),
        Field("offset", "Calibration offset (dB)", default = Num.fmtSmart(DEFAULT_OFFSET),
            help = "dB = dBFS + offset. 116.4 matches the microphone sensitivity Android asks phone makers for; phones vary by several dB."),
        Field("real", "To calibrate: a real sound level meter showed (dB)", default = "",
            help = "Optional. Hold both at the same steady sound."),
        Field("app", "…and this app showed (dB)", default = ""),
    ),
) { v ->
    val limit = Limit.values().firstOrNull { it.label == v["limit"] } ?: fail("Choose a daily limit.")
    val offset = Num.parse(v["offset"], "the calibration offset", 80.0, 150.0)
    val real = optional(v["real"], "the real meter's reading")
    val app = optional(v["app"], "this app's reading")
    if ((real == null) != (app == null)) fail("To calibrate, fill in both readings (or leave both empty).")
    val log = parseLog(v["log"])
    val e = exposure(log, limit)
    val loudest = log.maxByOrNull { it.db }!!
    val verdict = when {
        loudest.db >= CEILING_DB -> "Danger: ${Num.fmtSmart(loudest.db)} dB is over the 140 dB ceiling, where even a moment can harm hearing"
        e.dose > 1.0 + 1e-9 -> "Over the daily limit: rest your ears in quiet and use ear protection"
        e.dose >= 0.995 -> "At the daily limit: avoid more loud noise today"
        e.dose >= 0.5 -> "Within the limit, but more than half used"
        else -> "Within the daily limit"
    }
    val items = mutableListOf(
        "Daily noise dose" to percent(e.dose),
        "Verdict" to verdict,
        "8-hour average (TWA)" to (e.twa?.let { "${Num.fmt(it, 1)} dB" } ?: "Below 80 dB: no dose counted"),
        "Average over the time logged (Leq)" to "${Num.fmt(e.leq, 1)} dB over ${duration(e.minutes)}",
        "Time you can still spend at 85 dB today" to if (e.dose >= 1.0) "None" else duration((1 - e.dose) * allowedMinutes(85.0, limit)!!),
    )
    if (real != null && app != null) items += "Corrected calibration offset (type it above)" to "${Num.fmt(corrected(offset, real, app), 1)} dB"
    Output(
        items = items,
        columns = listOf("Source", "dB", "Time", "Allowed a day", "Share of dose"),
        rows = log.mapIndexed { i, r ->
            listOf(r.source, Num.fmtSmart(r.db), duration(r.minutes),
                allowedMinutes(r.db, limit)?.let { duration(it) } ?: "No limit (<80 dB)", e.shares[i]?.let { percent(it) } ?: "0%")
        },
        note = "Phone microphones are not calibrated sound level meters: treat readings as estimates within several dB, " +
            "and compare with a real meter to set the offset. Readings are unweighted (not dB(A)), so low rumble counts a little " +
            "more than on a dB(A) meter. Limits: NIOSH REL and OSHA PEL, counting only 80 dB and above. Nothing is recorded or sent; " +
            "the microphone is used only while this screen is open.",
    )
}
