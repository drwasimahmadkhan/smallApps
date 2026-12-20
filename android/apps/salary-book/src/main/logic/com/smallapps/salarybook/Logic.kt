package com.smallapps.salarybook

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail

data class Staff(val name: String, val salary: Double, val absent: Double, val advance: Double, val overtime: Double, val line: Int = 0)

/** Lines like "Imran, 32000, 2, 5000, 6" (name, monthly salary, days absent, advance taken, overtime hours). */
fun parseStaff(text: String?): List<Staff> {
    val out = text.orEmpty().lines().withIndex().filter { it.value.isNotBlank() }.map { (i, line) ->
        val p = Rows.fields(line.trim(), 2..5)
        if (p.size !in 2..5 || p[0].isEmpty()) fail("Line ${i + 1}: write name, salary, days absent, advance, overtime hours, like \"Imran, 32000, 2, 5000, 6\".")
        fun opt(k: Int, label: String, max: Double? = null) = p.getOrNull(k)?.takeIf { it.isNotEmpty() }?.let { Num.parse(it, "$label on line ${i + 1}", min = 0.0, max = max) } ?: 0.0
        Staff(p[0], Num.parse(p[1], "Salary on line ${i + 1}", positive = true, max = 1e9), opt(2, "Days absent", 31.0), opt(3, "Advance", 1e9), opt(4, "Overtime hours", 400.0), i + 1)
    }
    if (out.isEmpty()) fail("Add at least one staff member.")
    return out
}

fun buildSpec() = AppSpec(
    title = "Salary Book",
    tagline = "Staff payments",
    fields = listOf(
        Field("staff", "Staff: name, salary, days absent, advance, overtime hours", FieldType.MULTILINE,
            "Imran, 32000, 2, 5000, 6\nShazia, 28000, 0, 0, 0\nAkbar, 37000, 1, 10000, 12\nTariq (helper), 25000, 4"),
        Field("days", "Days counted per month", default = "30"),
        Field("hours", "Working hours per day (for overtime)", default = "8"),
        Field("ot", "Overtime rate (× normal hourly pay)", default = "1"),
    ),
) { v ->
    val staff = parseStaff(v["staff"])
    val days = Num.parseInt(v["days"], "Days per month", min = 20, max = 31)
    val hours = Num.parse(v["hours"], "Hours per day", positive = true, max = 24.0)
    val rate = Num.parse(v["ot"], "Overtime rate", min = 0.0, max = 5.0)
    var cuts = 0.0; var ots = 0.0
    val rows = staff.map { s ->
        val day = s.salary / days
        if (s.absent > days) fail("Line ${s.line}: ${s.name} has ${Num.fmtSmart(s.absent)} days absent, more than the $days days counted per month.")
        val cut = Num.round(day * s.absent, 0)
        val ot = Num.round(day / hours * rate * s.overtime, 0)
        val net = s.salary - cut + ot - s.advance
        cuts += cut; ots += ot
        listOf(s.name, Num.fmt(s.salary, 0), if (cut > 0) "−${Num.fmt(cut, 0)}" else "0", if (ot > 0) "+${Num.fmt(ot, 0)}" else "0", if (s.advance > 0) "−${Num.fmt(s.advance, 0)}" else "0", Num.fmt(net, 0))
    }
    val total = rows.sumOf { it[5].replace(",", "").toDouble() }
    Output(
        items = listOf("Total to pay" to Num.fmt(total, 0), "Advances recovered" to Num.fmt(staff.sumOf { it.advance }, 0), "Staff" to "${staff.size}",
            "Salaries before changes" to Num.fmt(staff.sumOf { it.salary }, 0), "Absence deductions" to Num.fmt(cuts, 0), "Overtime paid" to Num.fmt(ots, 0)) +
            rows.filter { it[5].startsWith("-") }.map { "Advance not fully covered" to "${it[0]} still owes ${it[5].drop(1)}" },
        columns = listOf("Name", "Salary", "Absent", "Overtime", "Advance", "Pay"), rows = rows,
        note = "A day's pay is salary ÷ days per month. Agree the rules for leave and overtime with your staff.",
    )
}
