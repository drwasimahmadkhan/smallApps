package com.smallapps.timetracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

data class Block(val project: String, val minutes: Long)

fun hm(s: String, label: String): Int {
    val m = Regex("""^(\d{1,2}):(\d{2})$""").matchEntire(s.trim()) ?: fail("Write $label as HH:MM, like 09:30.")
    val h = m.groupValues[1].toInt(); val mi = m.groupValues[2].toInt()
    if (h > 23 || mi > 59) fail("$label is not a real time.")
    return h * 60 + mi
}

/** Lines like "Website, 09:00-11:30". An end before the start runs past midnight. */
fun parseBlocks(text: String?): List<Block> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val k = line.lastIndexOf(',')
        val r = if (k > 0) line.substring(k + 1).split('-') else emptyList()
        if (k <= 0 || r.size != 2) fail("Line ${i + 1}: write project, start-end, like \"Website, 09:00-11:30\".")
        val a = hm(r[0], "the start on line ${i + 1}"); val b = hm(r[1], "the end on line ${i + 1}")
        if (a == b) fail("Line ${i + 1}: start and end are the same.")
        Block(line.substring(0, k).trim().ifEmpty { "Untitled" }, ((b - a + 1440) % 1440).toLong())
    }
    if (out.isEmpty()) fail("Add at least one time block.")
    return out
}

fun dur(min: Long) = "${min / 60} h ${min % 60} min"

fun buildSpec() = AppSpec(
    title = "Time Tracker",
    tagline = "Track time by project",
    fields = listOf(
        Field("list", "Time blocks: project, start-end", FieldType.MULTILINE,
            "Client website, 09:00-11:30\nEmails, 11:30-12:10\nClient website, 13:00-15:45\nLogo for Ali, 16:00-17:20\nEmails, 17:20-17:45"),
        Field("rates", "Hourly rates: project, rate (optional)", FieldType.MULTILINE, "Client website, 3000\nLogo for Ali, 2500"),
    ),
) { v ->
    val blocks = parseBlocks(v["list"])
    val rates = v["rates"].orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val k = line.lastIndexOf(','); if (k <= 0) fail("Rate line ${i + 1}: write project, rate.")
        line.substring(0, k).trim().lowercase() to Num.parse(line.substring(k + 1), "Rate on line ${i + 1}", min = 0.0, max = 1e8)
    }.toMap()
    val total = blocks.sumOf { it.minutes }
    val by = blocks.groupBy { it.project.lowercase() }.map { (key, b) -> Triple(b[0].project, b.sumOf { it.minutes }, rates[key]) }.sortedByDescending { it.second }
    val earned = by.sumOf { (_, m, r) -> (r ?: 0.0) * m / 60 }
    val billable = by.filter { it.third != null }.sumOf { it.second }
    Output(
        items = listOf("Total time" to dur(total), "Billable time" to "${dur(billable)} (${Num.pct(billable * 100.0 / total, 0)})", "Earned" to Num.fmt(earned, 0),
            "Average per billable hour" to if (billable > 0) Num.fmt(earned / billable * 60, 0) else "—"),
        columns = listOf("Project", "Time", "Share", "Amount"),
        rows = by.map { (p, m, r) -> listOf(p, dur(m), Num.pct(m * 100.0 / total, 0), r?.let { Num.fmt(it * m / 60, 0) } ?: "—") },
    )
}
