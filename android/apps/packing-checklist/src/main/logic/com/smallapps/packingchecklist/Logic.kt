package com.smallapps.packingchecklist

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

data class Pack(val item: String, val qty: Int)

val TRIPS = listOf("Cold / northern areas", "Hot weather / beach", "City / work trip", "Umrah", "Wedding / family visit")

/** Clothes are planned for this many days; with washing available, for at most 4. */
fun clothesDays(days: Int, laundry: Boolean) = if (laundry) minOf(days, 4) else days

/** The packing list for one trip. Per-person items are multiplied by the number of travellers. */
fun packingList(trip: String, days: Int, people: Int, laundry: Boolean): List<Pack> {
    val c = clothesDays(days, laundry)
    fun each(item: String, n: Int) = Pack(item, n * people)
    fun shared(item: String) = Pack(item, 1)
    val base = listOf(
        each("Shirts / kameez", c), each("Trousers / shalwar", (c + 1) / 2), each("Underwear", c + 1), each("Socks (pairs)", c),
        each("Sleepwear", 1), each("Toothbrush and paste", 1), shared("Soap and shampoo"), shared("Phone charger and power bank"),
        each("CNIC or passport and tickets", 1), shared("Medicines and first aid"), shared("Cash and cards"),
    )
    val extra = when (trip) {
        "Cold / northern areas" -> listOf(each("Warm jacket", 1), each("Sweater", (c + 2) / 3), each("Thermal inner set", 2), each("Woollen cap and gloves", 1),
            shared("Lip balm and cold cream"), each("Warm shoes", 1))
        "Hot weather / beach" -> listOf(each("Cap or hat", 1), shared("Sunscreen"), each("Sunglasses", 1), each("Water bottle", 1),
            each("Chappal / sandals", 1), shared("ORS sachets"))
        "City / work trip" -> listOf(each("Formal outfit for meetings", 1), each("Formal shoes", 1), each("Laptop and charger", 1), shared("Pen and notebook"))
        "Umrah" -> listOf(each("Ihram (men) or loose abaya (women)", 2), each("Small prayer mat", 1), shared("Unscented soap and shampoo"),
            each("Comfortable sandals", 1), each("Shoe bag for the Haram", 1), each("Small dua book", 1), shared("Umbrella for the sun"))
        "Wedding / family visit" -> listOf(each("Outfit for each function", minOf(days, 3)), each("Shoes for functions", 1), each("Jewellery / cufflinks", 1),
            shared("Gifts and salami envelopes"), shared("Travel iron"))
        else -> fail("Pick a trip type.")
    }
    return base + extra
}

/** "Glasses" or "Gifts, 3": your own items, quantity optional. */
fun parseExtras(text: String?): List<Pack> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.size > 100) fail("Add 100 of your own items or fewer.")
    return lines.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        if (p.size > 2 || p[0].isEmpty()) fail("Your item ${i + 1}: write item, quantity, like \"Gifts, 3\".")
        Pack(p[0], p.getOrNull(1)?.let { Num.parseInt(it, "Quantity of ${p[0]}", min = 1, max = 999) } ?: 1)
    }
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

fun buildSpec() = AppSpec(
    title = "Packing Checklist",
    tagline = "Trip packing lists",
    fields = listOf(
        Field("trip", "Trip type", FieldType.SELECT, TRIPS[0], options = TRIPS),
        Field("days", "Days away", default = "5"),
        Field("people", "Travellers", default = "2"),
        Field("laundry", "I can wash clothes there", FieldType.CHECK, "false"),
        Field("extra", "Your own items (item, quantity)", FieldType.MULTILINE, "Glasses\nDry fruit for the road, 2"),
        Field("packed", "Packed item numbers", FieldType.TEXT, "", help = "Like 1-4, 9. Clear it to start packing again."),
    ),
) { v ->
    val days = Num.parseInt(v["days"], "Days away", min = 1, max = 60)
    val people = Num.parseInt(v["people"], "Travellers", min = 1, max = 20)
    val laundry = v["laundry"] == "true"
    val list = packingList(v["trip"].orEmpty(), days, people, laundry) + parseExtras(v["extra"])
    val packed = parseTicks(v["packed"], list.size)
    val left = list.indices.filter { it + 1 !in packed }
    val c = clothesDays(days, laundry)
    Output(
        items = listOf(
            "Packed" to "${packed.size} of ${list.size} (${Num.pct(packed.size * 100.0 / list.size, 0)})",
            "Still to pack" to "${left.size}",
            "Next to pack" to (left.firstOrNull()?.let { "${it + 1}. ${list[it].item}" } ?: "All packed, have a safe trip"),
            "Clothes planned for" to (if (c == 1) "1 day" else "$c days") + if (c < days) " (washing on the way)" else "",
            "Pieces in total" to "${list.sumOf { it.qty }}",
        ),
        columns = listOf("#", "Item", "Qty", "Status"),
        rows = list.mapIndexed { i, p -> listOf("${i + 1}", p.item, "${p.qty}", if (i + 1 in packed) "Packed" else "To pack") },
        note = "Quantities are a starting point for $people ${if (people == 1) "traveller" else "travellers"}; shared items such as the charger are counted once. Check the weather before you go.",
    )
}
