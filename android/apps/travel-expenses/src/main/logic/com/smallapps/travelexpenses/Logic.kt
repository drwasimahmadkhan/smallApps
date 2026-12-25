package com.smallapps.travelexpenses

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail

data class Spend(val trip: String, val category: String, val rupees: Double)

/** Rate lines like "SAR, 75": rupees for one unit of that currency. */
fun parseRates(text: String?): Map<String, Double> {
    val m = LinkedHashMap<String, Double>()
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.forEachIndexed { i, line ->
        val p = Rows.fields(line, 2)
        if (p.size != 2 || !Regex("[A-Za-z]{2,4}").matches(p[0])) fail("Rate line ${i + 1}: write the currency code and its rate in rupees, like \"SAR, 75\".")
        val code = p[0].uppercase()
        if (m.containsKey(code)) fail("Rate line ${i + 1}: $code is listed twice; keep one rate per currency.")
        m[code] = Num.parse(p[1], "Rate for $code", positive = true, max = 100000.0)
    }
    return m
}

/** "24000", "24,000", "Rs 24000", "SAR 4200" or "4200 SAR" -> rupees. */
fun toRupees(s: String, rates: Map<String, Double>, line: Int): Double {
    val t = s.trim()
    val front = Regex("""^([A-Za-z]{2,4})\.?\s*([^A-Za-z]+)$""").matchEntire(t)
    val back = Regex("""^([^A-Za-z]+?)\s*([A-Za-z]{2,4})$""").matchEntire(t)
    val (code, num) = when {
        front != null -> front.groupValues[1] to front.groupValues[2]
        back != null -> back.groupValues[2] to back.groupValues[1]
        t.none { it.isLetter() } -> "PKR" to t
        else -> fail("Line $line: write the amount like 24000 or SAR 4200.")
    }
    val n = Num.parse(num, "Amount on line $line", positive = true, max = 1e10)
    val c = code.uppercase()
    if (c == "RS" || c == "PKR") return n
    return n * (rates[c] ?: fail("Line $line uses $c. Add its rupee rate, like \"$c, 75\"."))
}

fun buildSpec() = AppSpec(
    title = "Travel Expenses",
    tagline = "Spend per trip",
    fields = listOf(
        Field("spend", "Spending: trip, category, amount", FieldType.MULTILINE,
            "Murree, Travel, 9000\nMurree, Hotel, 24000\nMurree, Food, 11500\nUmrah, Tickets, 380000\nUmrah, Hotel, SAR 4200\nUmrah, Food, SAR 1300\nUmrah, Gifts, SAR 900",
            help = "Amounts are in rupees unless you write a currency code, like SAR 4200."),
        Field("budgets", "Budgets: trip, budget in rupees, travellers", FieldType.MULTILINE, "Murree, 50000, 4\nUmrah, 800000, 2"),
        Field("rates", "Exchange rates: currency, rupees for 1", FieldType.MULTILINE, "SAR, 75\nAED, 76"),
    ),
) { v ->
    val rates = parseRates(v["rates"])
    val spend = v["spend"].orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = line.split(",", limit = 3).map { it.trim() }
        if (p.size != 3 || p[0].isEmpty()) fail("Line ${i + 1}: write trip, category, amount, like \"Murree, Hotel, 24000\".")
        Spend(p[0], p[1].ifEmpty { "Other" }, toRupees(p[2], rates, i + 1))
    }
    val budgets = LinkedHashMap<String, Pair<Double, Int>>()
    v["budgets"].orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.forEachIndexed { i, line ->
        val p = Rows.fields(line, 2..3)
        if (p.size !in 2..3 || p[0].isEmpty()) fail("Budget line ${i + 1}: write trip, budget, travellers, like \"Murree, 50000, 4\" (no commas inside numbers).")
        val tripKey = p[0].lowercase()
        if (budgets.containsKey(tripKey)) fail("Budget line ${i + 1}: ${p[0]} is listed twice; keep one budget per trip.")
        budgets[tripKey] = Num.parse(p[1], "Budget on budget line ${i + 1}", min = 0.0, max = 1e10) to
            (p.getOrNull(2)?.let { Num.parseInt(it, "Travellers on budget line ${i + 1}", min = 1, max = 500) } ?: 1)
    }
    if (spend.isEmpty() && budgets.isEmpty()) fail("Add some spending or a trip budget.")
    val names = LinkedHashMap<String, String>()
    spend.forEach { names.putIfAbsent(it.trip.lowercase(), it.trip) }
    v["budgets"].orEmpty().lines().map { it.split(",")[0].trim() }.filter { it.isNotEmpty() }.forEach { names.putIfAbsent(it.lowercase(), it) }
    val total = spend.sumOf { it.rupees }
    val rows = names.map { (key, name) ->
        val l = spend.filter { it.trip.lowercase() == key }
        val spent = l.sumOf { it.rupees }; val b = budgets[key]
        val top = l.groupBy { it.category.lowercase() }.map { (_, c) -> c[0].category to c.sumOf { it.rupees } }.maxByOrNull { it.second }
        listOf(name, Num.fmt(spent, 0), if (b == null || b.first == 0.0) "—" else Num.fmt(b.first, 0),
            if (b == null || b.first == 0.0) "—" else if (spent > b.first) "${Num.fmt(spent - b.first, 0)} over" else "${Num.fmt(b.first - spent, 0)} left",
            Num.fmt(spent / (b?.second ?: 1), 0), top?.let { "${it.first} ${Num.fmt(it.second, 0)}" } ?: "—")
    }
    val cats = spend.groupBy { it.category.lowercase() }.map { (_, c) -> c[0].category to c.sumOf { it.rupees } }.sortedByDescending { it.second }
    Output(
        items = listOf(
            "Spent on all trips" to Num.fmt(total, 0),
            "Over budget" to rows.filter { it[3].endsWith("over") }.joinToString(", ") { "${it[0]} (${it[3].removeSuffix(" over")})" }.ifEmpty { "None" },
            "Biggest trip" to (rows.maxByOrNull { it[1].replace(",", "").toDouble() }?.takeIf { total > 0 }?.let { "${it[0]} (${it[1]})" } ?: "—"),
            "Top category" to (cats.firstOrNull()?.let { "${it.first} (${Num.fmt(it.second, 0)})" } ?: "—")),
        columns = listOf("Trip", "Spent", "Budget", "Left", "Per person", "Biggest cost"), rows = rows,
        text = if (cats.isEmpty()) null else "By category, all trips:\n" + cats.joinToString("\n") { "${it.first}: ${Num.fmt(it.second, 0)} (${Num.pct(it.second / total * 100, 0)})" },
        note = "All totals are in rupees. Foreign amounts use the rates you enter, so use the rate you actually paid. A trip with no budget line counts as one traveller.",
    )
}
