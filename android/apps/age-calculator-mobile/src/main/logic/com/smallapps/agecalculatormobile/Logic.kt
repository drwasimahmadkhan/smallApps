package com.smallapps.agecalculatormobile

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate

import java.time.Period
import java.time.temporal.ChronoUnit

data class Age(val period: Period, val days: Long, val next: LocalDate, val untilNext: Long)

fun age(birth: LocalDate, on: LocalDate): Age {
    if (on.isBefore(birth)) fail("Date of birth must be before the 'age on' date.")
    if (ChronoUnit.YEARS.between(birth, on) > 150) fail("That is an age over 150 years. Check the year of birth.")
    val p = if (birth.monthValue == 2 && birth.dayOfMonth == 29 && !on.isLeapYear && on.monthValue == 2 && on.dayOfMonth == 28)
        Period.ofYears(on.year - birth.year)
    else Period.between(birth, on)
    var next = birth.plusYears((p.years + 1).toLong())
    if (p.months == 0 && p.days == 0) next = on
    return Age(p, ChronoUnit.DAYS.between(birth, on), next, ChronoUnit.DAYS.between(on, next))
}

fun plural(n: Int, word: String) = "$n $word" + if (n == 1) "" else "s"

fun buildSpec() = AppSpec(
    title = "Age Calculator (mobile)",
    tagline = "Exact age and next birthday",
    fields = listOf(
        Field("dob", "Date of birth (YYYY-MM-DD)", FieldType.DATE, "1990-06-15"),
        Field("on", "Age on (YYYY-MM-DD)", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val a = age(Dates.parse(v["dob"], "Date of birth"), Dates.parse(v["on"], "Age on date"))
    Output(
        items = listOf(
            "Age" to "${plural(a.period.years, "year")}, ${plural(a.period.months, "month")}, ${plural(a.period.days, "day")}",
            "Next birthday" to if (a.untilNext == 0L) "Today! Happy birthday" else "${Dates.long(a.next)} (in ${plural(a.untilNext.toInt(), "day")}), turning ${a.period.years + 1}",
            "Total days" to Num.fmtSmart(a.days.toDouble()),
            "Total weeks" to Num.fmtSmart((a.days / 7).toDouble()),
            "Total months" to Num.fmtSmart((a.period.toTotalMonths()).toDouble()),
            "Born on a" to Dates.parse(v["dob"], "Date of birth").dayOfWeek.name.lowercase().replaceFirstChar { it.uppercase() },
        ),
    )
}
