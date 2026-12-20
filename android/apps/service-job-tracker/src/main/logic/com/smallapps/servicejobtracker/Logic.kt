package com.smallapps.servicejobtracker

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

val STATUSES = listOf("received", "repairing", "waiting parts", "ready", "delivered", "cancelled")

data class Job(val customer: String, val item: String, val received: LocalDate, val promised: LocalDate, val charge: Double,
               val advance: Double, val status: String, val statusDate: LocalDate?) {
    val open get() = status != "delivered" && status != "cancelled"
    val balance get() = if (open && charge > 0) charge - advance else 0.0
}

/**
 * Lines like "Imran, Samsung A52 screen, 2026-12-10, 2026-12-12, 6500, 2000, ready 2026-12-12":
 * customer, item and fault, received, promised, charge (0 if not priced yet), advance, status (and for ready or delivered, the date it happened).
 */
fun parseJobs(text: String?, today: LocalDate): List<Job> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.fields(line, 7)
        val n = i + 1
        if (p.size != 7 || p[0].isEmpty()) fail("Job line $n: write customer, item and fault, received, promised, charge, advance, status, like \"Imran, A52 screen, 2026-12-10, 2026-12-12, 6500, 2000, repairing\".")
        val received = Dates.parse(p[2], "the received date on job line $n")
        val promised = Dates.parse(p[3], "the promised date on job line $n")
        if (received.isAfter(today)) fail("Job line $n: the received date is after today.")
        if (promised.isBefore(received)) fail("Job line $n: the promised date is before the item was received.")
        val charge = Num.parse(p[4], "Charge on job line $n", min = 0.0, max = 1e9)
        val advance = Num.parse(p[5], "Advance on job line $n", min = 0.0, max = 1e9)
        if (charge > 0 && advance > charge) fail("Job line $n: the advance is more than the charge.")
        val m = Regex("""^([a-z ]+?)\s*(\d{4}-\d{2}-\d{2})?$""").matchEntire(p[6].lowercase()) ?: fail("Job line $n: the status should be one of ${STATUSES.joinToString(", ")}.")
        val status = m.groupValues[1].trim().let { if (it == "waiting for parts" || it == "waiting") "waiting parts" else it }
        if (status !in STATUSES) fail("Job line $n: \"${m.groupValues[1].trim()}\" is not a status. Use ${STATUSES.joinToString(", ")}.")
        val sd = m.groupValues[2].takeIf { it.isNotEmpty() }?.let { Dates.parse(it, "the status date on job line $n") }
        if (sd != null && status != "ready" && status != "delivered") fail("Job line $n: only ready and delivered take a date.")
        if (sd != null && (sd.isBefore(received) || sd.isAfter(today))) fail("Job line $n: the $status date must be between the received date and today.")
        Job(p[0], p[1].ifEmpty { "Job $n" }, received, promised, charge, advance, status, sd)
    }
    if (out.isEmpty()) fail("Add at least one job.")
    return out
}

private fun d(n: Long) = "$n day" + if (n == 1L) "" else "s"

fun buildSpec() = AppSpec(
    title = "Service Job Tracker",
    tagline = "Repair jobs and status",
    fields = listOf(
        Field("jobs", "Jobs: customer, item and fault, received, promised, charge, advance, status", FieldType.MULTILINE,
            "Imran, Samsung A52 screen, 2026-12-10, 2026-12-12, 6500, 2000, ready\nSadia, HP laptop not charging, 2026-12-11, 2026-12-15, 4500, 0, repairing\n" +
                "Waqas, iPhone 11 battery, 2026-12-14, 2026-12-17, 8000, 3000, waiting parts\nNasir, LED TV 32 inch no display, 2026-12-01, 2026-12-05, 3500, 1000, ready 2026-12-04\n" +
                "Amna, Oppo charging port, 2026-12-08, 2026-12-09, 1500, 0, delivered 2026-12-09\nKhalid, Washing machine motor, 2026-12-15, 2026-12-20, 0, 0, received",
            help = "Status: received, repairing, waiting parts, ready, delivered or cancelled. Add the date after ready or delivered, like \"ready 2026-12-04\". Charge 0 = not priced yet."),
        Field("pickup", "Call the customer if ready and not collected for (days)", default = "7"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val jobs = parseJobs(v["jobs"], today)
    val pickup = Num.parseInt(v["pickup"], "Days before calling", min = 1, max = 365)
    val open = jobs.filter { it.open }
    val working = open.filter { it.status != "ready" }
    val late = working.filter { it.promised.isBefore(today) }.sortedBy { it.promised }
    val ready = open.filter { it.status == "ready" }
    fun readySince(j: Job) = j.statusDate ?: minOf(j.promised, today)
    val uncollected = ready.filter { ChronoUnit.DAYS.between(readySince(it), today) >= pickup }.sortedBy { readySince(it) }
    val delivered = jobs.filter { it.status == "delivered" && it.statusDate != null }
    fun status(j: Job): String = when (j.status) {
        "ready" -> "Ready, waiting ${d(ChronoUnit.DAYS.between(readySince(j), today))}"
        "delivered" -> "Delivered" + (j.statusDate?.let { " $it" } ?: "")
        "cancelled" -> "Cancelled"
        else -> j.status.replaceFirstChar { it.uppercase() } + ChronoUnit.DAYS.between(j.promised, today).let { l ->
            if (l > 0) ", ${d(l)} late" else if (l == 0L) ", due today" else ""
        }
    }
    Output(
        items = listOf(
            "Open jobs" to "${open.size}",
            "Ready for pickup" to if (ready.isEmpty()) "None" else "${ready.size} (${ready.joinToString(", ") { it.customer }}), collect ${Num.fmt(ready.sumOf { it.balance }, 0)}",
            "Late on the promised date" to late.joinToString(", ") { "${it.customer} (${d(ChronoUnit.DAYS.between(it.promised, today))})" }.ifEmpty { "None" },
            "Ready but not collected for $pickup+ days" to uncollected.joinToString(", ") { "${it.customer} (${d(ChronoUnit.DAYS.between(readySince(it), today))})" }.ifEmpty { "None" },
            "Still to collect on open jobs" to Num.fmt(open.sumOf { it.balance }, 0),
            "Advance held on open jobs" to Num.fmt(open.sumOf { it.advance }, 0),
            "Not priced yet" to open.filter { it.charge == 0.0 }.joinToString(", ") { it.customer }.ifEmpty { "None" },
            "Average days to deliver" to if (delivered.isEmpty()) "No dated deliveries yet" else
                Num.fmtSmart(Num.round(delivered.sumOf { ChronoUnit.DAYS.between(it.received, it.statusDate).toDouble() } / delivered.size, 1)) + " (from ${delivered.size} job" + (if (delivered.size == 1) ")" else "s)"),
        ),
        columns = listOf("Customer", "Item", "Status", "Promised", "Days in shop", "Balance"),
        rows = (open.sortedBy { it.promised } + jobs.filter { !it.open }.sortedBy { it.received }).map {
            val inShop = ChronoUnit.DAYS.between(it.received, if (it.status == "delivered" && it.statusDate != null) it.statusDate else today)
            listOf(it.customer, it.item, status(it), it.promised.toString(), if (it.status == "cancelled") "—" else "$inShop",
                if (!it.open) "—" else if (it.charge == 0.0) "Not priced" else Num.fmt(it.balance, 0))
        },
        note = "A delivered job counts as fully paid. If a ready job has no date, the promised date is used for how long it has been waiting.",
    )
}
