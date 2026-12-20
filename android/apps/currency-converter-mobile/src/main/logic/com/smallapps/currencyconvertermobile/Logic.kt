package com.smallapps.currencyconvertermobile

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

private val code = Regex("""^[A-Za-z]{2,6}$""")

fun checkCode(c: String, where: String): String {
    if (!code.matches(c)) fail("$where: \"$c\" is not a currency code. Use letters only, like PKR or USD.")
    return c.uppercase()
}

/** Lines like "PKR 280.5" (or "PKR = 280.5") meaning how much of that currency one unit of the base buys. */
fun parseRates(text: String?, base: String): Map<String, Double> {
    val b = base.trim().uppercase()
    val out = linkedMapOf(b to 1.0)
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.forEachIndexed { i, line ->
        val p = line.split(Regex("""[\s=:]+""")).filter { it.isNotEmpty() }
        if (p.size != 2) fail("Rate line ${i + 1}: write a code and a rate, like \"PKR 280\".")
        val c = checkCode(p[0], "Rate line ${i + 1}")
        val rate = Num.parse(p[1], "the rate for $c", positive = true, max = 1e9)
        if (rate < 1e-6) fail("The rate for $c is too small. Give rates per 1 of a stronger currency instead.")
        if (c == b) { if (rate != 1.0) fail("Rate line ${i + 1}: $b is the base currency, so its rate is 1."); return@forEachIndexed }
        if (c in out) fail("Rate line ${i + 1}: $c is listed twice. Keep one rate for it.")
        out[c] = rate
    }
    if (out.size < 2) fail("Add at least one rate.")
    return out
}

fun convert(amount: Double, from: String, rates: Map<String, Double>): Map<String, Double> {
    val r = rates[from.uppercase()] ?: fail("No rate for ${from.uppercase()}. Add it to the list.")
    return rates.mapValues { amount / r * it.value }
}

private fun show(x: Double) = Num.fmtSmart(Num.round(x, 4), 4)

fun buildSpec() = AppSpec(
    title = "Currency Converter (mobile)",
    tagline = "Offline currency conversion",
    fields = listOf(
        Field("amount", "Amount", default = "100"),
        Field("from", "From currency code", FieldType.TEXT, "USD"),
        Field("base", "Your rates are per 1 of", FieldType.TEXT, "USD"),
        Field("rates", "Rates, one per line", FieldType.MULTILINE, "PKR 280\nAED 3.6725\nSAR 3.75\nEUR 0.92\nGBP 0.79",
            help = "The rates shown are only examples. Type today's rates from your bank or exchange; they stay saved for offline use."),
    ),
) { v ->
    val base = checkCode(v["base"].orEmpty().trim().ifEmpty { fail("Enter the base currency code.") }, "Base currency")
    val rates = parseRates(v["rates"], base)
    val from = v["from"].orEmpty().trim().ifEmpty { base }.let { checkCode(it, "From currency") }
    val amount = Num.parse(v["amount"], "the amount", min = 0.0, max = 1e12)
    val res = convert(amount, from, rates)
    val perOne = convert(1.0, from, rates)
    Output(
        items = res.entries.filter { it.key != from }.take(3).map { "In ${it.key}" to show(it.value) },
        columns = listOf("Currency", "Amount", "1 $from ="), rows = res.map { listOf(it.key, show(it.value), Num.fmtSmart(Num.round(perOne.getValue(it.key), 6), 6)) },
        note = "Results use the rates you typed (the starting rates are examples, not today's). Banks and exchange shops add their own margin.",
    )
}
