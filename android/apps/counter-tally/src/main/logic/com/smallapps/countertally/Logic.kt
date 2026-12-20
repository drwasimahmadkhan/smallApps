package com.smallapps.countertally

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail

/** The tap counter stops here, so a stuck key can never overflow it. */
const val MAX_COUNT = 999_999

/** One tap: the count after adding [delta], kept between 0 and [MAX_COUNT]. */
fun tap(count: Int, delta: Int): Int = (count.toLong() + delta).coerceIn(0L, MAX_COUNT.toLong()).toInt()

/**
 * Counts per minute since the first tap, or null when fewer than 10 seconds have passed
 * (too early for a steady pace) or nothing is counted. 30 counts in 2 minutes is 15 a minute.
 */
fun perMinute(count: Int, firstTapMs: Long, nowMs: Long): Double? {
    val ms = nowMs - firstTapMs
    if (count <= 0 || firstTapMs <= 0 || ms < 10_000) return null
    return count * 60_000.0 / ms
}

/** A name for a saved count: commas (which separate fields) become spaces, at most 40 characters. */
fun cleanName(s: String?): String {
    val t = s.orEmpty().replace(',', ' ').replace(Regex("\\s+"), " ").trim().take(40).trim()
    return t.ifEmpty { "Tap counter" }
}

/** One line of the sheet after lines with the same name are added together. */
data class Tally(val name: String, val count: Long, val lines: Int)

/** Lines like "Gate A, 120". Lines with the same name (any capitals) are added together, in first-seen order. */
fun parseSheet(text: String?): List<Tally> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.size > 500) fail("Keep the sheet to 500 lines or fewer.")
    val out = LinkedHashMap<String, Tally>()
    lines.forEachIndexed { i, line ->
        val p = Rows.fields(line, 2)
        if (p.size != 2 || p[0].isEmpty()) fail("Line ${i + 1}: write a name and a count, like \"Gate A, 120\".")
        if (p[0].length > 40) fail("Line ${i + 1}: keep the name under 40 characters.")
        val n = Num.parseInt(p[1], "the count on line ${i + 1}", min = 0, max = 10_000_000).toLong()
        val key = p[0].lowercase()
        val old = out[key]
        out[key] = if (old == null) Tally(p[0], n, 1) else old.copy(count = old.count + n, lines = old.lines + 1)
    }
    return out.values.toList()
}

private fun whole(n: Long) = Num.fmt(n.toDouble(), 0)

/**
 * [saved] gives the counts saved from the tap counter on the screen, as sheet lines ("name, count").
 * It is empty in tests unless a test passes some.
 */
fun buildSpec(saved: () -> String = { "" }) = AppSpec(
    title = "Counter (Tally)",
    tagline = "Tap counter for anything",
    fields = listOf(
        Field("sheet", "Counts typed in: name, count (one per line)", FieldType.MULTILINE,
            "Gate A, 120\nGate B, 95\nGate A, 64\nGate C, 41",
            help = "Count with the big button above and press Save, or type counts from paper here. The same name twice is added up."),
        Field("useSaved", "Add the counts saved from the tap counter", FieldType.CHECK, "true"),
        Field("target", "Target or capacity (0 for none)", default = "400", help = "For example the seats in a hall, or the cartons on an order."),
        Field("price", "Rupees for each one counted (0 for none)", default = "0", help = "For example a ticket price or a rate per carton."),
    ),
) { v ->
    val typed = v["sheet"].orEmpty()
    val fromCounter = if (v["useSaved"] == "true") saved().trim() else ""
    val all = parseSheet(listOf(typed, fromCounter).filter { it.isNotBlank() }.joinToString("\n"))
    val target = Num.parseInt(v["target"], "Target", min = 0, max = 1_000_000_000).toLong()
    val price = Num.parse(v["price"], "Rupees for each one", min = 0.0, max = 1e7)
    val total = all.sumOf { it.count }
    val savedLines = fromCounter.lines().count { it.isNotBlank() }
    val top = all.maxByOrNull { it.count }
    fun share(n: Long) = if (total == 0L) "—" else Num.pct(n * 100.0 / total, 1)
    val items = mutableListOf(
        "Total counted" to whole(total),
        "Against the target" to when {
            target == 0L -> "No target set"
            total < target -> "${whole(target - total)} to go (${Num.pct(total * 100.0 / target, 0)} of ${whole(target)})"
            total == target -> "Target reached exactly (${whole(target)})"
            else -> "Over by ${whole(total - target)} (${Num.pct(total * 100.0 / target, 0)} of ${whole(target)})"
        },
        "Biggest" to if (top == null || total == 0L) "Nothing counted yet" else "${top.name}, ${whole(top.count)} (${share(top.count)})",
        "Names" to "${all.size} from ${all.sumOf { it.lines }} lines" + if (savedLines > 0) " ($savedLines saved from the tap counter)" else "",
    )
    if (price > 0) items.add(2, "Value" to "Rs ${Num.fmt(total * price, if (price % 1.0 == 0.0) 0 else 2)} at Rs ${Num.fmtSmart(price)} each")
    Output(
        items = items,
        columns = if (price > 0) listOf("Name", "Count", "Share", "Rupees") else listOf("Name", "Count", "Share"),
        rows = all.map { t ->
            listOf(t.name, whole(t.count), share(t.count)) + if (price > 0) listOf(Num.fmt(t.count * price, if (price % 1.0 == 0.0) 0 else 2)) else emptyList()
        },
        note = "The big button counts up to ${whole(MAX_COUNT.toLong())}. Volume keys can count too when you tick the box above (the volume then stays as it is while this app is open).",
    )
}
