package com.smallapps.goldratecalculator

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

const val TOLA_G = 11.6638038

/** Value of gold given weight, its karat and the market rate of 24K per tola. */
fun goldValue(grams: Double, karat: Int, rate24PerTola: Double, makingPct: Double): Pair<Double, Double> {
    val pure = grams * karat / 24.0
    val value = pure / TOLA_G * rate24PerTola
    return value to value * makingPct / 100
}

fun toGrams(tola: Double, masha: Double, ratti: Double, grams: Double) = tola * TOLA_G + masha * TOLA_G / 12 + ratti * TOLA_G / 96 + grams

fun buildSpec() = AppSpec(
    title = "Gold Rate Calculator",
    tagline = "Value by tola and karat",
    fields = listOf(
        Field("rate", "Today's 24K rate per tola", default = "350000", help = "Example rate only; enter today's rate from your jeweller or the sarafa association."),
        Field("tola", "Weight: tola", default = "1"),
        Field("masha", "masha", default = "0"),
        Field("ratti", "ratti", default = "0"),
        Field("grams", "extra grams", default = "0"),
        Field("karat", "Karat", FieldType.SELECT, "22", listOf("24", "22", "21", "18", "14")),
        Field("making", "Making charges (%)", default = "0"),
        Field("cut", "Deduction when selling back (%)", default = "0", help = "Shops often cut a few percent for impurity or wastage."),
    ),
) { v ->
    val g = toGrams(
        Num.parse(v["tola"]?.ifBlank { "0" }, "Tola", min = 0.0, max = 1e6), Num.parse(v["masha"]?.ifBlank { "0" }, "Masha", min = 0.0, max = 1e6),
        Num.parse(v["ratti"]?.ifBlank { "0" }, "Ratti", min = 0.0, max = 1e6), Num.parse(v["grams"]?.ifBlank { "0" }, "Grams", min = 0.0, max = 1e6),
    )
    if (g <= 0) fail("Enter the weight of the gold.")
    val karat = v["karat"]?.toIntOrNull()?.takeIf { it in 1..24 } ?: fail("Choose the karat.")
    val rate = Num.parse(v["rate"], "Gold rate", positive = true, max = 1e9)
    val (value, making) = goldValue(g, karat, rate, Num.parse(v["making"]?.ifBlank { "0" }, "Making charges", min = 0.0, max = 100.0))
    val cut = Num.parse(v["cut"]?.ifBlank { "0" }, "Selling deduction", min = 0.0, max = 100.0)
    Output(
        items = listOf(
            "Gold value" to Num.fmt(value),
            "If you sell it" to Num.fmt(value * (1 - cut / 100)),
            "With making charges" to Num.fmt(value + making),
            "Weight" to Num.fmt(g, 3) + " g (" + Num.fmt(g / TOLA_G, 3) + " tola)",
            "Pure gold" to Num.fmt(g * karat / 24, 3) + " g (" + Num.fmt(karat / 24.0 * 100, 1) + "%)",
            "24K rate per 10 g" to Num.fmt(rate / TOLA_G * 10),
            "${karat}K rate per tola" to Num.fmt(rate * karat / 24),
        ),
        note = "1 tola = 11.664 g = 12 masha = 96 ratti. Value is the pure gold at the 24K rate; a jeweller's own 22K or 21K rate may differ a little. Shops may deduct for impurity or wastage when buying back.",
    )
}
