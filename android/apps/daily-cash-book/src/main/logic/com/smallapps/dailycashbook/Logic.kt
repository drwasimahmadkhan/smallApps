package com.smallapps.dailycashbook

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

/**
 * Splits an entry at its commas, except a comma written between two digits, which groups thousands
 * ("in, 8,400, sales" is in / 8,400 / sales). Num.parse then refuses a badly grouped number such as 8,40.
 */
fun fields(line: String): List<String> = line.split(Regex("""(?<!\d),|,(?!\d)""")).map { it.trim() }

fun buildSpec() = AppSpec(
    title = "Daily Cash Book",
    tagline = "Cash in and out",
    fields = listOf(
        Field("opening", "Opening cash", default = "15000"),
        Field("list", "Entries: in or out, amount, note", FieldType.MULTILINE,
            "in, 8400, counter sales morning\nout, 3500, supplier Ahmed\nin, 12650, counter sales evening\nout, 600, tea and lunch\nout, 2000, electricity bill\nin, 3000, Rashid paid khata"),
        Field("counted", "Cash counted in the drawer (optional)", default = "32900"),
    ),
) { v ->
    val opening = Num.parse(v["opening"]?.ifBlank { "0" }, "the opening cash", min = 0.0, max = 1e12)
    var cin = 0.0; var cout = 0.0
    var biggestOut = "" to 0.0; var firstNegative: Int? = null
    val rows = ArrayList<List<String>>(); var run = opening
    v["list"].orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.forEachIndexed { i, line ->
        val p = fields(line)
        val kind = p[0].lowercase()
        if (p.size < 2 || kind !in setOf("in", "out")) fail("Line ${i + 1}: write in or out, the amount and a note, with commas between them, like \"in, 8400, sales\".")
        val n = Num.parse(p[1], "the amount on line ${i + 1}", positive = true, max = 1e12)
        if (kind == "in") { cin += n; run += n } else { cout += n; run -= n; if (n > biggestOut.second) biggestOut = p.drop(2).joinToString(", ").ifEmpty { "Line ${i + 1}" } to n }
        if (run < -0.005 && firstNegative == null) firstNegative = i + 1
        rows += listOf(p.drop(2).joinToString(", ").ifEmpty { "—" }, if (kind == "in") Num.fmt(n, 0) else "", if (kind == "out") Num.fmt(n, 0) else "", Num.fmt(run, 0))
    }
    val closing = opening + cin - cout
    val counted = v["counted"]?.takeIf { it.isNotBlank() }?.let { Num.parse(it, "the counted cash", min = 0.0, max = 1e12) }
    Output(
        items = listOf("Closing cash (book)" to Num.fmt(closing, 0), "Cash in" to Num.fmt(cin, 0), "Cash out" to Num.fmt(cout, 0),
            "Net for the day" to (if (cin >= cout) "+" else "−") + Num.fmt(Math.abs(cin - cout), 0),
            "Biggest payment out" to if (cout > 0) "${biggestOut.first} (${Num.fmt(biggestOut.second, 0)})" else "None") +
            (counted?.let { c -> listOf("Drawer check" to when { kotlin.math.abs(c - closing) < 0.5 -> "Matches"; c > closing -> "${Num.fmt(c - closing, 0)} extra in drawer"; else -> "${Num.fmt(closing - c, 0)} short" }) } ?: emptyList()),
        columns = listOf("Note", "In", "Out", "Balance"), rows = rows,
        note = (firstNegative?.let { "The balance goes below zero at line $it; an entry may be missing or in the wrong order. " } ?: "") +
            "If the drawer is short, check for an expense or a khata payment you forgot to write down.",
    )
}
