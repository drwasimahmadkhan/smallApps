package com.smallapps.stepcounter

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.Num
import com.smallapps.common.Output
import kotlin.math.sqrt

/**
 * Finds steps in accelerometer readings (m/s², any sample rate). The length of the acceleration vector is
 * smoothed (time constant 0.06 s, which damps hand tremor and engine buzz) and compared with a slow
 * running average of it (1 s). A step is counted when the smoothed signal rises more than [threshold]
 * above the average after having dipped below it, at most once every [minGapMs] (200 steps a minute).
 */
class StepDetector(private val threshold: Double = 1.0, private val minGapMs: Long = 300) {
    var steps = 0
        private set
    private var fast = Double.NaN
    private var slow = Double.NaN
    private var lastT = 0L
    private var armed = true
    private var lastStep = Long.MIN_VALUE / 2

    fun feed(tMs: Long, ax: Double, ay: Double, az: Double): Boolean {
        val m = sqrt(ax * ax + ay * ay + az * az)
        if (fast.isNaN()) { fast = m; slow = m; lastT = tMs; return false }
        val dt = ((tMs - lastT).coerceIn(1, 500)) / 1000.0
        lastT = tMs
        fast += (m - fast) * dt / (0.06 + dt)
        slow += (m - slow) * dt / (1.0 + dt)
        val s = fast - slow
        if (s < 0) armed = true
        if (armed && s > threshold && tMs - lastStep >= minGapMs) {
            armed = false
            lastStep = tMs
            steps++
            return true
        }
        return false
    }

    fun set(n: Int) { steps = n.coerceAtLeast(0) }
}

/** Oxygen use in mL per kg per minute for level walking or running at [speed] m/min (ACSM metabolic equations). */
fun vo2(speedMPerMin: Double): Double = if (speedMPerMin > 134) 0.2 * speedMPerMin + 3.5 else 0.1 * speedMPerMin + 3.5

/** "11:54" minutes and seconds per km. */
fun pace(minPerKm: Double): String {
    val s = Math.round(minPerKm * 60)
    return String.format(java.util.Locale.US, "%d:%02d", s / 60, s % 60)
}

fun buildSpec() = AppSpec(
    title = "Step Counter",
    tagline = "Count steps with the phone sensor",
    fields = listOf(
        Field("steps", "Steps", default = "6000", help = "Tap \"Use counted steps\" above after a walk, or type steps from any counter."),
        Field("stride", "Step length (cm)", default = "70",
            help = "Walk 10 steps, measure the distance and divide by 10. Roughly 0.4 × your height."),
        Field("minutes", "Minutes walking", default = "50"),
        Field("weight", "Your weight (kg)", default = "70"),
        Field("goal", "Daily goal (steps)", default = "10000"),
    ),
) { v ->
    val steps = Num.parseInt(v["steps"], "the steps", 0, 200_000)
    val stride = Num.parse(v["stride"], "the step length", 20.0, 250.0)
    val minutes = Num.parse(v["minutes"], "the minutes", positive = true, max = 1440.0)
    val kg = Num.parse(v["weight"], "your weight", 20.0, 300.0)
    val goal = Num.parseInt(v["goal"], "the daily goal", 1, 200_000)
    val metres = steps * stride / 100
    val speed = metres / minutes // m/min
    val gross = vo2(speed) * kg * minutes / 1000 * 5 // 5 kcal per litre of oxygen
    val net = (vo2(speed) - 3.5) * kg * minutes / 1000 * 5
    val notes = ArrayList<String>()
    notes += "Calories use the ACSM walking (or, above 134 m a minute, running) equation for level ground and about 5 kcal per litre of oxygen; " +
        "\"total\" includes what your body burns at rest anyway."
    if (steps > 0 && (speed < 50 || speed in 100.0..134.0)) notes += "Your speed (${Num.fmt(speed, 0)} m a minute) is outside the range the equations were made for (50 to 100 walking, over 134 running), so treat the calories as rough."
    notes += "The live counter above counts only while this app is open and counting (Android needs a permission this app does not ask for to count in the background)."
    Output(
        items = listOf(
            "Distance" to "${Num.fmt(metres / 1000, 2)} km",
            "Steps left to your goal" to if (steps >= goal) "Goal reached (${Num.pct(steps * 100.0 / goal, 0)})" else "${Num.fmt((goal - steps).toDouble(), 0)} (${Num.pct(steps * 100.0 / goal, 0)} done)",
            "Speed" to "${Num.fmt(speed * 60 / 1000, 2)} km/h",
            "Pace" to if (metres > 0) "${pace(minutes / (metres / 1000))} per km" else "—",
            "Steps a minute" to Num.fmt(steps / minutes, 0),
            "Calories burned (total)" to "${Num.fmt(gross, 0)} kcal",
            "Calories above resting" to "${Num.fmt(net, 0)} kcal",
        ),
        note = notes.joinToString(" "),
    )
}
