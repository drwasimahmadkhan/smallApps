package com.smallapps.quranrecitationtracker

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.temporal.ChronoUnit
import kotlin.math.ceil

const val MADANI = 604

data class Reading(val date: LocalDate, val from: Int, val to: Int) { val pages get() = to - from + 1 }

/** Lines like "2026-12-01, 1-20" (pages 1 to 20) or "2026-12-05, 45" (one page). */
fun parseLog(text: String?, total: Int, today: LocalDate): List<Reading> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.size > 3000) fail("Keep the log to 3,000 lines or fewer.")
    return lines.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        if (p.size != 2) fail("Line ${i + 1}: write the date and the pages, like \"2026-12-01, 1-20\".")
        val d = Dates.parse(p[0], "the date on line ${i + 1}")
        if (d.isAfter(today)) fail("Line ${i + 1}: the date is after today.")
        val r = p[1].split(Regex("""\s*(?:-|–|to)\s*"""))
        if (r.size !in 1..2) fail("Line ${i + 1}: write the pages as from-to, like 21-30.")
        val a = Num.parseInt(r[0], "The first page on line ${i + 1}", min = 1, max = total)
        val b = if (r.size == 2) Num.parseInt(r[1], "The last page on line ${i + 1}", min = 1, max = total) else a
        if (b < a) fail("Line ${i + 1}: the last page ($b) comes before the first page ($a).")
        Reading(d, a, b)
    }.sortedBy { it.date }
}

/** Juz of a page. In the 604-page Madani mushaf Juz 1 is pages 1-21 and each later Juz starts 20 pages on (Juz 30 from page 582). */
fun juz(page: Int, total: Int): Int =
    if (total == MADANI) (if (page <= 21) 1 else (page - 2) / 20 + 1).coerceAtMost(30)
    else ceil(page * 30.0 / total).toInt().coerceIn(1, 30)

/** Pages read in the current round, and how many full readings (khatams) were finished before it. A round that is
 * complete stays as it is until a new line starts the next one. */
fun rounds(log: List<Reading>, total: Int): Pair<Set<Int>, Int> {
    var done = 0
    val cur = HashSet<Int>()
    log.forEach { r ->
        if (cur.size == total) { done++; cur.clear() }
        (r.from..r.to).forEach { cur += it }
    }
    return cur to done
}

/** "61-65, 70" for pages missing below the furthest page read. */
fun gaps(read: Set<Int>): String {
    val top = read.maxOrNull() ?: return ""
    val miss = (1..top).filter { it !in read }
    val out = mutableListOf<String>(); var i = 0
    while (i < miss.size) { var j = i; while (j + 1 < miss.size && miss[j + 1] == miss[j] + 1) j++; out += if (i == j) "${miss[i]}" else "${miss[i]}-${miss[j]}"; i = j + 1 }
    return out.joinToString(", ")
}

private fun days(n: Long) = if (n == 1L) "1 day" else "$n days"

fun buildSpec() = AppSpec(
    title = "Quran Recitation Tracker",
    tagline = "Daily reading progress",
    fields = listOf(
        Field("log", "Reading log: date, pages from-to", FieldType.MULTILINE,
            "2026-12-01, 1-20\n2026-12-02, 21-30\n2026-12-03, 31-45\n2026-12-05, 46-60\n2026-12-06, 61-70\n2026-12-08, 71-90\n2026-12-10, 91-100\n2026-12-12, 101-115\n2026-12-13, 116-125\n2026-12-14, 126-140\n2026-12-15, 141-150\n2026-12-16, 151-162",
            help = "One line for each sitting. Start again from page 1 after a khatam."),
        Field("total", "Pages in your mushaf", default = "604", help = "604 for the common Madani mushaf. Other prints differ; check the last page number of your copy."),
        Field("target", "Finish by", FieldType.DATE, "2027-01-15"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val total = Num.parseInt(v["total"], "Pages in your mushaf", min = 30, max = 2000)
    val today = Dates.parse(v["today"], "today")
    val target = Dates.parse(v["target"], "the finish date")
    val log = parseLog(v["log"], total, today)
    val (read, khatams) = rounds(log, total)
    val left = total - read.size
    val next = (read.maxOrNull() ?: 0) + 1
    val readToday = log.filter { it.date == today }.sumOf { it.pages }
    val week = log.filter { ChronoUnit.DAYS.between(it.date, today) in 0..6 }.sumOf { it.pages }
    val pace = week / 7.0
    val start = if (readToday > 0) today.plusDays(1) else today
    val daysLeft = ChronoUnit.DAYS.between(start, target) + 1
    var streak = 0
    val readDays = log.map { it.date }.toSet()
    var d = if (today in readDays) today else today.minusDays(1)
    while (d in readDays) { streak++; d = d.minusDays(1) }
    val skipped = gaps(read)
    val about = if (total == MADANI) "" else "about "
    var cum = HashSet<Int>()
    Output(
        items = listOf(
            "Progress" to "${read.size} of $total pages (${Num.fmt(read.size * 100.0 / total, 1)}%)",
            "Next page" to if (read.isEmpty()) "Page 1, Juz 1" else if (left == 0) "Page 1, for a new khatam" else if (next > total) "Read the pages you skipped" else "Page $next, ${about}Juz ${juz(next, total)}",
            "To finish by $target" to when {
                left == 0 -> "Nothing left"
                target.isBefore(today) -> "The date has passed: $left pages left"
                daysLeft <= 0 -> "Today is the last day: $left pages left"
                else -> "$left pages in ${days(daysLeft)} from $start: ${ceil(left.toDouble() / daysLeft).toInt()} pages a day"
            },
            "At your pace of the last 7 days" to if (left == 0) "Done" else if (pace == 0.0) "No reading in the last 7 days" else ceil(left / pace).toLong().let { n ->
                "${Num.fmtSmart(Num.round(pace, 1), 1)} pages a day, done in about ${days(n)} (${today.plusDays(n)})"
            },
            "Read today" to if (readToday == 0) "Not yet" else "$readToday pages",
            "Days in a row" to days(streak.toLong()),
            "Khatams completed" to "${khatams + if (left == 0) 1 else 0}",
        ) + (if (skipped.isNotEmpty()) listOf("Pages skipped" to skipped) else emptyList()),
        columns = listOf("Date", "Pages", "From-to", "Juz", "Done"),
        rows = log.map { r ->
            if (cum.size == total) cum = HashSet()
            (r.from..r.to).forEach { cum += it }
            listOf("${r.date}", "${r.pages}", "${r.from}-${r.to}", "${juz(r.to, total)}", Num.pct(cum.size * 100.0 / total, 1))
        },
        note = if (left == 0) "Khatam complete. MashaAllah! Start again from page 1 on a new line."
            else "Pages read twice count once toward the khatam." + if (total != MADANI) " Juz numbers are approximate for a ${total}-page mushaf." else "",
    )
}
