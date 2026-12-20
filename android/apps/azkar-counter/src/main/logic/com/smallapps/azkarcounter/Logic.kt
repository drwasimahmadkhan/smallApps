package com.smallapps.azkarcounter

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail
import java.time.LocalDate

enum class AzkarSet(val label: String) { MORNING("Morning"), EVENING("Evening") }

/** One dhikr: a short name, its words in transliteration (the opening words for long ones), and how many times. */
data class Dhikr(val name: String, val words: String, val times: Int, val morning: Boolean = true, val evening: Boolean = true)

/**
 * The adhkar of the morning and the evening with the counts given in Hisn al-Muslim (Fortress of the
 * Muslim, compiled by Sa'id ibn Wahf al-Qahtani), section "Remembrance said in the morning and evening".
 * Only well-known adhkar whose counts are clear there are listed; long ones show their opening words,
 * to be recited in full from the book.
 */
val ALL = listOf(
    Dhikr("Ayat al-Kursi (Al-Baqarah 2:255)", "Allahu la ilaha illa huwal-hayyul-qayyum … (recite the whole verse)", 1),
    Dhikr("Surah Al-Ikhlas (112)", "Qul huwallahu ahad … (the whole surah)", 3),
    Dhikr("Surah Al-Falaq (113)", "Qul a'udhu bi rabbil-falaq … (the whole surah)", 3),
    Dhikr("Surah An-Nas (114)", "Qul a'udhu bi rabbin-nas … (the whole surah)", 3),
    Dhikr("Sayyid al-Istighfar", "Allahumma anta rabbi, la ilaha illa ant, khalaqtani wa ana 'abduk … (recite in full)", 1),
    Dhikr("Protection by His name", "Bismillahil-ladhi la yadurru ma'as-mihi shay'un fil-ardi wa la fis-sama'i, wa huwas-sami'ul-'alim", 3),
    Dhikr("Contentment", "Raditu billahi rabban, wa bil-islami dinan, wa bi-Muhammadin (sallallahu 'alayhi wa sallam) nabiyya", 3),
    Dhikr("Reliance on Allah", "Hasbiyallahu la ilaha illa huwa, 'alayhi tawakkaltu, wa huwa rabbul-'arshil-'azim", 7),
    Dhikr("Praise as many as His creation", "Subhanallahi wa bihamdihi, 'adada khalqihi, wa rida nafsihi, wa zinata 'arshihi, wa midada kalimatihi", 3, evening = false),
    Dhikr("Refuge in His perfect words", "A'udhu bi-kalimatillahit-tammati min sharri ma khalaq", 3, morning = false),
    Dhikr("Tahlil", "La ilaha illallahu wahdahu la sharika lah, lahul-mulku wa lahul-hamdu, wa huwa 'ala kulli shay'in qadir", 10),
    Dhikr("Tasbih", "Subhanallahi wa bihamdihi", 100),
    Dhikr("Salawat on the Prophet", "Allahumma salli wa sallim 'ala nabiyyina Muhammad", 10),
)

fun azkar(set: AzkarSet): List<Dhikr> = ALL.filter { if (set == AzkarSet.MORNING) it.morning else it.evening }

/** The set to open with at a given hour (0-23): morning before noon, evening from noon. */
fun defaultSet(hour: Int): AzkarSet = if (hour in 0..11) AzkarSet.MORNING else AzkarSet.EVENING

/** Where the reader is: the dhikr [index] in the list and how many times it has been said ([index] = size when the set is done). */
data class Place(val index: Int, val count: Int)

/** One tap: count once; after the last repetition of a dhikr, move to the next one. */
fun advance(p: Place, list: List<Dhikr>): Place {
    if (p.index >= list.size) return p
    val c = p.count + 1
    return if (c >= list[p.index].times) Place(p.index + 1, 0) else Place(p.index, c)
}

/** Undo one tap, going back into the previous dhikr when this one has no count yet. */
fun undo(p: Place, list: List<Dhikr>): Place = when {
    p.count > 0 -> Place(p.index, p.count - 1)
    p.index > 0 -> Place(p.index - 1, list[p.index - 1].times - 1)
    else -> p
}

/** Recitations still to go in the set from [p]. */
fun left(p: Place, list: List<Dhikr>): Int =
    list.drop(p.index).sumOf { it.times } - if (p.index < list.size) p.count else 0

