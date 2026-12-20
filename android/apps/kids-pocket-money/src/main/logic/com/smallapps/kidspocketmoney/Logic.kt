package com.smallapps.kidspocketmoney

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output

fun plural(n: Long, unit: String) = "${Num.fmtSmart(n.toDouble())} $unit" + if (n == 1L) "" else "s"

/** A long wait read in months or years: 32 weeks is 224 days, about 7.4 months (30.44 days each); months are only turned into years. */
fun roughly(periods: Long, daysEach: Double): String {
    val days = periods * daysEach
    return when {
        days >= 730 -> " (about ${Num.fmtSmart(Num.round(days / 365.25, 1))} years)"
        days >= 60 && daysEach < 30 -> " (about ${Num.fmtSmart(Num.round(days / 30.4375, 1))} months)"
        else -> ""
    }
}

fun buildSpec() = AppSpec(
    title = "Kids Pocket Money",
    tagline = "Allowance and savings for kids",
    fields = listOf(
        Field("amount", "Pocket money", default = "500"),
        Field("every", "Given", FieldType.SELECT, "Every week", listOf("Every day", "Every week", "Every month")),
        Field("save", "Part saved (%)", default = "30"),
        Field("goal", "Saving for (amount)", default = "6000"),
        Field("goalName", "Saving for (what)", FieldType.TEXT, "Cricket bat"),
        Field("have", "Already saved", default = "1200"),
    ),
) { v ->
    val amt = Num.parse(v["amount"], "Pocket money", positive = true, max = 1e7)
    val save = Num.parse(v["save"], "Part saved", min = 0.0, max = 100.0)
    val perSave = amt * save / 100
    val goal = Num.parse(v["goal"], "Goal", min = 0.0, max = 1e9); val have = Num.parse(v["have"], "Already saved", min = 0.0, max = 1e9)
    val unit = when (v["every"]) { "Every day" -> "day"; "Every month" -> "month"; else -> "week" }
    val daysEach = when (unit) { "day" -> 1.0; "week" -> 7.0; else -> 30.4375 }
    val need = (goal - have).coerceAtLeast(0.0)
    // -1: nothing is saved; -2: it would take more than 10,000 periods.
    val periods: Long = if (need == 0.0) 0 else if (perSave == 0.0) -1 else (need / perSave).let { if (it > 10_000) -2 else Math.ceil(it - 1e-9).toLong() }
    val perYear = when (unit) { "day" -> 365.0; "week" -> 52.0; else -> 12.0 }
    val what = v["goalName"].orEmpty().trim().take(60).ifEmpty { "the goal" }
    val step = maxOf(1L, (maxOf(periods, 6L) + 5) / 6)
    Output(
        items = listOf("Saved each $unit" to Num.fmt(perSave), "Spending money each $unit" to Num.fmt(amt - perSave),
            "Time to save for $what" to when (periods) {
                0L -> "Already there"; -1L -> "Save a little to get there"; -2L -> "Over 10,000 ${unit}s; save more each $unit"
                else -> plural(periods, unit) + roughly(periods, daysEach)
            },
            "Still needed" to Num.fmt(need),
            "Saved in a year" to Num.fmt(perSave * perYear)),
        columns = listOf("After", "Saved"),
        rows = (1..6).map { k -> val p = k * step; listOf(plural(p, unit), Num.fmt(if (goal > have) minOf(goal, have + perSave * p) else have + perSave * p)) },
        note = "A year here is 52 weeks, 12 months or 365 days. A good habit: let your child count the savings with you once a ${unit}.",
    )
}
