package com.smallapps.percentagecalculatormobile

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

val MODES = listOf("X% of Y", "X is what % of Y", "% change from X to Y", "Add Y% to X", "Subtract Y% from X", "X already includes Y%: amount before")

fun percent(mode: String, a: Double, b: Double): Double = when (mode) {
    MODES[0] -> a / 100 * b
    MODES[1] -> if (b == 0.0) fail("Y cannot be zero.") else a / b * 100
    MODES[2] -> if (a == 0.0) fail("X cannot be zero for a percentage change.") else (b - a) / Math.abs(a) * 100
    MODES[3] -> a * (1 + b / 100)
    MODES[4] -> a * (1 - b / 100)
    MODES[5] -> if (b <= -100) fail("Y must be more than -100 to work back to the amount before.") else a / (1 + b / 100)
    else -> fail("Choose a calculation.")
}

fun buildSpec() = AppSpec(
    title = "Percentage Calculator (mobile)",
    tagline = "Common percentage sums",
    fields = listOf(
        Field("mode", "Calculation", FieldType.SELECT, MODES[0], MODES,
            help = "The last one works back from a price that already includes tax or a markup: 1,170 with 17% in it was 1,000."),
        Field("a", "X", default = "15"),
        Field("b", "Y", default = "2400"),
    ),
) { v ->
    val mode = v["mode"] ?: MODES[0]
    val a = Num.parse(v["a"], "X", min = -1e12, max = 1e12); val b = Num.parse(v["b"], "Y", min = -1e12, max = 1e12)
    val r = percent(mode, a, b)
    val isPct = mode == MODES[1] || mode == MODES[2]
    val res = Num.fmtSmart(r, 4) + if (isPct) "%" else ""
    val x = Num.fmtSmart(a, 4); val y = Num.fmtSmart(b, 4)
    val (words, formula) = when (mode) {
        MODES[0] -> "$x% of $y is $res" to "$x ÷ 100 × $y"
        MODES[1] -> "$x is $res of $y" to "$x ÷ $y × 100"
        MODES[2] -> (if (Num.round(r, 4) == 0.0) "From $x to $y is no change" else "From $x to $y is a${if (r < 0) " fall" else "n increase"} of ${Num.fmtSmart(Math.abs(r), 4)}%") to "($y − $x) ÷ |$x| × 100"
        MODES[3] -> "$x plus $y% is $res" to "$x × (1 + $y ÷ 100)"
        MODES[4] -> "$x minus $y% is $res" to "$x × (1 − $y ÷ 100)"
        else -> "$res plus $y% is $x" to "$x ÷ (1 + $y ÷ 100)"
    }
    val extra = when (mode) {
        MODES[2] -> listOf("Difference (Y − X)" to Num.fmtSmart(b - a, 4))
        MODES[3], MODES[4] -> listOf("The $y% part" to Num.fmtSmart(a * b / 100, 4))
        MODES[5] -> listOf("The $y% part" to Num.fmtSmart(a - r, 4))
        else -> emptyList()
    }
    Output(items = listOf("Result" to res, "In words" to words, "Formula" to formula) + extra)
}
