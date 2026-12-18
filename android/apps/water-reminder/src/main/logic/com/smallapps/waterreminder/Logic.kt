package com.smallapps.waterreminder

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.ReminderPlan
import com.smallapps.common.Reminders
import com.smallapps.common.fail
import kotlin.math.ceil

/** Everything the form holds, read and checked. Times are minutes after midnight. */
data class WaterSettings(
    val weightKg: Double, val mlPerKg: Double, val exerciseMin: Double, val perHourMl: Double, val hotMl: Double,
    val glassMl: Double, val wake: Int, val sleep: Int, val everyMin: Int, val drunkGlasses: Double,
) {
    val baseMl get() = weightKg * mlPerKg
    val exerciseMl get() = exerciseMin / 60.0 * perHourMl
    val goalMl get() = baseMl + exerciseMl + hotMl
    val drunkMl get() = drunkGlasses * glassMl
}

/** The most water the app will set as a daily goal; more than this is almost surely a typing mistake. */
const val MAX_GOAL_ML = 8000.0

fun readSettings(v: Map<String, String>): WaterSettings {
    val s = WaterSettings(
        weightKg = Num.parse(v["weight"], "body weight (kg)", min = 20.0, max = 250.0),
        mlPerKg = Num.parse(v["mlPerKg"], "water per kg (ml)", min = 20.0, max = 50.0),
        exerciseMin = Num.parse(v["exercise"], "exercise minutes", min = 0.0, max = 600.0),
        perHourMl = Num.parse(v["perHour"], "extra per hour of exercise (ml)", min = 0.0, max = 1500.0),
        hotMl = Num.parse(v["hot"], "hot-weather extra (ml)", min = 0.0, max = 2000.0),
        glassMl = Num.parse(v["glass"], "glass size (ml)", min = 50.0, max = 1000.0),
        wake = Reminders.parseTime(v["wake"], "the wake time"),
        sleep = Reminders.parseTime(v["sleep"], "the sleep time"),
        everyMin = Num.parseInt(v["every"], "remind every (minutes)", min = 30, max = 240),
        drunkGlasses = Num.parse(v["drunk"], "glasses drunk today", min = 0.0, max = 100.0),
    )
    if (s.goalMl > MAX_GOAL_ML) {
        fail("That gives a goal of ${Num.fmt(s.goalMl / 1000, 1)} litres a day, more than the ${Num.fmtSmart(MAX_GOAL_ML / 1000)} litres this app allows. " +
            "Check the numbers: drinking very large amounts can be harmful.")
    }
    return s
}

/** Share of the goal drunk so far, from 0 to 1, for the progress ring. */
fun ringFraction(drunkMl: Double, goalMl: Double): Double = if (goalMl <= 0) 0.0 else (drunkMl / goalMl).coerceIn(0.0, 1.0)

/** The reminder plan: every N minutes from waking to sleeping, each one asking for an even share of the goal. */
fun waterPlan(s: WaterSettings): ReminderPlan {
    val probe = Reminders.every("Water Reminder", listOf("Time for water"), s.everyMin, s.wake, s.sleep)
    val share = s.goalMl / Reminders.minutesOfDay(probe).size
    return probe.copy(messages = listOf("Time for a drink: about ${Num.fmt(roundTo10(share), 0)} ml now keeps you on track for " +
        "${litres(s.goalMl)} today. Open the app to log a glass."))
}

fun waterPlans(v: Map<String, String>): List<ReminderPlan> = listOf(waterPlan(readSettings(v)))

private fun roundTo10(ml: Double) = Num.round(ml / 10, 0) * 10
private fun litres(ml: Double) = "${Num.fmtSmart(Num.round(ml / 1000, 1))} L"
private fun glasses(n: Double) = if (Num.round(n, 1) == 1.0) "1 glass" else "${Num.fmtSmart(Num.round(n, 1))} glasses"

