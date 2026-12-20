package com.smallapps.packinglist

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

/** One line of the master list. [perDay] items are multiplied by the trip's days; [lastMinute] items are packed on the way out. */
data class Item(val name: String, val tags: Set<String>, val bag: String, val qty: Int, val perDay: Boolean, val lastMinute: Boolean)

private val TAG = Regex("""^[a-z0-9]+$""")

/**
 * Master list lines: "item, tags, bag, quantity". Tags are words separated by spaces ("always" goes on every trip);
 * quantity is a number or "1/day"; start the item with ! for things packed at the last minute.
 */
fun parseMaster(text: String?): List<Item> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Write your master list: one item per line, like \"Phone charger, always, Handbag\".")
    if (lines.size > 200) fail("Keep the master list to 200 lines or fewer.")
    val items = lines.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        if (p.size !in 3..4 || p[0].trimStart('!').isBlank() || p[2].isEmpty())
            fail("Line ${i + 1}: write item, tags, bag (and quantity), like \"Warm jacket, cold, Suitcase\" or \"Socks, always, Suitcase, 1/day\".")
        val tags = p[1].lowercase().split(Regex("""[\s/]+""")).filter { it.isNotEmpty() }.toSet()
        if (tags.isEmpty()) fail("Line ${i + 1}: give at least one tag, like always, cold or flight.")
        tags.firstOrNull { !TAG.matches(it) }?.let { fail("Line ${i + 1}: the tag \"$it\" should be one word of letters or digits.") }
        val q = p.getOrNull(3)?.lowercase()?.replace(" ", "") ?: "1"
        val perDay = q.endsWith("/day")
        val qty = Num.parseInt(q.removeSuffix("/day"), "Quantity on line ${i + 1}", min = 1, max = 99)
        Item(p[0].trimStart('!').trim(), tags, p[2], qty, perDay, p[0].startsWith("!"))
    }
    items.groupBy { it.name.lowercase() }.values.firstOrNull { it.size > 1 }?.let { fail("\"${it[0].name}\" is listed twice. Keep one line per item.") }
    return items
}

/** "1, 2, 4-6" -> {1, 2, 4, 5, 6}. */
fun parseTicks(text: String?, count: Int): Set<Int> {
    val out = sortedSetOf<Int>()
    text.orEmpty().replace(Regex("""\s*-\s*"""), "-").split(",", " ", ";").map { it.trim() }.filter { it.isNotEmpty() }.forEach { tok ->
        val r = Regex("""^(\d+)-(\d+)$""").matchEntire(tok)
        val from = Num.parseInt(r?.groupValues?.get(1) ?: tok, "Packed item \"$tok\"", min = 1, max = count)
        val to = Num.parseInt(r?.groupValues?.get(2) ?: tok, "Packed item \"$tok\"", min = 1, max = count)
        if (to < from) fail("Write the range $tok from small to large.")
        out.addAll(from..to)
    }
    return out
}

data class Line(val item: Item, val qty: Int)

/** Items for this trip: everything tagged "always" plus anything sharing a tag with the trip, grouped by bag in list order. */
fun tripList(master: List<Item>, tripTags: Set<String>, days: Int): List<Line> {
    val bags = master.map { it.bag.lowercase() }.distinct()
    return master.filter { "always" in it.tags || it.tags.any { t -> t in tripTags } }
        .sortedBy { bags.indexOf(it.bag.lowercase()) }
        .map { Line(it, if (it.perDay) minOf(99, it.qty * days) else it.qty) }
}

fun buildSpec() = AppSpec(
    title = "Packing List",
    tagline = "Trip packing",
    fields = listOf(
        Field("master", "My master list: item, tags, bag, quantity", FieldType.MULTILINE,
            "Passport and CNIC, always, Handbag\n!Phone and charger, always, Handbag\n!Medicines, always, Handbag\nToothbrush and paste, always, Suitcase\n" +
                "Shalwar kameez, always, Suitcase, 1/day\nSocks, always, Suitcase, 1/day\nWarm jacket, cold, Suitcase\nWoollen cap and gloves, cold, Suitcase\n" +
                "Sunscreen, hot beach, Suitcase\nLaptop and charger, work, Backpack\nNeck pillow, flight, Backpack\nPrayer mat, umrah, Suitcase\nIhram, umrah, Suitcase, 2",
            help = "Tags are words like always, cold, hot, work, flight or umrah. Quantity can be 2 or 1/day. Start with ! for last-minute things."),
        Field("tags", "This trip's tags", FieldType.TEXT, "cold flight", help = "Items tagged always are included anyway."),
        Field("days", "Days away", default = "4"),
        Field("packed", "Packed item numbers", FieldType.TEXT, "", help = "Like 1-4, 9. Clear it to start packing again."),
    ),
) { v ->
    val master = parseMaster(v["master"])
    val tripTags = v["tags"].orEmpty().lowercase().split(Regex("""[\s,/]+""")).filter { it.isNotEmpty() }.toSet()
    tripTags.firstOrNull { !TAG.matches(it) }?.let { fail("The trip tag \"$it\" should be one word of letters or digits.") }
    val days = Num.parseInt(v["days"], "Days away", min = 1, max = 90)
    val list = tripList(master, tripTags, days)
    val packed = parseTicks(v["packed"], maxOf(1, list.size)).filter { it <= list.size }.toSet()
    val unused = tripTags.filter { t -> t != "always" && master.none { t in it.tags } }
    val left = list.indices.filter { it + 1 !in packed }
    val lastMinute = left.filter { list[it].item.lastMinute }
    val bags = list.groupBy { it.item.bag }
    Output(
        items = listOf(
            "Packed" to "${packed.size} of ${list.size} items (${Num.pct(if (list.isEmpty()) 0.0 else packed.size * 100.0 / list.size, 0)})",
            "Still to pack" to (left.filter { !list[it].item.lastMinute }.take(3).joinToString(", ") { "${it + 1}. ${list[it].item.name}" }.ifEmpty { "Nothing, apart from last-minute things" }),
            "Grab on the way out" to lastMinute.joinToString(", ") { list[it].item.name }.ifEmpty { "Nothing left" },
            "Bags" to bags.entries.joinToString(", ") { (b, l) -> "$b ${l.sumOf { it.qty }}" },
            "Tags with no items" to unused.joinToString(", ").ifEmpty { "None" },
        ),
        columns = listOf("#", "Item", "Qty", "Bag", "Status"),
        rows = list.mapIndexed { i, l ->
            listOf("${i + 1}", l.item.name + if (l.item.lastMinute) " (last minute)" else "", "${l.qty}", l.item.bag, if (i + 1 in packed) "Packed" else "To pack")
        },
        note = "Keep one master list for all your trips and pick the tags for each one. Per-day items are counted for $days ${if (days == 1) "day" else "days"} (at most 99). " +
            "Numbers follow the table, so clear the packed numbers if you change the tags.",
    )
}
