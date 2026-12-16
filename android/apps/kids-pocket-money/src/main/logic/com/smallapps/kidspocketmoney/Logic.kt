package com.smallapps.kidspocketmoney

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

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
    val amt = Num.parse(v["amount"], "Pocket money", positive = true)
    val save = Num.parse(v["save"], "Part saved", min = 0.0, max = 100.0)
    val perSave = amt * save / 100
    val goal = Num.parse(v["goal"], "Goal", min = 0.0); val have = Num.parse(v["have"], "Already saved", min = 0.0)
    val unit = when (v["every"]) { "Every day" -> "day"; "Every month" -> "month"; else -> "week" }
    val need = (goal - have).coerceAtLeast(0.0)
    val periods = if (need == 0.0) 0 else if (perSave == 0.0) -1 else Math.ceil(need / perSave - 1e-9).toInt()
    val perMonth = when (unit) { "day" -> 30.0; "week" -> 52.0 / 12; else -> 1.0 }
    val what = v["goalName"].orEmpty().trim().ifEmpty { "the goal" }
    Output(
        items = listOf("Saved each $unit" to Num.fmt(perSave), "Spending money each $unit" to Num.fmt(amt - perSave),
            "Time to $what" to when (periods) { 0 -> "Already there"; -1 -> "Save a little to get there"; else -> "$periods ${unit}s" },
            "Saved in a year" to Num.fmt(perSave * perMonth * 12)),
        columns = listOf("After", "Saved"),
        rows = (1..6).map { k -> val p = k * maxOf(1, (maxOf(periods, 6) + 5) / 6); listOf("$p ${unit}s", Num.fmt(if (goal > have) minOf(goal, have + perSave * p) else have + perSave * p)) },
        note = "A good habit: let your child count the savings with you once a ${unit}.",
    )
}
