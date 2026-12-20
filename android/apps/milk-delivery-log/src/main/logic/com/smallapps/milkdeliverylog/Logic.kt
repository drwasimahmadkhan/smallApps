package com.smallapps.milkdeliverylog

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.YearMonth

fun month(s: String?): YearMonth {
    val ym = try { YearMonth.parse(s?.trim() ?: "") } catch (e: Exception) { fail("Enter the month as YYYY-MM, for example 2026-12.") }
    if (ym.year !in 1900..2200) fail("The month must be between the years 1900 and 2200.")
    return ym
}

/** Lines like "5: 0" or "12 2.5": the day of the month and the litres that day, when it differs from the usual. */
fun dayChanges(text: String?, ym: YearMonth, label: String): Map<Int, Double> {
    val out = sortedMapOf<Int, Double>()
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.forEachIndexed { i, line ->
        val p = line.split(Regex("""[\s:=,]+""")).filter { it.isNotEmpty() }
        if (p.size != 2) fail("$label line ${i + 1}: write the day and the amount, like \"5: 0\".")
        val day = Num.parseInt(p[0], "Day on line ${i + 1}", min = 1, max = ym.lengthOfMonth())
        if (day in out) fail("$label line ${i + 1}: day $day is listed twice.")
        out[day] = Num.parse(p[1], "Amount on line ${i + 1}", min = 0.0, max = 1000.0)
    }
    return out
}

fun buildSpec() = AppSpec(
    title = "Milk Delivery Log",
    tagline = "Daily milk quantity and bill",
    fields = listOf(
        Field("month", "Month (YYYY-MM)", FieldType.TEXT, Dates.today().substring(0, 7)),
        Field("usual", "Usual litres per day", default = "2"),
        Field("rate", "Price per litre", default = "220"),
        Field("changes", "Days that were different: day, litres", FieldType.MULTILINE, "4: 0\n15: 3\n16: 3", help = "Use 0 for a day with no delivery."),
        Field("paid", "Already paid this month", default = "0"),
    ),
) { v ->
    val ym = month(v["month"])
    val usual = Num.parse(v["usual"], "Usual litres", min = 0.0, max = 1000.0)
    val rate = Num.parse(v["rate"], "Price per litre", min = 0.0, max = 1e6)
    val ch = dayChanges(v["changes"], ym, "Changes")
    val n = ym.lengthOfMonth()
    val litres = (1..n).sumOf { ch[it] ?: usual }
    val usualDays = n - ch.size
    val delivered = (1..n).count { (ch[it] ?: usual) > 0.0 }
    val bill = litres * rate; val paid = Num.parse(v["paid"], "Already paid", min = 0.0, max = 1e12)
    Output(
        items = listOf("Total milk" to "${Num.fmtSmart(litres, 2)} L", "Bill" to Num.fmt(bill), (if (bill >= paid) "Still to pay" else "Paid in advance") to Num.fmt(Math.abs(bill - paid)),
            "Delivery days" to "$delivered of $n",
            "Average per delivery day" to "${Num.fmtSmart(if (delivered == 0) 0.0 else litres / delivered, 2)} L",
            "Days with no milk" to "${n - delivered}"),
        columns = listOf("Date", "Litres", "Amount"),
        rows = ch.map { (d, l) -> listOf(ym.atDay(d).toString(), Num.fmtSmart(l, 2), Num.fmt(l * rate)) } +
            listOf(listOf("Other $usualDays days at ${Num.fmtSmart(usual, 2)} L", Num.fmtSmart(usualDays * usual, 2), Num.fmt(usualDays * usual * rate)),
                listOf("Month total", Num.fmtSmart(litres, 2), Num.fmt(bill))),
    )
}
