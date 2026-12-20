package com.smallapps.donationtracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import com.smallapps.common.Dates

/**
 * Splits at commas, except a comma between two digits, which groups thousands:
 * "2026-03-28, Zakat, 42,000" is date / Zakat / 42,000. Num.parse refuses a badly grouped number.
 */
fun fields(line: String): List<String> = line.split(Regex("""(?<!\d),|,(?!\d)""")).map { it.trim() }

fun buildSpec() = AppSpec(
    title = "Donation Tracker",
    tagline = "Charity given through the year",
    fields = listOf(
        Field("log", "Donations: date, cause, amount", FieldType.MULTILINE,
            "2026-01-12, Hospital, 5000\n2026-03-28, Zakat, 42000\n2026-03-30, Ration drive, 8000\n2026-06-17, Qurbani share, 35000\n2026-09-02, Flood relief, 10000\n2026-11-20, Hospital, 5000"),
        Field("goal", "Yearly goal (optional)", default = "120000"),
        Field("year", "Year", default = Dates.today().substring(0, 4)),
    ),
) { v ->
    val year = Num.parseInt(v["year"], "the year", min = 1900, max = 2200)
    val all = v["log"].orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = fields(line)
        if (p.size != 3) fail("Line ${i + 1}: write date, cause, amount, like \"2026-03-28, Zakat, 42000\".")
        Triple(Dates.parse(p[0], "the date on line ${i + 1}"), p[1].ifEmpty { "Other" }, Num.parse(p[2], "the amount on line ${i + 1}", positive = true, max = 1e11))
    }
    val log = all.filter { it.first.year == year }
    val total = log.sumOf { it.third }
    val goal = v["goal"]?.takeIf { it.isNotBlank() }?.let { Num.parse(it, "the yearly goal", min = 0.0, max = 1e11) }
    val byCause = log.groupBy { it.second.lowercase() }.map { (_, l) -> Triple(l.first().second, l.size, l.sumOf { it.third }) }.sortedByDescending { it.third }
    Output(
        items = listOf("Given in $year" to Num.fmt(total, 0), "Donations" to "${log.size}",
            "Largest gift" to (log.maxByOrNull { it.third }?.let { "${Num.fmt(it.third, 0)} (${it.second}, ${it.first})" } ?: "None")) +
            (if (goal != null && goal > 0) listOf("Goal" to "${Num.pct(total / goal * 100, 0)} of ${Num.fmt(goal, 0)}",
                "Still to give" to if (total >= goal) "Goal reached" else Num.fmt(goal - total, 0)) else emptyList()),
        columns = listOf("Cause", "Gifts", "Amount", "Share"),
        rows = byCause.map { listOf(it.first, "${it.second}", Num.fmt(it.third, 0), if (total > 0) Num.pct(it.third / total * 100, 0) else "—") },
        note = (if (all.size > log.size) "${all.size - log.size} entr${if (all.size - log.size == 1) "y" else "ies"} from other years not counted. " else "") + "Keep receipts from registered charities if you want to claim them in your tax return.",
    )
}
