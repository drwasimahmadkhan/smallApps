package com.smallapps.zakatcalculatormobile

import com.smallapps.common.fail
import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output

const val TOLA_GRAMS = 11.6638
const val NISAB_GOLD_GRAMS = 87.48
const val NISAB_SILVER_GRAMS = 612.36

data class Zakat(val net: Double, val nisab: Double, val due: Double) {
    val eligible get() = nisab > 0 && net >= nisab
}

fun zakat(
    cash: Double, business: Double, receivables: Double, goldTola: Double, goldRatePerTola: Double,
    silverTola: Double, silverRatePerTola: Double, debts: Double, goldStandard: Boolean,
): Zakat {
    val assets = cash + business + receivables + goldTola * goldRatePerTola + silverTola * silverRatePerTola
    val net = maxOf(0.0, assets - debts)
    val nisab = if (goldStandard) NISAB_GOLD_GRAMS / TOLA_GRAMS * goldRatePerTola else NISAB_SILVER_GRAMS / TOLA_GRAMS * silverRatePerTola
    val due = if (nisab > 0 && net >= nisab) net * 0.025 else 0.0
    return Zakat(net, nisab, due)
}

fun buildSpec() = AppSpec(
    title = "Zakat Calculator (mobile)",
    tagline = "Zakat on assets with nisab",
    fields = listOf(
        Field("cash", "Cash and bank balance", default = "200000"),
        Field("business", "Business stock (sale value)", default = "0"),
        Field("receivables", "Money owed to you", default = "0"),
        Field("gold", "Gold (tola)", default = "2"),
        Field("goldRate", "Gold rate per tola", default = "350000"),
        Field("silver", "Silver (tola)", default = "0"),
        Field("silverRate", "Silver rate per tola", default = "4000"),
        Field("debts", "Debts due now", default = "0"),
        Field("standard", "Nisab standard", FieldType.SELECT, "Silver", listOf("Silver", "Gold")),
    ),
) { v ->
    fun n(id: String, label: String) = Num.parse(v[id]?.ifBlank { "0" }, label, min = 0.0, max = 1e13)
    val gold = v["standard"] == "Gold"
    if (n(if (gold) "goldRate" else "silverRate", "Rate") <= 0) fail("Enter the ${if (gold) "gold" else "silver"} rate per tola; nisab is worked out from it.")
    val z = zakat(
        n("cash", "Cash"), n("business", "Business stock"), n("receivables", "Receivables"),
        n("gold", "Gold"), n("goldRate", "Gold rate"), n("silver", "Silver"), n("silverRate", "Silver rate"),
        n("debts", "Debts"), v["standard"] == "Gold",
    )
    Output(
        items = listOf(
            "Zakat due" to Num.fmt(z.due),
            "Net zakatable wealth" to Num.fmt(z.net),
            "Nisab threshold" to Num.fmt(z.nisab),
            "Above nisab?" to if (z.eligible) "Yes" else "No",
        ),
        columns = listOf("Item", "Value"),
        rows = listOf("Cash and bank" to n("cash", "Cash"), "Business stock" to n("business", "Business stock"), "Money owed to you" to n("receivables", "Receivables"),
            "Gold" to n("gold", "Gold") * n("goldRate", "Gold rate"), "Silver" to n("silver", "Silver") * n("silverRate", "Silver rate"), "Less debts" to -n("debts", "Debts"))
            .map { (k, x) -> listOf(k, Num.fmt(x)) },
        note = "Nisab is 52.5 tola (612.36 g) of silver or 7.5 tola (87.48 g) of gold. Zakat is due on wealth at or above nisab held for one lunar year. Ask a scholar for special cases.",
    )
}
