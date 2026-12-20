package com.smallapps.laundrytracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.temporal.ChronoUnit

/** Rate lines like "suit, 150". Keys are lower case; the map keeps the order typed. */
fun parseRates(text: String?): LinkedHashMap<String, Pair<String, Double>> {
    val m = LinkedHashMap<String, Pair<String, Double>>()
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.forEachIndexed { i, line ->
        val p = Rows.fields(line, 2)
        if (p.size != 2 || p[0].isEmpty()) fail("Rate line ${i + 1}: write item, rate, like \"suit, 150\".")
        if (p[0].lowercase() in m) fail("Rate line ${i + 1}: ${p[0]} is listed twice.")
        m[p[0].lowercase()] = p[0] to Num.parse(p[1], "Rate on rate line ${i + 1}", min = 0.0, max = 1e6)
    }
    if (m.isEmpty()) fail("Add at least one item with its rate.")
    return m
}

/** Lines like "2026-12-01: suit 3, shirt 4" (or "3 suit"). Returns (date, item key, pieces). */
fun parseBatches(text: String?, rates: Map<String, Pair<String, Double>>, label: String): List<Triple<LocalDate, String, Int>> =
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.flatMapIndexed { i, line ->
        val k = line.indexOf(':')
        if (k <= 0) fail("$label line ${i + 1}: write the date, a colon, then items, like \"2026-12-01: suit 3, shirt 4\".")
        val date = Dates.parse(line.substring(0, k), "the date on $label line ${i + 1}".lowercase())
        val parts = line.substring(k + 1).split(",").map { it.trim() }.filter { it.isNotEmpty() }
        if (parts.isEmpty()) fail("$label line ${i + 1}: list at least one item after the colon.")
        parts.map { part ->
            val m1 = Regex("""^(\d+)\s*(\D.*)$""").matchEntire(part)
            val m2 = Regex("""^(.*\D)\s*(\d+)$""").matchEntire(part)
            val (qty, item) = when {
                m1 != null -> m1.groupValues[1] to m1.groupValues[2]
                m2 != null -> m2.groupValues[2] to m2.groupValues[1]
                else -> fail("$label line ${i + 1}: \"$part\" needs a number of pieces, like \"shirt 4\".")
            }
            val key = item.trim().lowercase()
            if (key !in rates) fail("$label line ${i + 1}: \"${item.trim()}\" has no rate. Add it to the rates list first.")
            Triple(date, key, Num.parseInt(qty, "Pieces of ${item.trim()} on $label line ${i + 1}".replaceFirstChar { it.uppercase() }, min = 1, max = 1000))
        }
    }

fun buildSpec() = AppSpec(
    title = "Laundry Tracker",
    tagline = "Clothes given to laundry",
    fields = listOf(
        Field("rates", "Rates per piece: item, rate", FieldType.MULTILINE, "suit, 150\nshirt, 60\ntrouser, 60\nbedsheet, 100\ndupatta, 50"),
        Field("given", "Given: date: item pieces, ...", FieldType.MULTILINE, "2026-12-01: suit 3, shirt 4, bedsheet 2\n2026-12-08: suit 2, dupatta 3\n2026-12-12: shirt 5"),
        Field("back", "Came back: date: item pieces, ...", FieldType.MULTILINE, "2026-12-05: suit 3, shirt 4, bedsheet 1\n2026-12-14: suit 1, dupatta 3"),
        Field("paid", "Paid to the laundry so far", default = "500"),
        Field("late", "Flag pieces out for more than (days)", default = "7"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val rates = parseRates(v["rates"])
    val given = parseBatches(v["given"], rates, "Given")
    if (given.isEmpty()) fail("Add at least one batch of clothes given.")
    val back = parseBatches(v["back"], rates, "Came back")
    val paid = Num.parse(v["paid"], "Paid", min = 0.0, max = 1e9)
    val late = Num.parseInt(v["late"], "Days", min = 1, max = 365)
    val today = Dates.parse(v["today"], "today")
    // First in, first out: pieces that come back settle the oldest pieces given.
    val out = mutableListOf<Pair<LocalDate, Int>>()   // date given, pieces still out
    val rows = rates.keys.filter { k -> given.any { it.second == k } || back.any { it.second == k } }.map { k ->
        val g = given.filter { it.second == k }.sortedBy { it.first }.map { it.first to it.third }.toMutableList()
        val gTotal = g.sumOf { it.second }; var r = back.filter { it.second == k }.sumOf { it.third }
        if (r > gTotal) fail("More ${rates[k]!!.first} came back ($r) than were given ($gTotal). Check the lists.")
        val bTotal = r
        for ((d, n) in g) { val take = minOf(n, r); r -= take; if (n - take > 0) out += d to (n - take) }
        val rate = rates[k]!!.second
        listOf(rates[k]!!.first, "$gTotal", "$bTotal", "${gTotal - bTotal}", Num.fmt(rate, 0), Num.fmt(bTotal * rate, 0))
    }
    val bill = rows.sumOf { it[5].replace(",", "").toDouble() }
    val oldest = out.minByOrNull { it.first }
    val lateCount = out.filter { ChronoUnit.DAYS.between(it.first, today) > late }.sumOf { it.second }
    Output(
        items = listOf(
            "Pieces still with laundry" to "${out.sumOf { it.second }}",
            "Out for more than $late days" to "$lateCount",
            "Oldest piece out since" to (oldest?.let { "${it.first} (${ChronoUnit.DAYS.between(it.first, today)} days)" } ?: "Nothing out"),
            "Bill for pieces back" to Num.fmt(bill, 0),
            (if (bill >= paid) "Still to pay" else "Paid in advance") to Num.fmt(Math.abs(bill - paid), 0)),
        columns = listOf("Item", "Given", "Back", "Still out", "Rate", "Amount"), rows = rows,
        note = "The bill counts pieces that came back. Pieces that come back settle the oldest ones given first.",
    )
}
