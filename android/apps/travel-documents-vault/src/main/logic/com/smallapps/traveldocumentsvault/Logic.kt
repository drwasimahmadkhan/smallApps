package com.smallapps.traveldocumentsvault

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.temporal.ChronoUnit

enum class Kind(val label: String) { PASSPORT("Passport"), VISA("Visa"), ID("ID card"), TICKET("Ticket"), INSURANCE("Insurance"), LICENCE("Licence"), OTHER("Other") }

fun kindOf(s: String): Kind {
    val t = s.lowercase()
    return when {
        "passport" in t -> Kind.PASSPORT
        "visa" in t -> Kind.VISA
        listOf("cnic", "nicop", "id card", "poc", "identity").any { it in t } -> Kind.ID
        listOf("ticket", "flight", "boarding", "train", "bus") .any { it in t } -> Kind.TICKET
        "insurance" in t -> Kind.INSURANCE
        "licen" in t || "idp" in t -> Kind.LICENCE
        else -> Kind.OTHER
    }
}

/** [date] is the expiry date, or the travel date for a ticket. */
data class Doc(val type: String, val kind: Kind, val holder: String, val number: String, val date: LocalDate, val notes: String)

/** Lines like "Passport | Ali Raza | AB1234567 | 2031-05-10": type | whose | number | expiry (travel date for a ticket) | notes. */
fun parseDocs(text: String?): List<Doc> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add a document, like \"Passport | Ali Raza | AB1234567 | 2031-05-10\".")
    if (lines.size > 500) fail("Keep to 500 documents or fewer.")
    return lines.mapIndexed { i, line ->
        val p = line.split("|").map { it.trim() }
        if (p.size !in 4..5 || p[0].isEmpty() || p[1].isEmpty()) fail("Line ${i + 1}: write type | whose | number | expiry date, like \"Passport | Ali Raza | AB1234567 | 2031-05-10\".")
        Doc(p[0], kindOf(p[0]), p[1], p[2], Dates.parse(p[3], "the date on line ${i + 1}"), p.getOrNull(4) ?: "")
    }
}

private val TOKEN = Regex("""[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*""")

/** Hides every long code that has a digit in it: 8+ letters and digits keep the last 4, 6 or 7 keep the last 2. "PK-757" and "LHE-JED" stay. */
fun mask(s: String): String = TOKEN.replace(s) { m ->
    val t = m.value
    val alnum = t.count { it.isLetterOrDigit() }
    if (alnum < 6 || t.none { it.isDigit() }) t else {
        var keep = if (alnum >= 8) 4 else 2
        val out = StringBuilder()
        for (c in t.reversed()) out.append(if (!c.isLetterOrDigit()) c else if (keep-- > 0) c else '•')
        out.reverse().toString()
    }
}

private fun inDays(n: Long) = when (n) { 0L -> "today"; 1L -> "tomorrow"; else -> if (n > 0) "in $n days" else "${-n} days ago" }

