package com.smallapps.tenantmanager

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.YearMonth
import java.time.temporal.ChronoUnit

data class Tenant(val unit: String, val name: String, val rent: Double, val deposit: Double, val movedIn: LocalDate, val ends: LocalDate?)

/** Lines like "Flat 1, Asif Khan, 35000, 70000, 2026-06-01, 2027-05-31" (the agreement end is optional). */
fun parseTenants(text: String?): List<Tenant> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.fields(line, 5..6)
        if (p.size !in 5..6 || p[1].isEmpty())
            fail("Tenant line ${i + 1}: write unit, tenant, rent, deposit, moved in (and agreement end), like \"Flat 1, Asif, 35000, 70000, 2026-06-01, 2027-05-31\".")
        val moved = Dates.parse(p[4], "the move-in date on tenant line ${i + 1}")
        val ends = p.getOrNull(5)?.takeIf { it.isNotEmpty() }?.let { Dates.parse(it, "the agreement end on tenant line ${i + 1}") }
        if (ends != null && ends.isBefore(moved)) fail("Tenant line ${i + 1}: the agreement ends before the tenant moved in.")
        Tenant(p[0].ifEmpty { "Unit ${i + 1}" }, p[1], Num.parse(p[2], "Rent on tenant line ${i + 1}", positive = true, max = 1e9),
            Num.parse(p[3], "Deposit on tenant line ${i + 1}", min = 0.0, max = 1e10), moved, ends)
    }
    if (out.isEmpty()) fail("Add at least one tenant.")
    out.groupBy { it.name.lowercase() }.values.firstOrNull { it.size > 1 }?.let { fail("${it[0].name} is listed twice. Give each tenant a different name.") }
    return out
}

/** Rent for the move-in month is due on the move-in day; after that on the due day of each month, up to today. */
fun monthsDue(t: Tenant, dueDay: Int, today: LocalDate): Int {
    if (t.movedIn.isAfter(today)) return 0
    val last = t.ends?.let { if (it.isBefore(today)) it else today } ?: today
    var n = 1
    var m = YearMonth.from(t.movedIn).plusMonths(1)
    while (!m.atDay(dueDay).isAfter(last) && n < 1200) { n++; m = m.plusMonths(1) }
    return n
}

fun buildSpec() = AppSpec(
    title = "Tenant Manager",
    tagline = "Tenants and rent",
    fields = listOf(
        Field("tenants", "Tenants: unit, name, rent, deposit, moved in, agreement ends", FieldType.MULTILINE,
            "Flat 1, Asif Khan, 35000, 70000, 2026-06-01, 2027-05-31\nFlat 2, Nadia, 28000, 56000, 2026-09-10, 2027-01-31\nShop, Bilal Traders, 50000, 150000, 2025-12-01, 2026-11-30"),
        Field("payments", "Rent received: date, tenant, amount", FieldType.MULTILINE,
            "2026-06-01, Asif Khan, 105000\n2026-09-05, Asif Khan, 70000\n2026-11-06, Asif Khan, 35000\n2026-09-10, Nadia, 28000\n2026-10-05, Nadia, 28000\n2026-11-04, Nadia, 28000\n2026-12-03, Nadia, 28000\n2026-06-30, Bilal Traders, 300000\n2026-12-10, Bilal Traders, 300000"),
        Field("dueDay", "Rent due on day of month", default = "5"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val tenants = parseTenants(v["tenants"])
    val dueDay = Num.parseInt(v["dueDay"], "Due day", min = 1, max = 28)
    val today = Dates.parse(v["today"], "Today")
    tenants.firstOrNull { ChronoUnit.YEARS.between(it.movedIn, today) >= 50 }?.let { fail("${it.name} moved in more than 50 years ago. Check the date.") }
    val paid = HashMap<String, Double>(); var thisMonth = 0.0
    v["payments"].orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.forEachIndexed { i, line ->
        val p = Rows.fields(line, 3)
        if (p.size != 3) fail("Payment line ${i + 1}: write date, tenant, amount, like \"2026-12-05, Asif, 35000\".")
        val d = Dates.parse(p[0], "the date on payment line ${i + 1}")
        val t = tenants.firstOrNull { it.name.equals(p[1], true) } ?: fail("Payment line ${i + 1}: \"${p[1]}\" is not in your tenant list.")
        val n = Num.parse(p[2], "Amount on payment line ${i + 1}", positive = true, max = 1e10)
        paid[t.name] = (paid[t.name] ?: 0.0) + n
        if (YearMonth.from(d) == YearMonth.from(today)) thisMonth += n
    }
    val bal = tenants.associate { t -> t.name to monthsDue(t, dueDay, today) * t.rent - (paid[t.name] ?: 0.0) }
    val ending = tenants.mapNotNull { t ->
        t.ends?.let { ChronoUnit.DAYS.between(today, it) }?.takeIf { it <= 60 }?.let { d -> "${t.name} (" + (if (d < 0) "expired" else "$d days") + ")" }
    }
    Output(
        items = listOf(
            "Rent to collect" to Num.fmt(bal.values.sumOf { maxOf(0.0, it) }, 0),
            "Tenants behind" to "${bal.values.count { it > 0.5 }} of ${tenants.size}",
            "Received this month" to Num.fmt(thisMonth, 0),
            "Monthly rent of all units" to Num.fmt(tenants.sumOf { it.rent }, 0),
            "Advance held" to Num.fmt(bal.values.sumOf { maxOf(0.0, -it) }, 0),
            "Security deposits held" to Num.fmt(tenants.sumOf { it.deposit }, 0),
            "Agreements ending in 60 days" to ending.joinToString(", ").ifEmpty { "None" }),
        columns = listOf("Unit", "Tenant", "Rent", "Months due", "Paid", "Balance", "Agreement"),
        rows = tenants.map { t ->
            val b = bal[t.name]!!
            val agr = t.ends?.let { ChronoUnit.DAYS.between(today, it) }?.let { d -> if (d < 0) "Expired ${-d} days ago, renew it" else if (d <= 60) "Ends in $d days" else "Till ${t.ends}" } ?: "No end date"
            listOf(t.unit, t.name, Num.fmt(t.rent, 0), "${monthsDue(t, dueDay, today)}", Num.fmt(paid[t.name] ?: 0.0, 0),
                if (b > 0.5) "${Num.fmt(b, 0)} due" else if (b < -0.5) "${Num.fmt(-b, 0)} advance" else "Clear", agr)
        },
        note = "Rent for the move-in month is due on the move-in day, then on the due day of every month. After an agreement ends, no more rent is counted, so renew it here when you extend.",
    )
}
