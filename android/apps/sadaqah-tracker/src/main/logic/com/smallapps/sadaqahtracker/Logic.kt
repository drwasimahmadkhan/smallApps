package com.smallapps.sadaqahtracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.YearMonth

data class Gift(val date: LocalDate, val amount: Double, val to: String)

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

/** Lines like "2026-12-04, 3000, Ration for Bashir" (who or what it was for is optional). */
fun parseGifts(text: String?): List<Gift> =
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = splitFields(line)
        if (p.size < 2) fail("Line ${i + 1}: write date, amount and who it was for, like \"2026-12-04, 3000, Masjid box\".")
        val amountLabel = "Amount on line ${i + 1}"
        val amount = Num.parse(normalizeNumber(p[1], amountLabel), amountLabel, positive = true, max = 1e10)
        Gift(Dates.parse(p[0], "the date on line ${i + 1}"), amount, p.drop(2).joinToString(", ").trim().ifEmpty { null } ?: "—")
    }

/** "6000" is a fixed amount a month; "5%" is that share of the monthly income. */
fun monthlyTarget(target: String?, income: Double?): Double? {
    val t = target?.trim().orEmpty()
    if (t.isEmpty()) return null
    if (t.endsWith("%")) {
        val pct = Num.parse(t.dropLast(1), "Target percent", positive = true, max = 100.0)
        return ((income ?: fail("Enter your monthly income to use a percent target.")) * pct / 100).takeIf { it > 0 }
    }
    return Num.parse(t, "Monthly target", min = 0.0, max = 1e10).takeIf { it > 0 }   // 0 means no target
}

fun buildSpec() = AppSpec(
    title = "Sadaqah Tracker",
    tagline = "Charity log",
    fields = listOf(
        Field("log", "Sadaqah given: date, amount, for whom", FieldType.MULTILINE,
            "2026-10-02, 1500, Masjid box\n2026-10-16, 5000, Neighbour's medicine\n2026-11-06, 2000, Edhi\n2026-11-20, 1000, Madrassa\n2026-12-04, 3000, Ration for Bashir\n2026-12-11, 1500, Masjid box"),
        Field("target", "Monthly target (amount, or % of income)", FieldType.TEXT, "5%"),
        Field("income", "Monthly income (optional)", default = "120000"),
        Field("month", "Month (YYYY-MM)", FieldType.TEXT, Dates.today().substring(0, 7)),
    ),
) { v ->
    val gifts = parseGifts(v["log"])
    val income = v["income"]?.takeIf { it.isNotBlank() }?.let { Num.parse(it, "Monthly income", min = 0.0, max = 1e10) }
    val target = monthlyTarget(v["target"], income)
    val ym = try { YearMonth.parse(v["month"]?.trim() ?: "") } catch (e: Exception) { fail("Enter the month as YYYY-MM, for example 2026-12.") }
    fun given(m: YearMonth) = gifts.filter { YearMonth.from(it.date) == m }.sumOf { it.amount }
    val now = given(ym)
    val firstThisYear = gifts.map { YearMonth.from(it.date) }.filter { it.year == ym.year && !it.isAfter(ym) }.minOrNull() ?: ym
    val months = generateSequence(firstThisYear) { it.plusMonths(1) }.takeWhile { !it.isAfter(ym) }.toList()
    val yearTotal = months.sumOf { given(it) }
    val met = if (target != null && target > 0) months.count { given(it) >= target - 0.005 } else null
    Output(
        items = listOf("Given in $ym" to Num.fmt(now, 0),
            "Monthly target" to (target?.let { Num.fmt(it, 0) } ?: "Not set"),
            "Still to give this month" to (target?.let { if (now >= it - 0.005) "Target met" else Num.fmt(it - now, 0) } ?: "—"),
            "Share of income this month" to (income?.takeIf { it > 0 }?.let { Num.pct(now / it * 100, 1) } ?: "—"),
            "Times given this month" to "${gifts.count { YearMonth.from(it.date) == ym }}",
            "Given in ${ym.year} so far" to Num.fmt(yearTotal, 0),
            "Average a month" to Num.fmt(yearTotal / months.size, 0),
            "Months target met" to (met?.let { "$it of ${months.size}" } ?: "—")),
        columns = listOf("Month", "Given", "Times", "Target"),
        rows = months.map { m ->
            val g = given(m)
            listOf(m.toString(), Num.fmt(g, 0), "${gifts.count { YearMonth.from(it.date) == m }}", if (target == null || target <= 0) "—" else if (g >= target - 0.005) "Met" else "${Num.fmt(target - g, 0)} short")
        },
        text = gifts.filter { YearMonth.from(it.date) == ym }.sortedBy { it.date }.joinToString("\n") { "${it.date}  ${Num.fmt(it.amount, 0)}  ${it.to}" }.ifEmpty { null },
        note = "Months are counted from your first sadaqah this year. Keep zakat in its own record: it is a set duty, not voluntary sadaqah.",
    )
}
