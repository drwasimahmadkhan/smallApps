package com.smallapps.hoursworkedlog

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

fun clock(s: String, label: String): Int {
    val m = Regex("""^(\d{1,2}):(\d{2})$""").matchEntire(s.trim()) ?: fail("$label: write times as HH:MM, like 09:15.")
    val h = m.groupValues[1].toInt(); val mi = m.groupValues[2].toInt()
    if (h > 23 || mi > 59) fail("$label is not a real time.")
    return h * 60 + mi
}

fun hm(min: Int) = "${min / 60} h ${min % 60} min"

fun buildSpec() = AppSpec(
    title = "Hours Worked Log",
    tagline = "Daily hours and overtime",
    fields = listOf(
        Field("log", "Days: label, start, end, break minutes", FieldType.MULTILINE, "Mon, 09:00, 18:15, 60\nTue, 08:50, 19:30, 45\nWed, 09:05, 17:40, 60\nThu, 09:00, 20:10, 60\nFri, 09:00, 13:00, 0"),
        Field("normal", "Normal hours per day", default = "8"),
        Field("rate", "Pay per hour (optional)", default = ""),
        Field("ot", "Overtime pay rate (×)", default = "1.5"),
    ),
) { v ->
    val normal = (Num.parse(v["normal"], "Normal hours", min = 0.0, max = 24.0) * 60).toInt()
    val days = v["log"].orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        if (p.size !in 3..4) fail("Line ${i + 1}: write day, start, end, break minutes.")
        val start = clock(p[1], "Start on line ${i + 1}"); val end = clock(p[2], "End on line ${i + 1}")
        val span = ((end - start) % 1440 + 1440) % 1440
        val brk = p.getOrNull(3)?.let { Num.parseInt(it, "Break on line ${i + 1}", min = 0, max = 600) } ?: 0
        if (brk >= span) fail("Line ${i + 1}: the break is longer than the shift.")
        p[0] to span - brk
    }
    if (days.isEmpty()) fail("Add at least one day.")
    val total = days.sumOf { it.second }; val over = days.sumOf { (it.second - normal).coerceAtLeast(0) }
    val rate = v["rate"]?.takeIf { it.isNotBlank() }?.let { Num.parse(it, "Pay per hour", min = 0.0, max = 1e7) }; val mult = Num.parse(v["ot"], "Overtime rate", min = 1.0, max = 5.0)
    Output(
        items = listOf("Total worked" to hm(total), "Overtime" to hm(over), "Average per day" to hm(total / days.size)) +
            (if (rate != null) listOf("Pay" to Num.fmt(((total - over) / 60.0) * rate + (over / 60.0) * rate * mult)) else emptyList()),
        columns = listOf("Day", "Worked", "Overtime"),
        rows = days.map { listOf(it.first, hm(it.second), hm((it.second - normal).coerceAtLeast(0))) },
        note = "Overtime here is time above the normal hours on each day. Your contract may count it by the week instead.",
    )
}
