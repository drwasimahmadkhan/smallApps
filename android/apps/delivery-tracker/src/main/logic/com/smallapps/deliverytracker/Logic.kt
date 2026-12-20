package com.smallapps.deliverytracker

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

data class Parcel(val date: LocalDate, val ref: String, val customer: String, val city: String, val cod: Double, val status: String, val remitted: Boolean)

val STATUSES = listOf("booked", "transit", "delivered", "returned")

/** Lines like "2026-12-05, TCS-1002, Faraz, Karachi, 2800, delivered" and ", remitted" once the courier pays the COD. */
fun parseParcels(text: String?, today: LocalDate): List<Parcel> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.fields(line, 6..7)
        if (p.size !in 6..7 || p[1].isEmpty()) fail("Line ${i + 1}: write date, tracking no., customer, city, COD, status, like \"2026-12-05, TCS-1002, Faraz, Karachi, 2800, transit\".")
        val d = Dates.parse(p[0], "the booking date on line ${i + 1}")
        if (d.isAfter(today)) fail("Line ${i + 1}: the booking date is after today.")
        val st = p[5].lowercase().let { if (it == "in transit") "transit" else it }
        if (st !in STATUSES) fail("Line ${i + 1}: status must be booked, transit, delivered or returned.")
        val rem = p.getOrNull(6)?.lowercase()
        if (rem != null && rem != "remitted") fail("Line ${i + 1}: the last word can only be \"remitted\".")
        if (rem != null && st != "delivered") fail("Line ${i + 1}: only a delivered parcel can be remitted.")
        Parcel(d, p[1], p[2].ifEmpty { "—" }, p[3].ifEmpty { "—" }, Num.parse(p[4], "COD on line ${i + 1}", min = 0.0, max = 1e8), st, rem != null)
    }
    if (out.isEmpty()) fail("Add at least one parcel.")
    out.groupBy { it.ref.lowercase() }.values.firstOrNull { it.size > 1 }?.let { fail("Tracking number ${it[0].ref} is written twice.") }
    return out
}

fun buildSpec() = AppSpec(
    title = "Delivery Tracker",
    tagline = "Deliveries and status",
    fields = listOf(
        Field("parcels", "Parcels: date, tracking no., customer, city, COD, status", FieldType.MULTILINE,
            "2026-12-02, TCS-1001, Saima, Lahore, 3500, delivered, remitted\n2026-12-05, TCS-1002, Faraz, Karachi, 2800, delivered\n2026-12-07, LEO-2001, Nida, Multan, 4200, returned\n" +
                "2026-12-09, LEO-2002, Haris, Quetta, 5100, transit\n2026-12-12, TCS-1003, Zara, Islamabad, 2600, delivered\n2026-12-14, TCS-1004, Omer, Peshawar, 3900, transit\n2026-12-16, LEO-2003, Rabia, Lahore, 1800, booked",
            help = "Status: booked, transit, delivered or returned. Add \"remitted\" when the courier has paid you the COD. Use 0 COD for prepaid."),
        Field("fee", "Courier charge per parcel", default = "250"),
        Field("returnFee", "Extra charge per returned parcel", default = "150"),
        Field("late", "Late after (days on the way)", default = "5"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val list = parseParcels(v["parcels"], today)
    val fee = Num.parse(v["fee"], "Courier charge", min = 0.0, max = 1e6)
    val rfee = Num.parse(v["returnFee"], "Return charge", min = 0.0, max = 1e6)
    val late = Num.parseInt(v["late"], "Late after", min = 1, max = 90)
    fun age(p: Parcel) = ChronoUnit.DAYS.between(p.date, today)
    val moving = list.filter { it.status == "booked" || it.status == "transit" }
    val lateOnes = moving.filter { age(it) > late }
    val delivered = list.filter { it.status == "delivered" }; val returned = list.filter { it.status == "returned" }
    val done = delivered.size + returned.size
    Output(
        items = listOf(
            "COD the courier owes you" to Num.fmt(delivered.filter { !it.remitted }.sumOf { it.cod }, 0),
            "COD still on the way" to Num.fmt(moving.sumOf { it.cod }, 0),
            "Parcels on the way" to "${moving.size}",
            "Late (over $late days)" to lateOnes.joinToString(", ") { "${it.ref} (${age(it)} days)" }.ifEmpty { "None" },
            "Delivery success" to if (done == 0) "—" else "${Num.pct(delivered.size * 100.0 / done, 0)} (${delivered.size} delivered, ${returned.size} returned)",
            "Lost on returns" to Num.fmt(returned.size * (fee + rfee), 0),
            "Courier charges so far" to Num.fmt(list.size * fee + returned.size * rfee, 0),
            "COD already received" to Num.fmt(delivered.filter { it.remitted }.sumOf { it.cod }, 0)),
        columns = listOf("Tracking", "Customer", "City", "COD", "Status"),
        rows = list.sortedBy { it.date }.map { p ->
            val a = age(p)
            listOf(p.ref, p.customer, p.city, Num.fmt(p.cod, 0), when (p.status) {
                "delivered" -> if (p.remitted) "Delivered, COD paid" else if (p.cod > 0) "Delivered, COD due" else "Delivered"
                "returned" -> "Returned"
                else -> (if (p.status == "booked") "Booked" else "In transit") + (if (a == 0L) ", today" else ", $a day${if (a == 1L) "" else "s"}") + (if (a > late) ", late" else "")
            })
        },
        note = "Returned parcels still cost the courier charge plus the return charge. Call customers before booking to cut returns.",
    )
}
