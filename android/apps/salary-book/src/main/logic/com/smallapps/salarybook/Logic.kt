package com.smallapps.salarybook

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

data class Staff(val name: String, val salary: Double, val absent: Double, val advance: Double, val overtime: Double)

private val FIELD_COMMA = Regex(""",\s+""")

private fun normalizeNumber(raw: String, label: String): String {
    val t = raw.trim()
    if (t.isEmpty()) fail("Enter a valid number for $label.")
    val m = Regex("""^([+-]?)(\d[\d,]*(?:\.\d+)?)$""").matchEntire(t) ?: return t
    val sign = m.groupValues[1]; val body = m.groupValues[2]
    if (!body.contains(',')) return t
    fun groupsOk(gs: List<String>): Boolean {
        if (gs.any { it.isEmpty() || !it.all { c -> c.isDigit() } }) return false
        if (gs.size == 1) return true
        val western = gs.first().length in 1..3 && gs.drop(1).all { it.length == 3 }
        val southAsian = gs.first().length in 1..3 && gs.subList(1, gs.size - 1).all { it.length == 2 } && gs.last().length == 3
        return western || southAsian
    }
    if (body.contains('.')) {
        val dot = body.indexOf('.')
        val whole = body.substring(0, dot); val frac = body.substring(dot + 1)
        val gs = whole.split(',')
        if (!groupsOk(gs)) fail("Enter a valid number for $label.")
        return sign + gs.joinToString("") + "." + frac
    }
    val gs = body.split(',')
    if (gs.any { it.isEmpty() || !it.all { c -> c.isDigit() } }) fail("Enter a valid number for $label.")
    if (gs.size == 2 && gs[1].length != 3) return sign + gs[0] + "." + gs[1]
    if (!groupsOk(gs)) fail("Enter a valid number for $label.")
    return sign + gs.joinToString("")
}

private fun splitFields(line: String): List<String> =
    (if (FIELD_COMMA.containsMatchIn(line)) line.split(FIELD_COMMA) else line.split(",")).map { it.trim() }

/** Lines like "Imran, 32000, 2, 5000, 6" (name, monthly salary, days absent, advance taken, overtime hours). */
fun parseStaff(text: String?): List<Staff> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val raw = splitFields(line)
        val p = if (raw.size == 4 && raw[2].contains(',')) listOf(raw[0], raw[1], "0", raw[2], raw[3]) else raw
        if (p.size !in 2..5 || p[0].isEmpty()) fail("Line ${i + 1}: write name, salary, days absent, advance, overtime hours, like \"Imran, 32000, 2, 5000, 6\".")
        fun opt(k: Int, label: String, max: Double? = null) = p.getOrNull(k)?.takeIf { it.isNotEmpty() }?.let {
            val l = "$label on line ${i + 1}"
            Num.parse(normalizeNumber(it, l), l, min = 0.0, max = max)
        } ?: 0.0
        val salaryLabel = "Salary on line ${i + 1}"
        val salary = Num.parse(normalizeNumber(p[1], salaryLabel), salaryLabel, positive = true, max = 1e9)
        Staff(p[0], salary, opt(2, "Days absent", 31.0), opt(3, "Advance", 1e9), opt(4, "Overtime hours", 400.0))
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
        val cut = Num.round(day * minOf(s.absent, days.toDouble()), 0)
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
