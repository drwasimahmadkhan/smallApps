package com.smallapps.fastingdaystracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import com.smallapps.common.Dates
import java.time.DayOfWeek

fun buildSpec() = AppSpec(
    title = "Fasting Days Tracker",
    tagline = "Missed fasts to make up",
    fields = listOf(
        Field("missed", "Missed fasts: year, count", FieldType.MULTILINE, "2024, 3\n2025, 7\n2026, 5"),
        Field("done", "Fasts already made up", default = "4"),
        Field("days", "Days you will fast", FieldType.SELECT, "Mondays and Thursdays", listOf("Mondays and Thursdays", "Every day", "Mondays only", "Thursdays only", "Weekends")),
        Field("from", "Start from", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val rows = v["missed"].orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = line.split(Regex("""[\s,:]+""")).filter { it.isNotEmpty() }
        if (p.size != 2) fail("Line ${i + 1}: write the year and the count, like \"2025, 7\".")
        "${Num.parseInt(p[0], "Year on line ${i + 1}", min = 1900, max = 2200)}" to Num.parseInt(p[1], "Count on line ${i + 1}", min = 0, max = 30)
    }
    if (rows.isEmpty()) fail("Add at least one year with missed fasts.")
    val total = rows.sumOf { it.second }
    val done = Num.parseInt(v["done"], "Made up", min = 0, max = 10000)
    val left = (total - done).coerceAtLeast(0)
    val pick: (DayOfWeek) -> Boolean = when (v["days"]) {
        "Every day" -> { _ -> true }
        "Mondays only" -> { d -> d == DayOfWeek.MONDAY }
        "Thursdays only" -> { d -> d == DayOfWeek.THURSDAY }
        "Weekends" -> { d -> d == DayOfWeek.SATURDAY || d == DayOfWeek.SUNDAY }
        else -> { d -> d == DayOfWeek.MONDAY || d == DayOfWeek.THURSDAY }
    }
    var d = Dates.parse(v["from"], "Start date"); var n = 0
    val plan = mutableListOf<String>()
    val perWeek = (1..7).count { pick(DayOfWeek.of(it)) }
    while (n < left) { if (pick(d.dayOfWeek)) { n++; if (plan.size < 60) plan += d.toString() }; if (n < left) d = d.plusDays(1) }
    Output(
        items = listOf("Still to make up" to "$left of $total", "Finish by" to if (left == 0) "All made up" else Dates.long(d),
            "Fasts per week on this plan" to "$perWeek", "Made up so far" to "${minOf(done, total)} (${Num.pct(if (total == 0) 100.0 else minOf(done, total) * 100.0 / total, 0)})"),
        columns = listOf("Year", "Missed"), rows = rows.map { listOf(it.first, "${it.second}") },
        text = if (left > 0) "Fasting dates:\n" + plan.joinToString("\n") + if (left > plan.size) "\n…" else "" else null,
        note = (if (done > total) "You entered ${done - total} more made-up fasts than missed ones. " else "") + "This only counts days. For questions about rulings, such as fidya, please ask a scholar you trust.",
    )
}
