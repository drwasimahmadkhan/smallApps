package com.smallapps.luggageweightcheck

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

data class Bag(val name: String, val kg: Double, val cabin: Boolean)

/** Lines like "Blue suitcase 23.5" or "Backpack 6 cabin". */
fun parseBags(text: String?): List<Bag> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val m = Regex("""^(.*?)\s*([\d.,]+)\s*(?:kg)?\s*(cabin|hand)?$""", RegexOption.IGNORE_CASE).matchEntire(line)
            ?: fail("Line ${i + 1}: write the bag and its weight in kg, like \"Suitcase 23.5\". Add \"cabin\" for hand luggage.")
        Bag(m.groupValues[1].ifBlank { "Bag ${i + 1}" }, Num.parse(m.groupValues[2], "Weight on line ${i + 1}", positive = true, max = 200.0), m.groupValues[3].isNotEmpty())
    }
    if (out.isEmpty()) fail("Add at least one bag.")
    return out
}

fun buildSpec() = AppSpec(
    title = "Luggage Weight Check",
    tagline = "Limits per airline",
    fields = listOf(
        Field("bags", "Bags and weights (kg)", FieldType.MULTILINE, "Big suitcase 24.2\nSmall suitcase 12.6\nBackpack 7.5 cabin"),
        Field("total", "Checked allowance, total kg", default = "40"),
        Field("pieces", "Checked pieces allowed (0 for any)", default = "2"),
        Field("piece", "Most per checked piece (kg, 0 for none)", default = "23"),
        Field("cabin", "Cabin allowance (kg)", default = "7"),
        Field("fee", "Excess fee per kg (optional)", default = ""),
    ),
) { v ->
    val bags = parseBags(v["bags"])
    val checked = bags.filter { !it.cabin }; val hand = bags.filter { it.cabin }
    if (bags.size > 30) fail("Add at most 30 bags.")
    val allow = Num.parse(v["total"], "Checked allowance", min = 0.0, max = 500.0)
    val pieces = Num.parseInt(v["pieces"], "Pieces", min = 0, max = 20)
    val perPiece = Num.parse(v["piece"], "Most per piece", min = 0.0, max = 200.0)
    val cabinAllow = Num.parse(v["cabin"], "Cabin allowance", min = 0.0, max = 100.0)
    val fee = v["fee"]?.takeIf { it.isNotBlank() }?.let { Num.parse(it, "Excess fee per kg", min = 0.0, max = 1e6) }
    val cw = checked.sumOf { it.kg }; val hw = hand.sumOf { it.kg }
    val problems = mutableListOf<String>()
    if (cw > allow + 1e-9) problems += "Checked bags are ${Num.fmtSmart(cw - allow, 2)} kg over."
    if (pieces > 0 && checked.size > pieces) problems += "${checked.size} checked pieces; only $pieces allowed."
    if (perPiece > 0) checked.filter { it.kg > perPiece + 1e-9 }.forEach { problems += "${it.name} is ${Num.fmtSmart(it.kg - perPiece, 2)} kg over the ${Num.fmtSmart(perPiece, 2)} kg piece limit." }
    if (hw > cabinAllow + 1e-9) problems += "Cabin bags are ${Num.fmtSmart(hw - cabinAllow, 2)} kg over."
    // Simple fixes: move the extra from a heavy checked bag into one with room under the piece limit.
    val tips = mutableListOf<String>()
    if (perPiece > 0) {
        val room = checked.associate { it.name to (perPiece - it.kg) }.toMutableMap()
        checked.filter { it.kg > perPiece + 1e-9 }.forEach { b ->
            val extra = b.kg - perPiece
            val to = checked.firstOrNull { it != b && (room[it.name] ?: 0.0) >= extra - 1e-9 }
            if (to != null) { tips += "Move ${Num.fmtSmart(extra, 2)} kg from ${b.name} to ${to.name}."; room[to.name] = room.getValue(to.name) - extra }
        }
    }
    if (hw > cabinAllow + 1e-9 && cw + (hw - cabinAllow) <= allow + 1e-9 && checked.isNotEmpty()) tips += "Move ${Num.fmtSmart(hw - cabinAllow, 2)} kg from the cabin bag into a checked bag."
    val overKg = (cw - allow).coerceAtLeast(0.0)
    Output(
        items = listOf("Verdict" to if (problems.isEmpty()) "Within limits" else "Over the limit", "Checked" to "${Num.fmtSmart(cw, 2)} of ${Num.fmtSmart(allow, 2)} kg",
            "Room left" to "${Num.fmtSmart((allow - cw).coerceAtLeast(0.0), 2)} kg", "Cabin" to "${Num.fmtSmart(hw, 2)} of ${Num.fmtSmart(cabinAllow, 2)} kg",
            "Total of all bags" to "${Num.fmtSmart(cw + hw, 2)} kg") +
            (if (fee != null) listOf("Excess fee for checked weight" to Num.fmt(overKg * fee)) else emptyList()),
        text = (problems + tips).joinToString("\n").ifEmpty { null },
        columns = listOf("Bag", "kg", "Type"), rows = bags.map { listOf(it.name, Num.fmtSmart(it.kg, 2), if (it.cabin) "Cabin" else "Checked") },
        note = "Allowances differ by airline, route and fare. Check the baggage line on your e-ticket, and weigh with a little margin.",
    )
}
