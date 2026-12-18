package com.smallapps.customerlist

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

data class Customer(val name: String, val phone: String, val digits: String, val area: String, val last: LocalDate?, val note: String)

/**
 * Pakistani numbers: "+92 321 7654321", "0092-321-7654321", "92 321 7654321", "3217654321" and "0321 7654321" all become "0321-7654321".
 * Landlines and other numbers are kept as typed. Returns (display, digits only).
 */
fun phone(raw: String, label: String): Pair<String, String> {
    val t = raw.trim()
    if (t.isEmpty()) return "—" to ""
    if (!Regex("""^\+?[0-9 ()\-]+$""").matches(t)) fail("$label: \"$t\" is not a phone number. Use digits, spaces, dashes or a leading +.")
    var d = t.filter { it.isDigit() }
    if (t.startsWith("+92")) d = "0" + d.drop(2) else if (d.startsWith("0092")) d = "0" + d.drop(4) else if (Regex("""^923\d{9}$""").matches(d)) d = "0" + d.drop(2) else if (Regex("""^3\d{9}$""").matches(d)) d = "0$d"
    if (d.length !in 7..13) fail("$label: \"$t\" has ${d.length} digits; a phone number has 7 to 13.")
    return (if (Regex("""^03\d{9}$""").matches(d)) d.take(4) + "-" + d.drop(4) else t) to d
}

/** Lines like "Haji Aslam, 0300-1234567, Saddar, 2026-12-10, buys rice in bulk" (the note may contain commas). */
fun parseCustomers(text: String?, today: LocalDate): List<Customer> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        // Rows keeps the note (5th field) exactly as typed, "owes 8,400" included; split(",") turned it into "owes 8, 400".
        val p = Rows.fields(line, 4..5, limit = 5)
        if (p.size < 4 || p[0].isEmpty()) fail("Line ${i + 1}: write name, phone, area, last contact date, note, like \"Haji Aslam, 0300-1234567, Saddar, 2026-12-10, buys rice\".")
        val (shown, digits) = phone(p[1], "Line ${i + 1}")
        val last = p[3].takeIf { it.isNotEmpty() }?.let { Dates.parse(it, "the last contact date on line ${i + 1}") }
        if (last != null && last.isAfter(today)) fail("Line ${i + 1}: the last contact date is after today.")
        Customer(p[0], shown, digits, p[2], last, p.getOrNull(4).orEmpty())
    }
    if (out.isEmpty()) fail("Add at least one customer.")
    return out
}

fun matches(c: Customer, q: String): Boolean {
    val words = q.lowercase().split(Regex("\\s+")).filter { it.isNotEmpty() }
    return words.all { w ->
        val wd = w.filter { it.isDigit() }
        listOf(c.name, c.area, c.note, c.phone).any { it.lowercase().contains(w) } || (wd.length >= 3 && wd.length == w.length && c.digits.contains(wd))
    }
}

fun buildSpec() = AppSpec(
    title = "Customer List",
    tagline = "Contacts with notes",
    fields = listOf(
        Field("customers", "Customers: name, phone, area, last contact, note", FieldType.MULTILINE,
            "Haji Aslam, 0300-1234567, Saddar, 2026-12-10, buys rice in bulk every month\nMrs. Farah Naz, +92 321 7654321, Gulberg, 2026-10-28, wants a sample of the new lawn\n" +
                "Bilal Electronics, 042-35761234, Hall Road, 2026-11-15, pays by cheque, 30 days credit\nShahid Pervaiz, 0333 5558899, Saddar, 2026-09-02,\nNoreen, 03451239876, Model Town, 2026-12-14, birthday 22 Dec",
            help = "Leave the last contact date blank if you have not spoken yet. Notes can be as long as you like."),
        Field("search", "Search name, phone, area or note", FieldType.TEXT, ""),
        Field("days", "Follow up after no contact for (days)", default = "30"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val all = parseCustomers(v["customers"], today)
    val days = Num.parseInt(v["days"], "Follow-up days", min = 1, max = 3650)
    val q = v["search"]?.trim().orEmpty()
    fun since(c: Customer) = c.last?.let { ChronoUnit.DAYS.between(it, today) }
    val due = all.filter { (since(it) ?: Long.MAX_VALUE) >= days }.sortedByDescending { since(it) ?: Long.MAX_VALUE }
    val shown = (if (q.isEmpty()) all else all.filter { matches(it, q) }).sortedBy { it.name.lowercase() }
    val dupes = all.filter { it.digits.isNotEmpty() }.groupBy { it.digits }.values.filter { it.size > 1 }
    val areas = all.groupBy { it.area.ifEmpty { "No area" } }.entries.sortedWith(compareByDescending<Map.Entry<String, List<Customer>>> { it.value.size }.thenBy { it.key.lowercase() })
    Output(
        items = listOf(
            "Due for a follow-up" to if (due.isEmpty()) "Nobody" else "${due.size}: " + due.joinToString(", ") { c -> c.name + " (" + (since(c)?.let { "$it days" } ?: "never contacted") + ")" },
            "Showing" to if (q.isEmpty()) "All ${all.size} customers" else "${shown.size} of ${all.size} match \"$q\"",
            "Customers by area" to areas.joinToString(", ") { "${it.key} ${it.value.size}" },
            "Same phone number twice" to if (dupes.isEmpty()) "None" else dupes.joinToString("; ") { g -> "${g[0].phone}: " + g.joinToString(" and ") { it.name } },
        ),
        columns = listOf("Name", "Phone", "Area", "Last contact", "Days", "Note"),
        rows = shown.map { listOf(it.name, it.phone, it.area.ifEmpty { "—" }, it.last?.toString() ?: "Never", since(it)?.toString() ?: "—", it.note.ifEmpty { "—" }) },
        note = "Search looks in names, phone numbers, areas and notes; type several words to narrow it down. " +
            "Mobile numbers are shown as 03XX-XXXXXXX. Copy result to paste the list into a message or a note.",
    )
}
