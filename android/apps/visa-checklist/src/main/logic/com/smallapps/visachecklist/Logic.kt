package com.smallapps.visachecklist

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.DayOfWeek
import java.time.LocalDate
import java.time.temporal.ChronoUnit

val TYPES = listOf("Tourist / visit", "Family visit (invitation)", "Business", "Student", "Work / employment", "Umrah", "Schengen (Europe) short stay")

/** Documents most embassies ask a Pakistani applicant for, by visa type. Always confirm on the embassy's own checklist. */
fun documents(type: String): List<String> {
    val base = listOf(
        "Passport with at least 2 blank pages, valid long enough (see the passport check)",
        "Old passports, if you have any",
        "CNIC copy, front and back",
        "Recent photos in the embassy's size and background",
        "Completed and signed application form",
        "Visa fee payment receipt",
        "Polio vaccination certificate (needed to leave Pakistan)",
    )
    val money = listOf("Bank statement for the last 6 months, stamped by the bank", "Bank maintenance letter", "Income tax returns (FBR) for the last 2 years")
    val job = listOf("Employer letter with salary and approved leave, or business registration if self-employed", "Salary slips for the last 3 months")
    val trip = listOf("Return flight reservation", "Hotel booking for every night", "Travel plan (where you go each day)")
    val extra = when (type) {
        TYPES[0] -> money + job + trip + listOf("Travel insurance for the whole trip", "Proof of ties at home (property papers, family registration certificate)")
        TYPES[1] -> listOf("Invitation letter from your relative", "Copy of the host's passport and visa or residence permit", "Proof of relationship (FRC from NADRA, birth certificate or nikah nama)",
            "Host's address proof") + money + job + listOf("Return flight reservation", "Travel insurance for the whole trip")
        TYPES[2] -> listOf("Cover letter on your company letterhead", "Invitation letter from the foreign company", "Company registration (SECP or NTN certificate)",
            "Chamber of commerce membership certificate", "Company bank statement for the last 6 months") + money + listOf("Return flight reservation", "Hotel booking for every night")
        TYPES[3] -> listOf("Admission or offer letter (CAS, I-20 or equivalent)", "Proof of tuition fee payment", "Degrees and transcripts attested by HEC or IBCC",
            "English test result (IELTS, PTE or TOEFL)", "Proof of funds for the period the embassy asks", "Sponsor's affidavit and the sponsor's income proof",
            "Statement of purpose", "TB test certificate, if the country asks for it")
        TYPES[4] -> listOf("Signed job offer or employment contract", "Work permit or visa approval from the employer", "Degrees and experience letters, attested",
            "Police character certificate", "Medical fitness report (GAMCA for Gulf countries)", "Protector of Emigrants stamp (Bureau of Emigration)")
        TYPES[5] -> listOf("Umrah package booked through an approved operator or Nusuk", "Meningitis ACWY vaccination certificate (required by Saudi Arabia)",
            "Return flight booking", "Hotel bookings in Makkah and Madinah", "Birth certificate or FRC for children travelling with you")
        TYPES[6] -> listOf("Travel insurance valid in all Schengen countries with at least EUR 30,000 medical cover", "Day-by-day itinerary") + trip.take(2) + money + job +
            listOf("Cover letter explaining the trip")
        else -> fail("Pick a visa type.")
    }
    return base + extra
}

/** "1, 2, 4-6" -> {1, 2, 4, 5, 6}. */
fun parseTicks(text: String?, count: Int): Set<Int> {
    val out = sortedSetOf<Int>()
    text.orEmpty().replace(Regex("""\s*-\s*"""), "-").split(",", " ", ";").map { it.trim() }.filter { it.isNotEmpty() }.forEach { tok ->
        val r = Regex("""^(\d+)-(\d+)$""").matchEntire(tok)
        val from = Num.parseInt(r?.groupValues?.get(1) ?: tok, "Ready item \"$tok\"", min = 1, max = count)
        val to = Num.parseInt(r?.groupValues?.get(2) ?: tok, "Ready item \"$tok\"", min = 1, max = count)
        if (to < from) fail("Write the range $tok from small to large.")
        out.addAll(from..to)
    }
    return out
}

