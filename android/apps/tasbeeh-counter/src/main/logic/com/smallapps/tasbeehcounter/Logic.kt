package com.smallapps.tasbeehcounter

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.temporal.ChronoUnit

data class Target(val name: String, val count: Int)

data class Entry(val date: LocalDate, val name: String, val count: Int)

/** Lines like "SubhanAllah, 33". */
fun parseTargets(text: String?, what: String): List<Target> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add at least one $what, like \"SubhanAllah, 33\".")
    if (lines.size > 30) fail("Add 30 lines or fewer to the $what list.")
    val out = lines.mapIndexed { i, line ->
        val p = Rows.fields(line, 2)
        if (p.size != 2 || p[0].isEmpty()) fail("Line ${i + 1} of the $what list: write the dhikr and a count, like \"SubhanAllah, 33\".")
        Target(p[0], Num.parseInt(p[1], "The count for ${p[0]}", min = 1, max = 100000))
    }
    return out
}

/** Lines like "2026-12-15, Istighfar, 100". The same dhikr twice on one day is added up. */
fun parseLog(text: String?, today: LocalDate): List<Entry> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.size > 5000) fail("Keep the log to 5,000 lines or fewer.")
    return lines.mapIndexed { i, line ->
        val p = Rows.fields(line, 3)
        if (p.size != 3 || p[1].isEmpty()) fail("Log line ${i + 1}: write date, dhikr, count, like \"2026-12-15, Istighfar, 100\".")
        val d = Dates.parse(p[0], "the date on log line ${i + 1}")
        if (d.isAfter(today)) fail("Log line ${i + 1}: the date is after today.")
        Entry(d, p[1], Num.parseInt(p[2], "The count on log line ${i + 1}", min = 1, max = 1000000))
    }
}

/** Where a running count falls in a sitting: the dhikr index and how many of it are done (index = size when complete). */
fun position(seq: List<Target>, count: Int): Pair<Int, Int> {
    var left = count
    seq.forEachIndexed { i, t -> if (left < t.count) return i to left; left -= t.count }
    return seq.size to left
}

fun beads(n: Int, size: Int): String {
    val r = n / size; val b = n % size
    val rounds = if (r == 1) "1 full round" else "$r full rounds"
    val extra = if (b == 1) "1 bead" else "$b beads"
    return when { r == 0 -> "$extra (no full round yet)"; b == 0 -> rounds; else -> "$rounds + $extra" }
}

private fun days(n: Int) = if (n == 1) "1 day" else "$n days"

fun buildSpec() = AppSpec(
    title = "Tasbeeh Counter",
    tagline = "Digital tasbeeh with targets",
    fields = listOf(
        Field("session", "This sitting: dhikr and count, in order", FieldType.MULTILINE, "SubhanAllah, 33\nAlhamdulillah, 33\nAllahu Akbar, 34",
            help = "The default is Tasbeeh-e-Fatimah after salah."),
        Field("count", "Counted so far in this sitting", default = "45", help = "Type the total from your hand counter or beads; the app shows where you are."),
        Field("beads", "Beads on your tasbih", FieldType.SELECT, "33", listOf("33", "99", "100", "11")),
        Field("daily", "Daily targets: dhikr, count", FieldType.MULTILINE, "Istighfar, 100\nDurood Shareef, 100\nKalima Tayyiba, 100"),
        Field("log", "Daily log: date, dhikr, count", FieldType.MULTILINE,
            "2026-12-14, Istighfar, 100\n2026-12-14, Durood Shareef, 100\n2026-12-14, Kalima Tayyiba, 100\n2026-12-15, Istighfar, 100\n2026-12-15, Durood Shareef, 70\n2026-12-15, Durood Shareef, 30\n2026-12-15, Kalima Tayyiba, 100\n2026-12-16, Istighfar, 100\n2026-12-16, Durood Shareef, 33",
            help = "Add a line when you finish. Two lines for the same dhikr on one day are added together."),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val seq = parseTargets(v["session"], "sitting")
    val count = Num.parseInt(v["count"], "Counted so far", min = 0, max = 10000000)
    val size = Num.parseInt(v["beads"], "Beads", min = 1, max = 1000)
    val targets = parseTargets(v["daily"], "daily target")
    targets.groupBy { it.name.lowercase() }.values.firstOrNull { it.size > 1 }?.let { fail("${it[0].name} is in the daily targets twice.") }
    val today = Dates.parse(v["today"], "today")
    val log = parseLog(v["log"], today)
    val total = seq.sumOf { it.count }
    val (at, done) = position(seq, count)
    // Sums are Long: 5,000 log lines of up to 1,000,000 each would overflow an Int.
    fun on(d: LocalDate, name: String): Long = log.filter { it.date == d && it.name.equals(name, true) }.sumOf { it.count.toLong() }
    fun met(d: LocalDate, t: Target) = on(d, t.name) >= t.count
    fun streak(ok: (LocalDate) -> Boolean): Int { var d = if (ok(today)) today else today.minusDays(1); var n = 0; while (ok(d)) { n++; d = d.minusDays(1) }; return n }
    val allMet = { d: LocalDate -> targets.all { met(d, it) } }
    val metToday = targets.count { met(today, it) }
    val allStreak = streak(allMet)
    val week = log.filter { ChronoUnit.DAYS.between(it.date, today) in 0..6 }.sumOf { it.count.toLong() }
    Output(
        items = listOf(
            "Now on" to if (at == seq.size) "Sitting complete" + (if (done > 0) " (+$done extra)" else "") else "${seq[at].name}, $done of ${seq[at].count} (${seq[at].count - done} to go)",
            "This sitting" to "${minOf(count, total)} of $total (${Num.fmt(minOf(count, total) * 100.0 / total, 0)}%)",
            "On your $size-bead tasbih" to beads(count, size),
            "Whole sitting" to "$total = ${beads(total, size)}",
            "Daily targets met today" to "$metToday of ${targets.size}",
            "All targets, days in a row" to days(allStreak) + if (allStreak > 0 && !allMet(today)) " (finish today to keep it going)" else "",
            "Last 7 days" to "${Num.fmt(week.toDouble(), 0)} in total",
        ),
        text = seq.mapIndexed { i, t -> "${t.name}: " + when { i < at -> "${t.count} ✓"; i == at -> "$done of ${t.count}"; else -> "0 of ${t.count}" } }.joinToString("\n"),
        columns = listOf("Daily dhikr", "Today", "Target", "Left", "Days in a row"),
        rows = targets.map { t -> val n = on(today, t.name); listOf(t.name, Num.fmt(n.toDouble(), 0), Num.fmt(t.count.toDouble(), 0), if (n >= t.count) "Done" else Num.fmt((t.count - n).toDouble(), 0), days(streak { met(it, t) })) },
        note = "This screen cannot count taps. Count on your tasbih or a hand counter and type the number here; the app keeps track of where you are and your daily targets.",
    )
}
