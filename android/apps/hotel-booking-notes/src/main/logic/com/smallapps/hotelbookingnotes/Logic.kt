package com.smallapps.hotelbookingnotes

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

data class Booking(
    val hotel: String, val city: String, val checkIn: LocalDate, val checkOut: LocalDate, val ref: String,
    val price: Double, val paid: Double, val cancelBy: LocalDate?, val notes: String, val line: Int,
) {
    val nights: Long get() = ChronoUnit.DAYS.between(checkIn, checkOut)
    val balance: Double get() = price - paid
}

private val PAID = Regex("""^(?i)paid\s*:?\s*""")
private val CANCEL = Regex("""^(?i)(free\s+)?cancel(lation)?\s*:?\s*(by|until|till)?\s*""")

/**
 * Lines like "Pearl Continental, Lahore, 2026-12-24, 2026-12-26, PC-88231, 42000, paid 10000, cancel by 2026-12-18, breakfast included":
 * hotel, city, check-in, check-out, confirmation number, total price, then optional "paid N", "cancel by DATE" and notes.
 */
fun parseBookings(text: String?): List<Booking> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add a booking, like \"Pearl Continental, Lahore, 2026-12-24, 2026-12-26, PC-88231, 42000\".")
    if (lines.size > 200) fail("Keep the list to 200 bookings or fewer.")
    return lines.mapIndexed { i, line ->
        val n = i + 1
        val p = Rows.fields(line)
        if (p.size < 6 || p[0].isEmpty() || p[1].isEmpty())
            fail("Line $n: write hotel, city, check-in, check-out, confirmation no., total price, like \"PC, Lahore, 2026-12-24, 2026-12-26, PC-88231, 42000\".")
        val cin = Dates.parse(p[2], "the check-in date on line $n")
        val cout = Dates.parse(p[3], "the check-out date on line $n")
        if (!cout.isAfter(cin)) fail("Line $n: check-out must be after check-in.")
        if (ChronoUnit.DAYS.between(cin, cout) > 90) fail("Line $n: a stay of more than 90 nights looks like a typing mistake.")
        val price = Num.parse(p[5], "Total price on line $n", min = 0.0, max = 1e10)
        var paid: Double? = null; var cancel: LocalDate? = null
        val notes = mutableListOf<String>()
        for (x in p.drop(6).filter { it.isNotEmpty() }) {
            val low = x.lowercase()
            when {
                low.startsWith("paid") -> {
                    if (paid != null) fail("Line $n: give the amount paid only once.")
                    paid = Num.parse(x.replace(PAID, ""), "Amount paid on line $n", min = 0.0, max = 1e10)
                }
                low.startsWith("cancel") || low.startsWith("free cancel") -> {
                    if (cancel != null) fail("Line $n: give the free cancellation date only once.")
                    cancel = Dates.parse(x.replace(CANCEL, ""), "the cancel-by date on line $n")
                }
                else -> notes += x
            }
        }
        if ((paid ?: 0.0) > price + 0.005) fail("Line $n: paid is more than the total price.")
        Booking(p[0], p[1], cin, cout, p[4].ifEmpty { "—" }, price, paid ?: 0.0, cancel, notes.joinToString(", "), i)
    }
}

/** Pairs of bookings that share at least one night (check-in of the later one is before check-out of the earlier). */
fun clashes(list: List<Booking>): List<Pair<Booking, Booking>> {
    val s = list.sortedWith(compareBy({ it.checkIn }, { it.line }))
    return s.indices.flatMap { i -> (i + 1 until s.size).filter { j -> s[j].checkIn.isBefore(s[i].checkOut) }.map { s[i] to s[it] } }
}

/** Nights with no room between one stay and the next, for gaps of 1 to 7 nights (longer gaps are taken as separate trips). */
fun gaps(list: List<Booking>): List<String> {
    val s = list.sortedWith(compareBy({ it.checkIn }, { it.line }))
    var lastOut: Booking? = null
    val out = mutableListOf<String>()
    for (b in s) {
        val prev = lastOut
        if (prev != null) {
            val g = ChronoUnit.DAYS.between(prev.checkOut, b.checkIn)
            if (g in 1..7) out += "${if (g == 1L) "1 night" else "$g nights"} from ${prev.checkOut} between ${prev.hotel} and ${b.hotel}"
        }
        if (prev == null || b.checkOut.isAfter(prev.checkOut)) lastOut = b
    }
    return out
}

private fun days(d: Long) = if (d == 1L) "1 day" else "$d days"
private fun rel(d: Long) = when (d) { 0L -> "today"; 1L -> "tomorrow"; else -> "in ${days(d)}" }

