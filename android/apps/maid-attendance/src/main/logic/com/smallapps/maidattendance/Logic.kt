package com.smallapps.maidattendance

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

val OFF = listOf("No weekly off") + DayOfWeek.values().map { it.name.lowercase().replaceFirstChar { c -> c.uppercase() } }

/** Day numbers typed as "6, 7, 20" or "6 7 20"; a day typed twice counts once. */
fun dayList(text: String?, ym: YearMonth, label: String): Set<Int> =
    text.orEmpty().split(Regex("""[\s,]+""")).filter { it.isNotEmpty() }.map { Num.parseInt(it, label, min = 1, max = ym.lengthOfMonth()) }.toSet()

fun days(n: Double) = Num.fmtSmart(n) + if (n == 1.0) " day" else " days"

fun buildSpec() = AppSpec(
    title = "Maid Attendance",
    tagline = "Domestic help attendance and pay",
    fields = listOf(
        Field("month", "Month (YYYY-MM)", FieldType.TEXT, Dates.today().substring(0, 7)),
        Field("pay", "Monthly pay", default = "25000"),
        Field("off", "Weekly day off", FieldType.SELECT, "Sunday", OFF),
        Field("absent", "Days absent (day numbers)", FieldType.TEXT, "6, 7, 20"),
        Field("half", "Half days (day numbers)", FieldType.TEXT, "", help = "Days the helper came for only half the time; each counts as half a day off."),
        Field("leave", "Paid leaves allowed per month", default = "2"),
        Field("advance", "Advance already given", default = "0"),
        Field("extra", "Extra days worked on the day off", default = "0", help = "Paid at the per-day rate."),
    ),
) { v ->
    val ym = month(v["month"])
    val offDay = OFF.indexOf(v["off"]).let { if (it <= 0) null else DayOfWeek.of(it) }
    val work = (1..ym.lengthOfMonth()).filter { offDay == null || ym.atDay(it).dayOfWeek != offDay }.toSet()
    val absent = dayList(v["absent"], ym, "Absent day")
    val half = dayList(v["half"], ym, "Half day")
    (absent intersect half).firstOrNull()?.let { fail("Day $it is listed as both absent and a half day.") }
    val counted = absent.intersect(work); val halfCounted = half.intersect(work)
    val off = counted.size + halfCounted.size * 0.5
    val pay = Num.parse(v["pay"], "Monthly pay", min = 0.0, max = 1e9)
    val perDay = pay / work.size
    val leave = Num.parseInt(v["leave"], "Paid leaves", min = 0, max = 31)
    val unpaid = (off - leave).coerceAtLeast(0.0)
    val adv = Num.parse(v["advance"], "Advance", min = 0.0, max = 1e9)
    val offDays = ym.lengthOfMonth() - work.size
    val extra = Num.parseInt(v["extra"]?.ifBlank { "0" }, "Extra days", min = 0, max = 31)
    if (extra > offDays) fail(if (offDays == 0) "There is no weekly off day, so there can be no extra days." else "There are only $offDays off days this month.")
    val due = pay - unpaid * perDay + extra * perDay - adv
    val ignored = (absent.size - counted.size) + (half.size - halfCounted.size)
    Output(
        items = listOf("Pay this month" to Num.fmt(due), "Days worked" to "${Num.fmtSmart(work.size - off)} of ${work.size}", "Unpaid days" to Num.fmtSmart(unpaid),
            "Pay per day" to Num.fmt(perDay), "Paid leaves used" to "${Num.fmtSmart(minOf(leave.toDouble(), off))} of $leave"),
        columns = listOf("Line", "Amount"),
        rows = listOf(listOf("Monthly pay", Num.fmt(pay)), listOf("− ${days(unpaid)} unpaid", Num.fmt(unpaid * perDay)), listOf("+ ${days(extra.toDouble())} extra", Num.fmt(extra * perDay)),
            listOf("− Advance", Num.fmt(adv)), listOf("Pay due", Num.fmt(due))),
        note = "Pay per day is the monthly pay divided by the ${work.size} working days of this month. " +
            (if (ignored > 0) "$ignored day(s) you listed fell on the weekly off day and were not counted. " else "") +
            (if (due < 0) "The advance is more than this month's pay; the rest carries to next month." else ""),
    )
}
