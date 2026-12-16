package com.smallapps.vaccinationcard

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.temporal.ChronoUnit

/** One dose of Pakistan's routine (EPI) schedule, due [days] or [months] after birth. */
data class EpiDose(val name: String, val days: Int = 0, val months: Int = 0, val keys: List<String>) {
    fun due(birth: LocalDate): LocalDate = birth.plusDays(days.toLong()).plusMonths(months.toLong())
}

private fun round(n: Int, days: Int) = listOf(
    EpiDose("OPV-$n", days, keys = listOf("opv$n", "polio$n")),
    EpiDose("Pentavalent-$n", days, keys = listOf("pentavalent$n", "penta$n")),
    EpiDose("PCV-$n", days, keys = listOf("pcv$n", "pcv10$n", "pneumococcal$n")),
)

/** Pakistan EPI: birth, 6, 10 and 14 weeks, 9 and 15 months. */
val EPI: List<EpiDose> = listOf(
    EpiDose("BCG", keys = listOf("bcg")),
    EpiDose("OPV-0", keys = listOf("opv0", "polio0")),
    EpiDose("Hep B (birth)", keys = listOf("hepb", "hepb0", "hepatitisb", "hepatitisb0", "hepbbirth")),
) + round(1, 42) + EpiDose("Rota-1", 42, keys = listOf("rota1", "rotavirus1")) +
    round(2, 70) + EpiDose("Rota-2", 70, keys = listOf("rota2", "rotavirus2")) +
    round(3, 98) + EpiDose("IPV-1", 98, keys = listOf("ipv1")) +
    listOf(
        EpiDose("MR-1", months = 9, keys = listOf("mr1", "measles1", "measlesrubella1")),
        EpiDose("TCV", months = 9, keys = listOf("tcv", "typhoid", "typhoidconjugate")),
        EpiDose("IPV-2", months = 9, keys = listOf("ipv2")),
        EpiDose("MR-2", months = 15, keys = listOf("mr2", "measles2", "measlesrubella2")),
    )

/** "Penta-I", "penta 1" and "Pentavalent-1" all become comparable keys. */
fun keyOf(name: String): String {
    val k = name.lowercase().replace(Regex("[^a-z0-9]"), "")
    val m = Regex("""^(.*?[a-z])(iii|ii|i)$""").matchEntire(k) ?: return k
    val base = m.groupValues[1]
    return if (EPI.any { e -> e.keys.any { it.startsWith(base) && it.length > base.length && it.last().isDigit() } }) base + m.groupValues[2].length else k
}

fun epiFor(vaccine: String): EpiDose? = keyOf(vaccine).let { k -> EPI.firstOrNull { k in it.keys } }

data class Person(val name: String, val birth: LocalDate?)
data class Given(val person: String, val vaccine: String, val date: LocalDate, val next: LocalDate?, val line: Int)

fun parsePeople(text: String?): List<Person> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        if (p.size > 2 || p[0].isEmpty()) fail("Family line ${i + 1}: write name, birth date (birth date is needed for children), like \"Ali, 2026-05-01\".")
        Person(p[0], p.getOrNull(1)?.takeIf { it.isNotEmpty() }?.let { Dates.parse(it, "the birth date on family line ${i + 1}") })
    }
    if (out.isEmpty()) fail("Add at least one family member.")
    val dup = out.groupBy { it.name.lowercase() }.filter { it.value.size > 1 }.keys.firstOrNull()
    if (dup != null) fail("${out.first { it.name.lowercase() == dup }.name} is in the family list twice.")
    return out
}

/** "every 10 years", "1 year", "6 months" or a date. */
fun nextFrom(given: LocalDate, s: String, label: String): LocalDate {
    if (Regex("""^\d{4}-.*""").matches(s)) return Dates.parse(s, label).also { if (!it.isAfter(given)) fail("$label: the next dose date must be after the date given.") }
    val m = Regex("""^(?:every\s+|next\s+in\s+)?(\d{1,3})\s*(months?|years?)$""", RegexOption.IGNORE_CASE).matchEntire(s.trim())
        ?: fail("$label: the last part should be a next date (YYYY-MM-DD) or \"every 10 years\" or \"every 6 months\".")
    val n = m.groupValues[1].toLong()
    if (n < 1 || (m.groupValues[2].startsWith("y", true) && n > 50) || n > 600) fail("$label: that interval is not realistic.")
    return if (m.groupValues[2].startsWith("y", true)) given.plusYears(n) else given.plusMonths(n)
}

fun parseDoses(text: String?, people: List<Person>, today: LocalDate): List<Given> =
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        val label = "Vaccine line ${i + 1}"
        if (p.size !in 3..4 || p[1].isEmpty()) fail("$label: write person, vaccine, date given (and optionally the next date or \"every 10 years\").")
        val who = people.firstOrNull { it.name.equals(p[0], true) } ?: fail("$label: ${p[0].ifEmpty { "the person" }} is not in the family list.")
        val date = Dates.parse(p[2], "the date on vaccine line ${i + 1}")
        if (date.isAfter(today)) fail("$label: the date given is after today.")
        if (who.birth != null && date.isBefore(who.birth)) fail("$label: the date given is before ${who.name} was born.")
        Given(who.name, p[1], date, p.getOrNull(3)?.takeIf { it.isNotEmpty() }?.let { nextFrom(date, it, label) }, i)
    }

