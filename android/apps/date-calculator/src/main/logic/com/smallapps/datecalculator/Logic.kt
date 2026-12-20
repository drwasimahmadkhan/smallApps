package com.smallapps.datecalculator

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.DayOfWeek
import java.time.LocalDate
import java.time.temporal.ChronoUnit

data class Span(val days: Long, val weekdays: Long, val years: Int, val months: Int, val restDays: Int)

fun span(a0: LocalDate, b0: LocalDate, includeEnd: Boolean): Span {
    val (a, b) = if (b0.isBefore(a0)) b0 to a0 else a0 to b0
    val end = if (includeEnd) b.plusDays(1) else b
    val days = ChronoUnit.DAYS.between(a, end)
    var weekdays = days / 7 * 5
    var d = a.plusDays(days / 7 * 7)
    while (d.isBefore(end)) { if (d.dayOfWeek != DayOfWeek.SATURDAY && d.dayOfWeek != DayOfWeek.SUNDAY) weekdays++; d = d.plusDays(1) }
    val p = java.time.Period.between(a, end)
    return Span(days, weekdays, p.years, p.months, p.days)
}

private fun plural(n: Long, word: String) = if (n == 1L) "1 $word" else "${Num.fmtSmart(n.toDouble())} ${word}s"

fun buildSpec() = AppSpec(
    title = "Date Calculator",
    tagline = "Days between dates",
    fields = listOf(
        Field("a", "Start date (YYYY-MM-DD)", FieldType.DATE, Dates.today()),
        Field("b", "End date (YYYY-MM-DD)", FieldType.DATE, LocalDate.now().plusMonths(3).toString()),
        Field("inc", "Count the end date too", FieldType.CHECK, "false"),
        Field("add", "Or: add days to the start date", default = "0"),
    ),
) { v ->
    val a = Dates.parse(v["a"], "the start date")
    val b = Dates.parse(v["b"], "the end date")
    val s = span(a, b, v["inc"] == "true")
    val items = mutableListOf(
        "Days between" to Num.fmtSmart(s.days.toDouble()),
        "Years, months, days" to "${s.years} y, ${s.months} m, ${s.restDays} d",
        "Weekdays (Mon–Fri)" to Num.fmtSmart(s.weekdays.toDouble()),
        "Weeks" to "${plural(s.days / 7, "week")} ${plural(s.days % 7, "day")}",
    )
    items += "Weekend days" to Num.fmtSmart((s.days - s.weekdays).toDouble())
    val add = Num.parseInt(v["add"]?.ifBlank { "0" }, "the days to add", min = -100000, max = 100000)
    if (add != 0) items += "Start date ${if (add > 0) "+" else "−"} ${plural(Math.abs(add).toLong(), "day")}" to Dates.long(a.plusDays(add.toLong()))
    Output(items = items, note = (if (b.isBefore(a)) "The end date is before the start date, so the days are counted from ${b} to ${a}. " else "") +
        "Weekdays count Monday to Friday and ignore public holidays.")
}
