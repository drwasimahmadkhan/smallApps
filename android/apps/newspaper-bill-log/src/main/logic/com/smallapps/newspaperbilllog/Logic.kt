package com.smallapps.newspaperbilllog

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.DayOfWeek
import java.time.YearMonth

fun month(s: String?): YearMonth {
    val ym = try { YearMonth.parse(s?.trim() ?: "") } catch (e: Exception) { fail("Enter the month as YYYY-MM, for example 2026-12.") }
    if (ym.year !in 1900..2200) fail("The month must be between the years 1900 and 2200.")
    return ym
}

fun days(text: String?, ym: YearMonth): Set<Int> = text.orEmpty().split(Regex("""[\s,]+""")).filter { it.isNotEmpty() }
    .map { Num.parseInt(it, "Missed day", min = 1, max = ym.lengthOfMonth()) }.toSet()

fun buildSpec() = AppSpec(
    title = "Newspaper Bill Log",
    tagline = "Daily paper and monthly bill",
    fields = listOf(
        Field("month", "Month (YYYY-MM)", FieldType.TEXT, Dates.today().substring(0, 7)),
        Field("week", "Price Monday to Saturday", default = "40"),
        Field("sun", "Price on Sunday", default = "50"),
        Field("missed", "Days not delivered (day numbers)", FieldType.TEXT, "3, 17", help = "Separate with commas or spaces."),
        Field("fee", "Monthly delivery charge", default = "100"),
        Field("paid", "Already paid", default = "0"),
    ),
) { v ->
    val ym = month(v["month"]); val miss = days(v["missed"], ym)
    val week = Num.parse(v["week"], "Weekday price", min = 0.0, max = 1e6); val sun = Num.parse(v["sun"], "Sunday price", min = 0.0, max = 1e6)
    val got = (1..ym.lengthOfMonth()).filter { it !in miss }.map { ym.atDay(it) }
    val sundays = got.count { it.dayOfWeek == DayOfWeek.SUNDAY }
    val papers = sundays * sun + (got.size - sundays) * week
    val fee = Num.parse(v["fee"]?.ifBlank { "0" }, "Delivery charge", min = 0.0, max = 1e6)
    val paid = Num.parse(v["paid"]?.ifBlank { "0" } ?: "0", "Already paid", min = 0.0, max = 1e9)
    val all = (1..ym.lengthOfMonth()).map { ym.atDay(it) }
    val full = all.count { it.dayOfWeek == DayOfWeek.SUNDAY } * sun + all.count { it.dayOfWeek != DayOfWeek.SUNDAY } * week
    val bill = papers + fee
    Output(
        items = listOf("Papers delivered" to "${got.size}", "Bill" to Num.fmt(papers + fee), "Papers" to Num.fmt(papers), "Missed" to "${miss.size}",
            "Saved by missed days" to Num.fmt(full - papers),
            (if (bill >= paid) "Still to pay" else "Paid in advance") to Num.fmt(Math.abs(bill - paid))),
        columns = listOf("Kind", "Count", "Amount"),
        rows = listOf(listOf("Weekdays", "${got.size - sundays}", Num.fmt((got.size - sundays) * week)), listOf("Sundays", "$sundays", Num.fmt(sundays * sun)), listOf("Delivery", "", Num.fmt(fee)),
            listOf("Missed (not charged)", "${miss.size}", Num.fmt(full - papers)), listOf("Bill", "${got.size}", Num.fmt(bill))),
    )
}
