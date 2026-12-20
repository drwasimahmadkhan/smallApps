package com.smallapps.currencyquickconvert

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

const val TO_HOME = "Foreign to home (what does this cost me?)"
const val TO_LOCAL = "Home to foreign (how much will I get?)"

fun code(s: String?, label: String): String {
    val c = s.orEmpty().trim().uppercase()
    if (!Regex("^[A-Z]{3}$").matches(c)) fail("Write $label as a 3-letter code, like AED, SAR or PKR.")
    return c
}

/**
 * "1, 5, 10, 50" or "100 1,000 10,000" -> amounts for the quick table. Amounts are separated by spaces, ";" or ", ";
 * a comma inside a number is a thousands separator (1,000 or 1,00,000), and "1,5,10" is read as three amounts, not 1,510.
 */
fun parseLadder(s: String?): List<Double> {
    val parts = s.orEmpty().split(Regex(""",\s+|;|\s+""")).flatMap { t ->
        if (t.contains(",") && !Regex("""^\d{1,3}(,\d{2})*,\d{3}(\.\d+)?$""").matches(t)) {
            if (Regex("""^[\d.]+(,[\d.]+)+$""").matches(t) && t.split(",").all { it.length <= 3 } && t.split(",").drop(1).any { it.length != 3 }) t.split(",") else listOf(t)
        } else listOf(t)
    }.map { it.trim() }.filter { it.isNotEmpty() }
    if (parts.isEmpty()) fail("Add a few amounts for the quick table, like \"1, 10, 100\".")
    if (parts.size > 20) fail("Use 20 amounts or fewer in the quick table.")
    return parts.map { Num.parse(it, "Quick table amount \"$it\"", positive = true, max = 1e12) }
}

/**
 * [rate] is home currency per 1 unit of the local currency. The card or exchange fee is a percentage on top of
 * what you pay in home currency. Returns (plain, with fee) in the target currency.
 */
fun convert(amount: Double, rate: Double, feePct: Double, toHome: Boolean): Pair<Double, Double> =
    if (toHome) amount * rate to amount * rate * (1 + feePct / 100)
    else amount / rate to amount / (rate * (1 + feePct / 100))

fun buildSpec() = AppSpec(
    title = "Currency Quick Convert",
    tagline = "Convert while travelling",
    fields = listOf(
        Field("amount", "Amount", default = "250"),
        Field("dir", "Convert", FieldType.SELECT, TO_HOME, listOf(TO_HOME, TO_LOCAL)),
        Field("local", "Currency where you are", FieldType.TEXT, "AED"),
        Field("home", "Your home currency", FieldType.TEXT, "PKR"),
        Field("rate", "Rate: 1 unit of the local currency = how much home currency", default = "76.5",
            help = "Example rate only. Type the rate on your exchange receipt or in your bank app."),
        Field("fee", "Card or exchange charge (%)", default = "4",
            help = "Example only: banks add a few percent on card spending abroad. Check your bank's schedule of charges. Use 0 for cash already exchanged."),
        Field("ladder", "Quick table amounts", FieldType.TEXT, "1, 5, 10, 20, 50, 100, 200, 500", help = "Separate with \", \" or spaces. 1,000 is read as one thousand."),
    ),
) { v ->
    val local = code(v["local"], "the local currency"); val home = code(v["home"], "your home currency")
    if (local == home) fail("The local and home currencies are the same.")
    val amount = Num.parse(v["amount"], "Amount", min = 0.0, max = 1e12)
    // Floor of 0.00000001 so 1 / rate and amount / rate stay finite and readable (1 Iranian rial is about 0.000007 PKR).
    val rate = Num.parse(v["rate"], "Rate", min = 1e-8, max = 1e7)
    val fee = Num.parse(v["fee"], "Card or exchange charge", min = 0.0, max = 50.0)
    val ladder = parseLadder(v["ladder"])
    val toHome = v["dir"] != TO_LOCAL
    val (from, to) = if (toHome) local to home else home to local
    val (plain, withFee) = convert(amount, rate, fee, toHome)
    fun m(n: Double) = Num.fmt(n, 2)
    Output(
        items = listOf(
            "${Num.fmtSmart(amount, 2)} $from is" to "${m(plain)} $to",
            (if (toHome) "With the ${Num.fmtSmart(fee, 2)}% charge you pay" else "With the ${Num.fmtSmart(fee, 2)}% charge you get") to "${m(withFee)} $to",
            "The charge costs" to "${m(Math.abs(withFee - plain))} $to",
            "Rate after the charge" to "1 $local = ${Num.fmtSmart(rate * (1 + fee / 100), 4)} $home",
            "The other way" to "1 $home = ${Num.fmtSmart(1 / rate, 4)} $local",
        ),
        columns = listOf(from, to, "$to with charge"),
        rows = ladder.map { a -> val (p, f) = convert(a, rate, fee, toHome); listOf(Num.fmtSmart(a, 2), m(p), m(f)) },
        note = "Rates and charges here are what you typed, not live rates. Shops and money changers may use a different rate.",
    )
}