fun buildSpec() = AppSpec(
    title = "Water Reminder",
    tagline = "Daily water goal with reminders and a progress ring",
    fields = listOf(
        Field("weight", "Body weight (kg)", default = "70"),
        Field("mlPerKg", "Water per kg of body weight (ml)", default = "35",
            help = "A common rule of thumb for healthy adults: about 30 to 35 ml per kg a day. A rough guide, not medical advice; see the note below for the EFSA reference."),
        Field("exercise", "Exercise or hard physical work today (minutes)", default = "30"),
        Field("perHour", "Extra per hour of exercise (ml)", default = "500",
            help = "Sweat loss varies a lot with the person and the heat, often around half a litre to a litre or more an hour; 500 is a " +
                "modest example. For your own figure, weigh yourself before and after exercise: each kg lost is about 1 litre."),
        Field("hot", "Hot-weather extra (ml)", default = "0", help = "For example 500 on a hot summer day, when you sweat more."),
        Field("glass", "Glass size (ml)", default = "250"),
        Field("wake", "Wake time", FieldType.TEXT, "07:00", help = "Like 07:00 or 7 am. Reminders start one gap after waking."),
        Field("sleep", "Sleep time", FieldType.TEXT, "23:00", help = "Reminders stop before this time. An earlier time than waking means you sleep in the day (night shift)."),
        Field("every", "Remind every (minutes)", default = "60", help = "30 to 240 minutes."),
        Field("drunk", "Glasses drunk today", default = "0", help = "The + buttons above add to this; it starts again at 0 each day."),
    ),
) { v ->
    val s = readSettings(v)
    val plan = waterPlan(s)
    val minutes = Reminders.minutesOfDay(plan)
    val n = minutes.size
    val goal = s.goalMl
    val glassesNeeded = goal / s.glassMl
    val left = goal - s.drunkMl
    val pct = s.drunkMl / goal * 100
    val share = goal / n
    Output(
        items = listOf(
            "Daily water goal" to "${litres(goal)} (${Num.fmt(goal, 0)} ml)",
            "In glasses of ${Num.fmtSmart(s.glassMl)} ml" to if (glassesNeeded == ceil(glassesNeeded)) glasses(glassesNeeded)
                else "${Num.fmt(ceil(glassesNeeded), 0)} glasses (${Num.fmt(glassesNeeded, 1)})",
            "Today so far" to "${glasses(s.drunkGlasses)}, ${Num.fmt(s.drunkMl, 0)} ml, ${Num.pct(minOf(pct, 999.0), 0)} of the goal",
            "Still to drink" to if (left <= 0) "Nothing: goal reached" else "${Num.fmt(left, 0)} ml (about ${glasses(ceil(left / s.glassMl))})",
            "Reminders" to "$n a day, ${Reminders.fmtTime(minutes.first())} to ${Reminders.fmtTime(minutes.last())}, every ${s.everyMin} minutes",
            "Each reminder" to "about ${Num.fmt(roundTo10(share), 0)} ml (${glasses(share / s.glassMl)})",
            "How the goal is worked out" to "${Num.fmtSmart(s.weightKg)} kg × ${Num.fmtSmart(s.mlPerKg)} ml = ${Num.fmt(s.baseMl, 0)} ml, " +
                "+ ${Num.fmt(s.exerciseMl, 0)} ml exercise, + ${Num.fmt(s.hotMl, 0)} ml heat",
        ),
        columns = listOf("Reminder", "Drunk by then (ml)", "Glasses"),
        rows = minutes.mapIndexed { i, m ->
            val by = goal * (i + 1) / n
            listOf(Reminders.fmtTime(m), Num.fmt(roundTo10(by), 0), Num.fmt(by / s.glassMl, 1))
        },
        note = "A rough guide, not medical advice. The per-kg figure is a common rule of thumb for healthy adults and gives too much for " +
            "people with a lot of body fat; food also supplies some water. For comparison, the European Food Safety Authority (EFSA, 2010) " +
            "sets adequate total water intake at 2.0 litres a day for women and 2.5 litres for men, from drinks and food together. " +
            "If a doctor has told you to limit fluids (for example for kidney or heart problems), follow that instead.",
    )
}