fun buildSpec() = AppSpec(
    title = "Travel Documents Vault",
    tagline = "Passport and ticket info",
    fields = listOf(
        Field("docs", "Documents: type | whose | number | expiry or travel date | notes", FieldType.MULTILINE,
            "Passport | Ali Raza | AB1234567 | 2027-05-10\nPassport | Sana Ali | CD7654321 | 2031-08-22\nVisa | Ali Raza | Umrah visa 12345678 | 2027-02-05\n" +
                "Visa | Sana Ali | Umrah visa 87654321 | 2027-01-20\nCNIC | Ali Raza | 35202-1234567-1 | 2029-03-01\n" +
                "Ticket | Ali Raza | PK-757 LHE-JED, PNR X7K2LM | 2027-01-10 | departs 03:15, 2 x 23 kg\nTicket | Ali Raza | PK-758 JED-LHE, PNR X7K2LM | 2027-01-24 | departs 21:40\n" +
                "Insurance | Ali Raza | Policy TI-99881 | 2027-01-25 | helpline on the card",
            help = "For a ticket, the date is the travel date. Never keep PINs or passwords here."),
        Field("from", "Trip starts (leave empty for no trip)", FieldType.DATE, "2027-01-10"),
        Field("to", "Trip ends (return date)", FieldType.DATE, "2027-01-24"),
        Field("months", "Passport must be valid for (months after return)", default = "6", help = "Many countries ask for 6 months. Check the rule for yours."),
        Field("today", "Today", FieldType.DATE, Dates.today()),
        Field("full", "Show full numbers", FieldType.CHECK, "false"),
    ),
) { v ->
    val docs = parseDocs(v["docs"])
    val today = Dates.parse(v["today"], "Today")
    val months = Num.parseInt(v["months"], "Months of passport validity", min = 0, max = 24)
    val hasTrip = !v["from"].isNullOrBlank() || !v["to"].isNullOrBlank()
    val from = if (hasTrip) Dates.parse(v["from"], "the trip start") else null
    val to = if (hasTrip) Dates.parse(v["to"], "the return date") else null
    if (from != null && to!!.isBefore(from)) fail("The return date is before the trip starts.")
    if (from != null && ChronoUnit.DAYS.between(from, to) > 3650) fail("A trip can be up to 10 years long.")
    val until = to ?: today
    val show: (String) -> String = { if (v["full"] == "true") it else mask(it) }
    fun status(d: Doc): Pair<Boolean, String> {
        if (d.kind == Kind.TICKET) {
            val n = ChronoUnit.DAYS.between(today, d.date)
            val outside = from != null && (d.date.isBefore(from) || d.date.isAfter(to))
            return false to (if (n < 0) "Travelled ${d.date}" else "Travel ${inDays(n)}") + if (outside && n >= 0) " (not on your trip dates)" else ""
        }
        if (d.date.isBefore(today)) return true to "Expired ${inDays(ChronoUnit.DAYS.between(today, d.date))}"
        return when (d.kind) {
            Kind.PASSPORT -> {
                val need = until.plusMonths(months.toLong())
                if (d.date.isBefore(need)) true to "Renew: should be valid until $need" else false to "Valid"
            }
            Kind.VISA, Kind.INSURANCE, Kind.ID, Kind.LICENCE ->
                if (to != null && d.date.isBefore(to)) true to "Ends before you return ($to)"
                else if (to == null && ChronoUnit.DAYS.between(today, d.date) < 90) true to "Ends ${inDays(ChronoUnit.DAYS.between(today, d.date))}"
                else false to "Valid"
            else -> if (to != null && d.date.isBefore(to)) true to "Ends during the trip" else false to "Valid"
        }
    }
    val st = docs.map { it to status(it) }
    val action = st.filter { it.second.first }
    val next = docs.filter { it.kind == Kind.TICKET && !it.date.isBefore(today) }.minByOrNull { it.date }
    val needPassport = until.plusMonths(months.toLong())
    Output(
        items = listOf(
            "Needs attention" to if (action.isEmpty()) "Nothing, all set" else "${action.size}: " + action.joinToString(", ") { "${it.first.kind.label.lowercase()} of ${it.first.holder}" },
            "Trip" to if (from == null) "No trip dates" else "$from to $to (${ChronoUnit.DAYS.between(from, to) + 1} days), starts ${inDays(ChronoUnit.DAYS.between(today, from))}",
            "Passports must be valid until" to "$needPassport ($months months after ${if (to == null) "today" else "you return"})",
            "Next journey" to (next?.let { "${show(it.number)} on ${it.date} (${inDays(ChronoUnit.DAYS.between(today, it.date))})" } ?: "No ticket ahead"),
            "Documents" to "${docs.size} for ${docs.map { it.holder.lowercase() }.distinct().size} ${if (docs.map { it.holder.lowercase() }.distinct().size == 1) "person" else "people"}",
        ),
        columns = listOf("Type", "Whose", "Number", "Date", "Status", "Notes"),
        rows = st.sortedWith(compareBy({ !it.second.first }, { it.first.date })).map { (d, s) ->
            listOf(d.type, d.holder, show(d.number), d.date.toString(), s.second, d.notes)
        },
        note = "This keeps notes on your phone as plain text; it is not encrypted. Numbers are hidden until you tick Show full numbers. " +
            "Entry rules differ by country: check with the embassy or airline before you travel.",
    )
}