private fun days(n: Long) = "$n day" + if (n == 1L) "" else "s"
private fun status(due: LocalDate, today: LocalDate): String = ChronoUnit.DAYS.between(today, due).let { d ->
    when { d < 0 -> "Overdue by ${days(-d)}"; d == 0L -> "Due today"; else -> "Due in ${days(d)}" }
}

data class Due(val person: String, val vaccine: String, val date: LocalDate)

fun buildSpec() = AppSpec(
    title = "Vaccination Card",
    tagline = "Family vaccine records",
    fields = listOf(
        Field("people", "Family: name, birth date", FieldType.MULTILINE, "Ali, 2026-05-01\nAbbu\nAmmi", help = "A birth date is needed for children; adults can be listed by name only."),
        Field("doses", "Vaccines given: person, vaccine, date, next", FieldType.MULTILINE,
            "Ali, BCG, 2026-05-02\nAli, OPV-0, 2026-05-02\nAli, Hep B, 2026-05-02\n" +
                "Ali, OPV-1, 2026-06-13\nAli, Penta-1, 2026-06-13\nAli, PCV-1, 2026-06-13\nAli, Rota-1, 2026-06-13\n" +
                "Ali, OPV-2, 2026-07-12\nAli, Penta-2, 2026-07-12\nAli, PCV-2, 2026-07-12\nAli, Rota-2, 2026-07-12\n" +
                "Ali, OPV-3, 2026-08-09\nAli, Penta-3, 2026-08-09\nAli, PCV-3, 2026-08-09\n" +
                "Abbu, Tetanus (Td), 2017-03-01, every 10 years\nAmmi, Flu, 2025-10-20, every 1 year",
            help = "Write EPI names as on the card, like Penta-1, PCV-2, OPV-3, IPV-1, MR-1, TCV."),
        Field("epi", "Check children under 5 against Pakistan's EPI schedule", FieldType.CHECK, "true"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val people = parsePeople(v["people"])
    people.firstOrNull { it.birth?.isAfter(today) == true }?.let { fail("${it.name}'s birth date is after today.") }
    val doses = parseDoses(v["doses"], people, today)
    val pending = mutableListOf<Due>()
    // Only the latest dose of each vaccine for a person sets the next date.
    doses.groupBy { it.person to keyOf(it.vaccine) }.values.mapNotNull { g -> g.maxBy { it.date }.let { d -> d.next?.let { Due(d.person, d.vaccine, it) } } }.forEach { pending += it }
    val kids = if (v["epi"] == "false") emptyList() else people.filter { it.birth != null && it.birth.plusYears(5).isAfter(today) }
    val epiItems = kids.map { k ->
        val have = doses.filter { it.person == k.name }.mapNotNull { epiFor(it.vaccine) }.toSet()
        val missing = EPI.filter { it !in have }
        missing.forEach { pending += Due(k.name, it.name, it.due(k.birth!!)) }
        "${k.name}'s EPI doses" to "${EPI.size - missing.size} of ${EPI.size} given" +
            missing.count { it.due(k.birth!!).isBefore(today) }.let { if (it > 0) "; $it overdue" else "" }
    }
    val sorted = pending.sortedWith(compareBy<Due> { it.date }.thenBy { it.person })
    val late = sorted.filter { it.date.isBefore(today) }
    val soon = sorted.filter { ChronoUnit.DAYS.between(today, it.date) in 0..60 }
    fun group(l: List<Due>, withDate: Boolean) = l.groupBy { it.person to it.date }.entries.joinToString("; ") { (k, g) ->
        "${k.first}: ${g.joinToString(", ") { it.vaccine }}" + if (withDate) " (${k.second})" else " (${days(ChronoUnit.DAYS.between(k.second, today))})"
    }
    val next = sorted.firstOrNull { !it.date.isBefore(today) }
    Output(
        items = listOf(
            "Overdue" to if (late.isEmpty()) "Nothing" else group(late, false),
            "Due in the next 60 days" to if (soon.isEmpty()) "Nothing" else group(soon, true),
            "Next due" to (next?.let { n -> "${n.person}: ${sorted.filter { it.person == n.person && it.date == n.date }.joinToString(", ") { it.vaccine }} on ${Dates.long(n.date)}" } ?: "Nothing scheduled"),
            "Doses recorded" to "${doses.size} for ${doses.map { it.person }.distinct().size} of ${people.size} people",
        ) + epiItems,
        columns = listOf("Person", "Vaccine", "Date", "Status"),
        rows = sorted.map { listOf(it.person, it.vaccine, it.date.toString(), status(it.date, today)) } +
            doses.sortedWith(compareBy<Given> { it.person }.thenBy { it.date }).map { listOf(it.person, it.vaccine, it.date.toString(), "Given") },
        note = "EPI dates follow Pakistan's routine schedule (birth; 6, 10 and 14 weeks; 9 and 15 months) and are free at government centres. " +
            "Schedules change, so the child's EPI card and your doctor come first. Late doses can still be given: do not restart, just catch up. " +
            "The app lists what is due; it does not send alarms.",
    )
}
