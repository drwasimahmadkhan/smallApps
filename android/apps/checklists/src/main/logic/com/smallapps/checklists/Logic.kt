package com.smallapps.checklists

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

data class Item(val number: Int, val text: String, val section: String)

/** Items one per line; a line starting with "#" starts a section, like "# Kitchen". */
fun parseItems(text: String?): List<Item> {
    val out = mutableListOf<Item>()
    var section = "General"
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.forEachIndexed { i, line ->
        if (line.startsWith("#")) {
            section = line.trimStart('#').trim().ifEmpty { fail("Line ${i + 1}: write a section name after #.") }
        } else {
            out += Item(out.size + 1, line.removePrefix("-").trim().ifEmpty { fail("Line ${i + 1}: the item is empty.") }, section)
        }
    }
    if (out.isEmpty()) fail("Add at least one item to the checklist.")
    if (out.size > 300) fail("Keep a checklist to 300 items or fewer.")
    return out
}

/** "1, 2, 4-6" -> {1, 2, 4, 5, 6}; every number must be an item on the list. */
fun parseTicks(text: String?, count: Int): Set<Int> {
    val out = sortedSetOf<Int>()
    text.orEmpty().replace(Regex("""\s*-\s*"""), "-").split(",", " ", ";").map { it.trim() }.filter { it.isNotEmpty() }.forEach { tok ->
        val r = Regex("""^(\d+)-(\d+)$""").matchEntire(tok)
        val (a, b) = if (r != null) r.groupValues[1] to r.groupValues[2] else tok to tok
        val from = Num.parseInt(a, "Ticked item \"$tok\"", min = 1, max = count)
        val to = Num.parseInt(b, "Ticked item \"$tok\"", min = 1, max = count)
        if (to < from) fail("Write the range $tok from small to large, like ${to}-${from}.")
        out.addAll(from..to)
    }
    return out
}

fun buildSpec() = AppSpec(
    title = "Checklists",
    tagline = "Reusable checklists",
    fields = listOf(
        Field("name", "Checklist name", FieldType.TEXT, "Before leaving home"),
        Field("items", "Items, one per line (# starts a section)", FieldType.MULTILINE,
            "# Doors\nLock main gate\nLock roof door\n# Power\nSwitch off geyser\nSwitch off iron\nTurn off water motor\n# Take with you\nWallet and CNIC\nPhone and charger\nHouse keys"),
        Field("done", "Ticked item numbers", FieldType.TEXT, "1-2, 4",
            help = "Like 1, 2, 4-6. Clear this box to start the same checklist again; the items stay saved."),
        Field("leftOnly", "Show only items still to do", FieldType.CHECK, "false"),
    ),
) { v ->
    val items = parseItems(v["items"])
    val done = parseTicks(v["done"], items.size)
    val left = items.filter { it.number !in done }
    val sections = items.map { it.section }.distinct()
    val complete = sections.filter { s -> items.filter { it.section == s }.all { it.number in done } }
    val pct = done.size * 100.0 / items.size
    Output(
        items = listOf(
            v["name"].orEmpty().trim().ifEmpty { "Checklist" } to "${done.size} of ${items.size} done (${Num.pct(pct, 0)})",
            "Still to do" to "${left.size}",
            "Next item" to (left.firstOrNull()?.let { "${it.number}. ${it.text}" } ?: "All done"),
            "Sections complete" to (if (complete.isEmpty()) "None yet" else complete.joinToString(", ")) + " (${complete.size} of ${sections.size})",
        ),
        columns = listOf("#", "Item", "Section", "Status"),
        rows = items.filter { !(v["leftOnly"] == "true" && it.number in done) }.map { listOf("${it.number}", it.text, it.section, if (it.number in done) "Done" else "To do") },
        note = if (left.isEmpty()) "Everything is ticked. Clear the ticked numbers to use this checklist again." else "Tick an item by adding its number above. The list stays saved on your phone for next time.",
    )
}