/** The last day to submit so that [workingDays] of processing (Monday to Friday) finish before [travel]. */
fun applyBy(travel: LocalDate, workingDays: Int): LocalDate {
    var d = travel.minusDays(1); var left = workingDays
    while (left > 0) {
        if (d.dayOfWeek != DayOfWeek.SATURDAY && d.dayOfWeek != DayOfWeek.SUNDAY) left--
        if (left > 0) d = d.minusDays(1)
    }
    return d
}

private fun days(n: Long) = if (n == 1L) "1 day" else "$n days"

fun buildSpec() = AppSpec(
    title = "Visa Checklist",
    tagline = "Documents per visa type",
    fields = listOf(
        Field("type", "Visa type", FieldType.SELECT, TYPES[0], options = TYPES),
        Field("travel", "Travel date", FieldType.DATE, "2027-03-15"),
        Field("back", "Return date", FieldType.DATE, "2027-03-29"),
        Field("expiry", "Passport expiry date", FieldType.DATE, "2027-08-10"),
        Field("months", "Passport must be valid for (months after return)", default = "6", help = "6 is common; Schengen asks 3 months after you leave. Check the embassy's rule."),
        Field("processing", "Embassy processing time (working days)", default = "15"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
        Field("extra", "Documents the embassy also asks for (one per line)", FieldType.MULTILINE, "", help = "Copy any extra items from the embassy's checklist."),
        Field("ready", "Ready item numbers", FieldType.TEXT, "", help = "Like 1-5, 8. Clear it to start again."),
    ),
) { v ->
    val type = v["type"].orEmpty()
    val travel = Dates.parse(v["travel"], "Travel date")
    val back = Dates.parse(v["back"], "Return date")
    val expiry = Dates.parse(v["expiry"], "Passport expiry date")
    val today = Dates.parse(v["today"], "Today")
    if (back.isBefore(travel)) fail("The return date is before the travel date.")
    if (ChronoUnit.DAYS.between(travel, back) > 3650) fail("A trip longer than 10 years? Check the return date.")
    if (ChronoUnit.DAYS.between(today, travel) > 3650) fail("The travel date is more than 10 years away. Check it.")
    val months = Num.parseInt(v["months"], "Months of passport validity", min = 0, max = 24)
    val processing = Num.parseInt(v["processing"], "Processing time", min = 0, max = 180)
    val extras = v["extra"].orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (extras.size > 50) fail("Add 50 extra documents or fewer.")
    val list = documents(type) + extras
    val ready = parseTicks(v["ready"], list.size)
    val missing = list.indices.filter { it + 1 !in ready }
    val needUntil = back.plusMonths(months.toLong())
    val passport = when {
        !expiry.isAfter(today) -> "Expired on $expiry: renew it before anything else"
        expiry.isBefore(needUntil) -> "Too short: valid to $expiry but must last until $needUntil. Renew it first"
        else -> "OK: valid to $expiry, needed until $needUntil"
    }
    val lastDay = applyBy(travel, processing)
    val toTravel = ChronoUnit.DAYS.between(today, travel)
    val toApply = ChronoUnit.DAYS.between(today, lastDay)
    Output(
        items = listOf(
            "Ready" to "${ready.size} of ${list.size}" + if (missing.isEmpty()) ", all set" else "",
            "Next to arrange" to (missing.firstOrNull()?.let { "${it + 1}. ${list[it]}" } ?: "Nothing: file your application"),
            "Passport check" to passport,
            "Apply by" to when {
                toTravel < 0 -> "The travel date has passed"
                toApply < 0 -> "$lastDay: already late by ${days(-toApply)} for $processing working days of processing. Ask about urgent service"
                else -> "$lastDay (in ${days(toApply)}), for $processing working days of processing before you fly"
            },
            "Trip" to "${days(ChronoUnit.DAYS.between(travel, back) + 1)}, " + when {
                toTravel < 0 -> "left ${days(-toTravel)} ago"
                toTravel == 0L -> "leaving today"
                else -> "leaving in ${days(toTravel)}"
            },
            "Bank statement should cover" to "${today.minusMonths(6)} to $today",
        ),
        columns = listOf("#", "Document", "Status"),
        rows = list.mapIndexed { i, d -> listOf("${i + 1}", d, if (i + 1 in ready) "Ready" else "To do") },
        note = "A common checklist, not the official one: every embassy publishes its own list and changes it. Check the embassy or its visa centre's website " +
            "before you apply, and keep originals plus a photocopy of each document.",
    )
}
