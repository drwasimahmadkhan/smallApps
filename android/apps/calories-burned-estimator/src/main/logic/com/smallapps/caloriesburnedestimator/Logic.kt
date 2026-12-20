package com.smallapps.caloriesburnedestimator

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

/** MET values from the 2011 Compendium of Physical Activities (Ainsworth et al.), adult averages. */
val ACTIVITIES = linkedMapOf(
    "Walking, slow (3 km/h)" to 2.8, "Walking, brisk (5.5 km/h)" to 4.3, "Running (8 km/h)" to 8.3, "Running (10 km/h)" to 9.8,
    "Cycling, leisure (16-19 km/h)" to 6.8, "Swimming, moderate" to 5.8, "Skipping rope" to 11.8, "Cricket (batting, bowling)" to 4.8,
    "Football (casual)" to 7.0, "Badminton (social)" to 5.5, "Yoga (hatha)" to 2.5, "Weight training (general)" to 3.5,
    "Climbing stairs, fast" to 8.8, "Housework (cleaning)" to 3.3, "Gardening" to 3.8, "Dancing, general (folk, disco)" to 7.8,
)

/** kcal = MET × body weight (kg) × hours. */
fun kcal(met: Double, kg: Double, minutes: Double) = met * kg * minutes / 60.0

fun buildSpec() = AppSpec(
    title = "Calories Burned Estimator",
    tagline = "Calories by activity",
    fields = listOf(
        Field("act", "Activity", FieldType.SELECT, "Walking, brisk (5.5 km/h)", ACTIVITIES.keys.toList()),
        Field("kg", "Your weight (kg)", default = "70"),
        Field("min", "Minutes", default = "30"),
    ),
) { v ->
    val met = ACTIVITIES[v["act"]] ?: fail("Pick an activity.")
    val kg = Num.parse(v["kg"], "Weight", min = 20.0, max = 300.0)
    val min = Num.parse(v["min"], "Minutes", min = 1.0, max = 600.0)
    val k = kcal(met, kg, min)
    Output(
        items = listOf("Calories burned" to "${Num.fmt(k, 0)} kcal", "Per hour" to "${Num.fmt(kcal(met, kg, 60.0), 0)} kcal", "Intensity (MET)" to Num.fmtSmart(met),
            "Above resting" to "${Num.fmt(kcal(met - 1, kg, min), 0)} kcal",
            "Time to burn 100 kcal" to "${Num.fmt(100.0 / kcal(met, kg, 1.0), 0)} min"),
        columns = listOf("Same time, other activities", "kcal"),
        rows = ACTIVITIES.entries.sortedByDescending { it.value }.map { listOf(it.key, Num.fmt(kcal(it.value, kg, min), 0)) },
        note = "Calories burned include what your body uses at rest (1 MET); 'above resting' is the extra from the activity. An estimate: real burn depends on fitness, effort and body make-up.",
    )
}
