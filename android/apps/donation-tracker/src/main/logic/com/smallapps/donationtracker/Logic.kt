package com.smallapps.donationtracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import com.smallapps.common.Dates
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
    val year = Num.parseInt(v["year"], "Year", min = 1900, max = 2200)
    val all = v["log"].orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        if (p.size != 3) fail("Line ${i + 1}: write date, cause, amount.")
        Triple(Dates.parse(p[0], "the date on line ${i + 1}"), p[1].ifEmpty { "Other" }, Num.parse(p[2], "Amount on line ${i + 1}", positive = true, max = 1e11))
    }
    val log = all.filter { it.first.year == year }
    val total = log.sumOf { it.third }
    val goal = v["goal"]?.takeIf { it.isNotBlank() }?.let { Num.parse(it, "Yearly goal", min = 0.0, max = 1e11) }
    val byCause = log.groupBy { it.second.lowercase() }.map { (_, l) -> l.first().second to l.sumOf { it.third } }.sortedByDescending { it.second }
    Output(
        items = listOf("Given in $year" to Num.fmt(total, 0), "Donations" to "${log.size}") +
            (if (goal != null && goal > 0) listOf("Goal" to "${Num.pct(total / goal * 100, 0)} of ${Num.fmt(goal, 0)}",
                "Still to give" to if (total >= goal) "Goal reached" else Num.fmt(goal - total, 0)) else emptyList()),
        columns = listOf("Cause", "Amount", "Share"),
        rows = byCause.map { listOf(it.first, Num.fmt(it.second, 0), if (total > 0) Num.pct(it.second / total * 100, 0) else "—") },
        note = "Keep receipts from registered charities if you want to claim them in your tax return.",
    )
}
