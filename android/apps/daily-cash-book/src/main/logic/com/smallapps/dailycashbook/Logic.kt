package com.smallapps.dailycashbook

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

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
    val opening = Num.parse(v["opening"], "Opening cash", min = 0.0)
    var cin = 0.0; var cout = 0.0
    val rows = ArrayList<List<String>>(); var run = opening
    v["list"].orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.forEachIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        val kind = p[0].lowercase()
        if (p.size < 2 || kind !in setOf("in", "out")) fail("Line ${i + 1}: start with in or out, like \"in, 8400, sales\".")
        val n = Num.parse(p[1], "Amount on line ${i + 1}", positive = true)
        if (kind == "in") { cin += n; run += n } else { cout += n; run -= n }
        rows += listOf(p.drop(2).joinToString(", ").ifEmpty { "—" }, if (kind == "in") Num.fmt(n, 0) else "", if (kind == "out") Num.fmt(n, 0) else "", Num.fmt(run, 0))
    }
    val closing = opening + cin - cout
    val counted = v["counted"]?.takeIf { it.isNotBlank() }?.let { Num.parse(it, "Counted cash", min = 0.0) }
    Output(
        items = listOf("Closing cash (book)" to Num.fmt(closing, 0), "Cash in" to Num.fmt(cin, 0), "Cash out" to Num.fmt(cout, 0)) +
            (counted?.let { c -> listOf("Drawer check" to when { kotlin.math.abs(c - closing) < 0.5 -> "Matches"; c > closing -> "${Num.fmt(c - closing, 0)} extra in drawer"; else -> "${Num.fmt(closing - c, 0)} short" }) } ?: emptyList()),
        columns = listOf("Note", "In", "Out", "Balance"), rows = rows,
        note = "If the drawer is short, check for an expense or a khata payment you forgot to write down.",
    )
}
