package com.smallapps.appointmentsbook

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail
import java.time.LocalDate

data class Booking(val date: LocalDate, val start: Int, val minutes: Int, val client: String, val service: String, val status: String) {
    val end get() = start + minutes
}

/** "14:30" -> minutes after midnight. */
fun clock(s: String, label: String): Int {
    val m = Regex("""^(\d{1,2})[:.](\d{2})$""").matchEntire(s.trim()) ?: fail("$label: write the time as HH:MM, like 14:30.")
    val h = m.groupValues[1].toInt(); val mi = m.groupValues[2].toInt()
    if (h > 23 || mi > 59) fail("$label: ${s.trim()} is not a real time.")
    return h * 60 + mi
}

fun hhmm(m: Int) = String.format(java.util.Locale.US, "%02d:%02d", m / 60, m % 60)

fun dur(m: Int) = when { m < 60 -> "$m min"; m % 60 == 0 -> "${m / 60} h"; else -> "${m / 60} h ${m % 60} min" }

/** Lines like "2026-12-16, 10:30, 60, Hina, Facial" and optionally done, cancelled or no-show at the end. */
fun parseBookings(text: String?): List<Booking> =
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.also { if (it.size > 3000) fail("Keep the book to 3,000 bookings or fewer; remove old ones.") }.mapIndexed { i, line ->
        val p = Rows.fields(line, 5..6)
        val n = i + 1
        if (p.size !in 5..6 || p[3].isEmpty()) fail("Line $n: write date, time, minutes, client, service, like \"2026-12-16, 10:30, 60, Hina, Facial\".")
        val status = p.getOrNull(5)?.lowercase()?.replace(" ", "-")?.ifEmpty { null }?.let { if (it == "canceled") "cancelled" else if (it == "noshow") "no-show" else it } ?: "booked"
        if (status !in setOf("booked", "done", "cancelled", "no-show")) fail("Line $n: at the end write only done, cancelled or no-show.")
        val start = clock(p[1], "Line $n")
        val minutes = Num.parseInt(p[2], "Minutes on line $n", min = 5, max = 720)
        if (start + minutes > 24 * 60) fail("Line $n: the booking runs past midnight.")
        Booking(Dates.parse(p[0], "the date on line $n"), start, minutes, p[3], p[4].ifEmpty { "—" }, status)
    }

/** Ranges [from, to) of minutes where [test] holds for the count of bookings at that minute. */
fun ranges(count: IntArray, from: Int, to: Int, test: (Int) -> Boolean): List<IntRange> {
    val out = mutableListOf<IntRange>(); var s = -1
    for (m in from..to) {
        val on = m < to && test(count[m])
        if (on && s < 0) s = m
        if (!on && s >= 0) { out += s until m; s = -1 }
    }
    return out
}

fun buildSpec() = AppSpec(
    title = "Appointments Book",
    tagline = "Bookings for salons and clinics",
    fields = listOf(
        Field("bookings", "Bookings: date, time, minutes, client, service", FieldType.MULTILINE,
            "2026-12-15, 14:00, 45, Aiman, Manicure, done\n2026-12-16, 10:00, 45, Sara, Haircut\n2026-12-16, 10:30, 60, Hina, Facial\n2026-12-16, 12:00, 90, Mehwish, Bridal trial\n" +
                "2026-12-16, 15:00, 30, Zoya, Threading, no-show\n2026-12-16, 16:00, 120, Rabia, Mehndi\n2026-12-17, 11:00, 60, Sana, Hair colour",
            help = "Times in 24-hour HH:MM. Add done, cancelled or no-show at the end of a line when you know."),
        Field("day", "Show the day", FieldType.DATE, Dates.today()),
        Field("hours", "Open hours (HH:MM-HH:MM)", FieldType.TEXT, "10:00-20:00"),
        Field("chairs", "Clients you can take at once (chairs or doctors)", default = "1"),
        Field("gap", "Show free gaps of at least (minutes)", default = "30"),
    ),
) { v ->
    val all = parseBookings(v["bookings"])
    val day = Dates.parse(v["day"], "the day")
    val h = v["hours"]?.trim().orEmpty().split("-", "–", " to ").map { it.trim() }
    if (h.size != 2) fail("Write open hours like 10:00-20:00.")
    val open = clock(h[0], "Open hours"); val close = clock(h[1], "Open hours")
    if (close <= open) fail("Open hours: the closing time must be after the opening time.")
    val chairs = Num.parseInt(v["chairs"], "Clients at once", min = 1, max = 50)
    val gap = Num.parseInt(v["gap"], "Free gap", min = 5, max = 600)
    val today = all.filter { it.date == day }.sortedWith(compareBy<Booking> { it.start }.thenBy { it.client.lowercase() })
    val live = today.filter { it.status != "cancelled" }
    val count = IntArray(24 * 60)
    live.forEach { b -> for (m in b.start until b.end) count[m]++ }
    val clashes = ranges(count, 0, 24 * 60) { it > chairs }
    val clashText = clashes.joinToString("; ") { r ->
        "${hhmm(r.first)}–${hhmm(r.last + 1)} (" + live.filter { it.start <= r.last && it.end > r.first }.joinToString(", ") { it.client } + ")"
    }
    val free = ranges(count, open, close) { it < chairs }.filter { it.last + 1 - it.first >= gap }
    val busy = (open until close).count { count[it] > 0 }
    val outside = live.filter { it.start < open || it.end > close }
    val later = all.filter { it.date.isAfter(day) && it.status != "cancelled" }.sortedWith(compareBy<Booking> { it.date }.thenBy { it.start })
    fun clashOf(b: Booking) = clashes.any { r -> b.start <= r.last && b.end > r.first }
    Output(
        items = listOf(
            "Bookings on ${Dates.long(day)}" to "${live.size}" + (today.size - live.size).let { if (it > 0) " ($it cancelled)" else "" },
            "Double bookings" to clashText.ifEmpty { "None" },
            "Busy time in open hours" to "${dur(busy)} of ${dur(close - open)}",
            "Free gaps of $gap+ min" to free.joinToString(", ") { "${hhmm(it.first)}–${hhmm(it.last + 1)}" }.ifEmpty { "None, the day is full" },
            "Outside open hours" to outside.joinToString(", ") { it.client }.ifEmpty { "None" },
            "No-shows in the book" to all.filter { it.status == "no-show" }.let { n -> if (n.isEmpty()) "None" else "${n.size}: " + n.joinToString(", ") { it.client } },
            "Next booking after this day" to (later.firstOrNull()?.let { "${it.date} ${hhmm(it.start)}, ${it.client} (${it.service}); ${later.size} in all" } ?: "None"),
        ),
        columns = listOf("Time", "Ends", "Client", "Service", "Status"),
        rows = today.map {
            listOf(hhmm(it.start), hhmm(it.end), it.client, it.service,
                when {
                    it.status != "booked" -> it.status.replaceFirstChar { c -> c.uppercase() }
                    clashOf(it) -> "Double booked"
                    it.start < open || it.end > close -> "Outside hours"
                    else -> "Booked"
                })
        },
        note = "A double booking is any time when more clients are booked than you can take at once. Cancelled bookings free their time. " +
            "Free gaps count only open hours. The app does not send reminders, so copy the day's list to WhatsApp if you message clients.",
    )
}