fun buildSpec() = AppSpec(
    title = "Hotel Booking Notes",
    tagline = "Confirmations in one place",
    fields = listOf(
        Field("list", "Bookings: hotel, city, check-in, check-out, confirmation no., total price, paid, cancel by", FieldType.MULTILINE,
            "Pearl Continental, Lahore, 2026-12-24, 2026-12-26, PC-88231, 42000, paid 10000, cancel by 2026-12-18\n" +
                "Shangrila Resort, Skardu, 2026-12-27, 2026-12-30, SR4471, 75000, paid 75000, lake-view room\n" +
                "Hotel One, Islamabad, 2026-12-30, 2027-01-01, H1-90412, 18000, cancel by 2026-12-28\n" +
                "Marriott, Karachi, 2026-11-02, 2026-11-04, MK-5520, 56000, paid 56000",
            help = "\"paid 10000\", \"cancel by 2026-12-18\" and other notes are optional, after the price."),
        Field("today", "Today", FieldType.DATE, Dates.today()),
        Field("warn", "Remind me of free cancellation ending within (days)", default = "3"),
        Field("currency", "Currency", FieldType.TEXT, "Rs"),
        Field("past", "Show past stays in the table", FieldType.CHECK, "false"),
    ),
) { v ->
    val list = parseBookings(v["list"])
    val today = Dates.parse(v["today"], "Today")
    val warn = Num.parseInt(v["warn"], "Reminder days", min = 0, max = 60)
    val cur = v["currency"].orEmpty().trim().ifEmpty { "Rs" }.take(5)
    fun money(x: Double) = "$cur ${Num.fmtSmart(Num.round(x, 2), 2)}"
    val now = list.filter { !today.isBefore(it.checkIn) && today.isBefore(it.checkOut) }
    val coming = list.filter { it.checkIn.isAfter(today) }.sortedWith(compareBy({ it.checkIn }, { it.line }))
    val upcomingOrNow = list.filter { it.checkOut.isAfter(today) }
    val clash = clashes(list)
    val cancelSoon = list.filter { b -> b.cancelBy != null && b.checkIn.isAfter(today) && !b.cancelBy.isBefore(today) && ChronoUnit.DAYS.between(today, b.cancelBy) <= warn }
        .sortedBy { it.cancelBy }
    val owed = upcomingOrNow.filter { it.balance > 0.005 }
    val next = coming.firstOrNull()
    val shown = (if (v["past"] == "true") list else upcomingOrNow).sortedWith(compareBy({ it.checkIn }, { it.line }))
    Output(
        items = listOf(
            "Next check-in" to (next?.let { "${it.hotel}, ${it.city} on ${it.checkIn} (${rel(ChronoUnit.DAYS.between(today, it.checkIn))}), ref ${it.ref}" } ?: "No upcoming stay"),
            "Staying now" to now.joinToString("; ") { "${it.hotel} until ${it.checkOut}, ref ${it.ref}" }.ifEmpty { "Not in a hotel today" },
            "Nights booked" to "${list.sumOf { it.nights }} in ${list.size} ${if (list.size == 1) "booking" else "bookings"} (${upcomingOrNow.sumOf { it.nights }} still ahead)",
            "Still to pay at hotels" to if (owed.isEmpty()) "Nothing" else money(owed.sumOf { it.balance }) + " (" + owed.joinToString(", ") { "${it.hotel} ${Num.fmtSmart(Num.round(it.balance, 2), 2)}" } + ")",
            "Total cost" to "${money(list.sumOf { it.price })}, paid ${money(list.sumOf { it.paid })}",
            "Free cancellation ends soon" to cancelSoon.joinToString("; ") { "${it.hotel} on ${it.cancelBy} (${rel(ChronoUnit.DAYS.between(today, it.cancelBy))})" }.ifEmpty { "None in the next ${days(warn.toLong())}" },
            "Double bookings" to clash.joinToString("; ") { (a, b) -> "${a.hotel} and ${b.hotel} overlap from ${b.checkIn}" }.ifEmpty { "None" },
            "Nights with no room" to gaps(upcomingOrNow).joinToString("; ").ifEmpty { "None" },
        ),
        columns = listOf("Hotel", "City", "Check-in", "Nights", "Ref", "Left to pay", "Notes"),
        rows = shown.map { listOf(it.hotel, it.city, it.checkIn.toString(), "${it.nights}", it.ref, Num.fmtSmart(Num.round(it.balance, 2), 2), it.notes.ifEmpty { "—" }) },
        note = "Check-out day is not a night. Copy the result to keep every confirmation number in one message.",
    )
}
