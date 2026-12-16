package com.smallapps.percentagecalculatormobile

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

fun percent(mode: String, a: Double, b: Double): Double = when (mode) {
    "X% of Y" -> a / 100 * b
    "X is what % of Y" -> if (b == 0.0) fail("Y cannot be zero.") else a / b * 100
    "% change from X to Y" -> if (a == 0.0) fail("X cannot be zero for a percentage change.") else (b - a) / Math.abs(a) * 100
    "Add Y% to X" -> a * (1 + b / 100)
    "Subtract Y% from X" -> a * (1 - b / 100)
    else -> fail("Choose a calculation.")
}

val MODES = listOf("X% of Y", "X is what % of Y", "% change from X to Y", "Add Y% to X", "Subtract Y% from X")

fun buildSpec() = AppSpec(
    title = "Percentage Calculator (mobile)",
    tagline = "Common percentage sums",
    fields = listOf(
        Field("mode", "Calculation", FieldType.SELECT, MODES[0], MODES),
        Field("a", "X", default = "15"),
        Field("b", "Y", default = "2400"),
    ),
) { v ->
    val mode = v["mode"] ?: MODES[0]
    val a = Num.parse(v["a"], "X", min = -1e12, max = 1e12); val b = Num.parse(v["b"], "Y", min = -1e12, max = 1e12)
    val r = percent(mode, a, b)
    val isPct = mode == "X is what % of Y" || mode == "% change from X to Y"
    val res = Num.fmtSmart(r, 4) + if (isPct) "%" else ""
    val x = Num.fmtSmart(a, 4); val y = Num.fmtSmart(b, 4)
    val (words, formula) = when (mode) {
        "X% of Y" -> "$x% of $y is $res" to "$x ÷ 100 × $y"
        "X is what % of Y" -> "$x is $res of $y" to "$x ÷ $y × 100"
        "% change from X to Y" -> "From $x to $y is a${if (r < 0) " fall" else "n increase"} of ${Num.fmtSmart(Math.abs(r), 4)}%" to "($y − $x) ÷ |$x| × 100"
        "Add Y% to X" -> "$x plus $y% is $res" to "$x × (1 + $y ÷ 100)"
        else -> "$x minus $y% is $res" to "$x × (1 − $y ÷ 100)"
    }
    Output(items = listOf("Result" to res, "In words" to words, "Formula" to formula))
}