/** Lines like "2026-12-16, both" (or morning / evening): which sets were done on which day. */
fun parseDone(text: String?, today: LocalDate): Map<LocalDate, Set<AzkarSet>> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.size > 3000) fail("Keep the log to 3,000 lines or fewer.")
    val out = HashMap<LocalDate, MutableSet<AzkarSet>>()
    lines.forEachIndexed { i, line ->
        val p = Rows.fields(line, 2)
        if (p.size != 2) fail("Log line ${i + 1}: write a date and morning, evening or both, like \"2026-12-16, both\".")
        val d = Dates.parse(p[0], "the date on log line ${i + 1}")
        if (d.isAfter(today)) fail("Log line ${i + 1}: the date is after today.")
        val sets = when (p[1].lowercase()) {
            "morning", "m" -> listOf(AzkarSet.MORNING)
            "evening", "e" -> listOf(AzkarSet.EVENING)
            "both", "b" -> AzkarSet.values().toList()
            else -> fail("Log line ${i + 1}: write morning, evening or both after the date.")
        }
        out.getOrPut(d) { HashSet() }.addAll(sets)
    }
    return out
}

/** Days in a row up to today that pass [ok]; when today does not pass yet, the run up to yesterday still counts. */
fun streak(today: LocalDate, ok: (LocalDate) -> Boolean): Int {
    var d = if (ok(today)) today else today.minusDays(1)
    var n = 0
    while (ok(d) && n < 100_000) { n++; d = d.minusDays(1) }
    return n
}

private fun days(n: Int) = if (n == 1) "1 day" else "$n days"

/** [recorded] gives the sets finished with the counter on the screen, as log lines; empty in tests unless passed. */
fun buildSpec(recorded: () -> String = { "" }) = AppSpec(
    title = "Azkar Counter",
    tagline = "Morning and evening adhkar",
    fields = listOf(
        Field("set", "Show the list for", FieldType.SELECT, AzkarSet.MORNING.label, AzkarSet.values().map { it.label }),
        Field("log", "Days done before: date, morning / evening / both", FieldType.MULTILINE,
            "2026-12-12, both\n2026-12-13, both\n2026-12-14, morning\n2026-12-15, both\n2026-12-16, both",
            help = "Sets you finish with the counter above are added by themselves. Type here what you read from a book."),
        Field("goal", "Goal: days in a row with both", default = "7"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val set = AzkarSet.values().firstOrNull { it.label == v["set"] } ?: AzkarSet.MORNING
    val today = Dates.parse(v["today"], "today")
    val goal = Num.parseInt(v["goal"], "Goal", min = 1, max = 365)
    val done = parseDone(listOf(v["log"].orEmpty(), recorded()).joinToString("\n"), today)
    fun has(d: LocalDate, s: AzkarSet) = done[d]?.contains(s) == true
    val both = streak(today) { d -> has(d, AzkarSet.MORNING) && has(d, AzkarSet.EVENING) }
    val m = streak(today) { has(it, AzkarSet.MORNING) }
    val e = streak(today) { has(it, AzkarSet.EVENING) }
    val week = (6 downTo 0).map { today.minusDays(it.toLong()) }
    val list = azkar(set)
    fun state(s: AzkarSet) = if (has(today, s)) "Done today" else "Not yet today"
    Output(
        items = listOf(
            "Today" to "Morning: ${state(AzkarSet.MORNING)} · Evening: ${state(AzkarSet.EVENING)}",
            "Both, days in a row" to days(both) + (if (both >= goal) " (goal of $goal met)" else " of $goal") +
                if (both > 0 && !(has(today, AzkarSet.MORNING) && has(today, AzkarSet.EVENING))) ", finish today to keep it going" else "",
            "Morning / evening streaks" to "${days(m)} / ${days(e)}",
            "Last 7 days" to "Morning ${week.count { has(it, AzkarSet.MORNING) }} of 7, evening ${week.count { has(it, AzkarSet.EVENING) }} of 7",
            "${set.label} list" to "${list.size} adhkar, ${list.sumOf { it.times }} recitations",
        ),
        text = list.mapIndexed { i, d -> "${i + 1}. ${d.name} × ${d.times}\n   ${d.words}" }.joinToString("\n"),
        columns = listOf("Day", "Morning", "Evening"),
        rows = week.reversed().map { d ->
            listOf(if (d == today) "Today" else "${d.dayOfWeek.name.take(3).lowercase().replaceFirstChar { it.uppercase() }} ${d.dayOfMonth}",
                if (has(d, AzkarSet.MORNING)) "✓" else "–", if (has(d, AzkarSet.EVENING)) "✓" else "–")
        },
        note = "A selection of the well-known adhkar from the morning and evening chapter of Hisn al-Muslim (Fortress of the Muslim) by Sa'id al-Qahtani, with the counts given there. Long adhkar show only their opening words: recite them in full from the book or the Quran. Words are in transliteration; check them with a teacher or your copy of the book.",
    )
}
