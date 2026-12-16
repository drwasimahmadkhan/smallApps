package com.smallapps.tailormeasurements

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

const val CM_PER_INCH = 2.54

/** Usual adult and child ranges in inches; a value outside is probably a typo. */
val RANGES = mapOf(
    "length" to 15.0..60.0, "chest" to 18.0..70.0, "waist" to 16.0..70.0, "hip" to 18.0..75.0, "shoulder" to 8.0..30.0,
    "sleeve" to 8.0..40.0, "collar" to 9.0..25.0, "armhole" to 8.0..35.0, "shalwar" to 20.0..50.0, "trouser" to 20.0..50.0,
    "paincha" to 4.0..20.0, "cuff" to 4.0..15.0,
)

data class Customer(val name: String, val sizes: List<Pair<String, Double>>)

/** Lines like "Ahmed Raza: length 40, chest 42, collar 15.5". */
fun parseBook(text: String?): List<Customer> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val k = line.indexOf(':')
        if (k <= 0) fail("Line ${i + 1}: write the name, a colon, then measurements, like \"Ahmed: length 40, chest 42\".")
        val name = line.substring(0, k).trim()
        val sizes = line.substring(k + 1).split(",").map { it.trim() }.filter { it.isNotEmpty() }.map { part ->
            val m = Regex("""^(.*\D)\s+(\d+(?:\.\d+)?)$""").matchEntire(part) ?: fail("Line ${i + 1}: \"$part\" needs a name and a number, like \"chest 42\".")
            m.groupValues[1].trim().lowercase() to Num.parse(m.groupValues[2], "${m.groupValues[1].trim()} for $name", positive = true, max = 200.0)
        }
        if (sizes.isEmpty()) fail("Line ${i + 1}: add at least one measurement for $name.")
        sizes.groupBy { it.first }.values.firstOrNull { it.size > 1 }?.let { fail("Line ${i + 1}: ${it[0].first} is written twice for $name.") }
        Customer(name, sizes)
    }
    if (out.isEmpty()) fail("Add at least one customer.")
    out.groupBy { it.name.lowercase() }.values.firstOrNull { it.size > 1 }?.let { fail("${it[0].name} is written twice. Add something to tell them apart, like \"${it[0].name} (Model Town)\".") }
    return out
}

fun cap(s: String) = s.replaceFirstChar { it.uppercase() }

fun buildSpec() = AppSpec(
    title = "Tailor Measurements",
    tagline = "Customer measurements",
    fields = listOf(
        Field("book", "Customers: name: measurement value, ...", FieldType.MULTILINE,
            "Ahmed Raza: length 40, chest 42, waist 36, shoulder 18, sleeve 24, collar 15.5, shalwar 39, paincha 8\n" +
                "Bilal Sheikh: length 42, chest 46, waist 40, shoulder 19, sleeve 25, collar 16.5, shalwar 40, paincha 8.5\n" +
                "Usman (kid): length 26, chest 28, waist 25, shoulder 13, sleeve 17, collar 12, shalwar 28, paincha 6"),
        Field("find", "Find customer", FieldType.TEXT, "ahmed", help = "Part of the name is enough. Leave empty to see everyone."),
        Field("unit", "Measurements are written in", FieldType.SELECT, "Inches", listOf("Inches", "Centimetres")),
        Field("order", "Order note for the slip (optional)", FieldType.TEXT, "2 suits, wash and wear, ban collar"),
    ),
) { v ->
    val book = parseBook(v["book"])
    val cm = v["unit"] == "Centimetres"
    fun inches(x: Double) = if (cm) x / CM_PER_INCH else x
    val odd = book.flatMap { c -> c.sizes.filter { (k, x) -> RANGES[k]?.let { inches(x) !in it } ?: false }.map { "${c.name}: ${it.first} ${Num.fmtSmart(it.second, 2)}" } }
    val q = v["find"].orEmpty().trim().lowercase()
    val found = if (q.isEmpty()) emptyList() else book.firstOrNull { it.name.lowercase() == q }?.let { listOf(it) } ?: book.filter { q in it.name.lowercase() }
    val one = found.singleOrNull()
    val unit = if (cm) "cm" else "in"
    val head = listOf("Customer" to when {
        q.isEmpty() -> "Showing everyone"
        found.isEmpty() -> "No one named \"${v["find"]!!.trim()}\""
        one != null -> one.name
        else -> "${found.size} match: " + found.joinToString(", ") { it.name }
    }, "Customers in book" to "${book.size}", "Check these (unusual sizes)" to odd.joinToString("; ").ifEmpty { "None" })
    if (one != null) {
        val slip = buildString {
            append(one.name).append('\n')
            one.sizes.forEach { (k, x) -> append(cap(k)).append(": ").append(Num.fmtSmart(x, 2)).append(' ').append(unit).append('\n') }
            v["order"]?.trim()?.takeIf { it.isNotEmpty() }?.let { append("Order: ").append(it) }
        }.trim()
        Output(items = head + ("Measurements" to "${one.sizes.size}"),
            columns = listOf("Measurement", "Inches", "cm"),
            rows = one.sizes.map { (k, x) -> listOf(cap(k), Num.fmtSmart(Num.round(inches(x), 2), 2), Num.fmtSmart(Num.round(inches(x) * CM_PER_INCH, 1), 1)) },
            text = slip, note = "Tap Copy result to send the slip to the karigar or the customer on WhatsApp.")
    } else {
        val list = if (found.isEmpty()) book else found
        Output(items = head + ("Shown" to "${list.size}"),
            columns = listOf("Name", "Length", "Chest", "Waist", "Shoulder", "Collar"),
            rows = list.map { c -> listOf(c.name) + listOf("length", "chest", "waist", "shoulder", "collar").map { k -> c.sizes.firstOrNull { it.first == k }?.let { Num.fmtSmart(it.second, 2) } ?: "—" } },
            note = "Sizes are shown as written ($unit). Type a name above to see one customer's full slip.")
    }
}
