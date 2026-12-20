package com.smallapps.voicenotes

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail
import java.time.LocalDateTime
import java.time.format.DateTimeFormatter
import java.time.temporal.ChronoUnit
import java.util.Locale

/*
 * Each recording is a file named after the second it started (note_20261217_093012.m4a) in the app's private
 * folder. Its label lives in the form's notes list, one line per recording:
 *   2026-12-17 09:30:12, 1:23, Shopping list #home
 * so labels can be searched, sorted and edited like any other list in these apps. The recorder (MainActivity)
 * keeps the list in step with the files: new recordings are added, deleted ones removed, labels kept.
 */

private val STAMP = DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss", Locale.US)
private val FILE = Regex("""^note_(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})(\d{2})\.m4a$""")

fun fileNameFor(t: LocalDateTime): String =
    String.format(Locale.US, "note_%04d%02d%02d_%02d%02d%02d.m4a", t.year, t.monthValue, t.dayOfMonth, t.hour, t.minute, t.second)

/** The start time in a recording's file name, or null for any other file. */
fun timeOfFile(name: String): LocalDateTime? {
    val m = FILE.matchEntire(name) ?: return null
    val g = m.groupValues.drop(1).map { it.toInt() }
    return try { LocalDateTime.of(g[0], g[1], g[2], g[3], g[4], g[5]) } catch (e: java.time.DateTimeException) { null }
}

fun stamp(t: LocalDateTime): String = t.format(STAMP)

/** 83,400 ms -> "1:23"; 3,723,000 ms -> "1:02:03". Parts of a second are dropped, as on a player's clock. */
fun formatLength(ms: Long): String {
    val s = maxOf(0L, ms) / 1000
    return if (s >= 3600) String.format(Locale.US, "%d:%02d:%02d", s / 3600, s / 60 % 60, s % 60)
    else String.format(Locale.US, "%d:%02d", s / 60, s % 60)
}

/** "1:23" or "1:02:03" -> seconds. */
fun parseLength(s: String, where: String): Long {
    val m = Regex("""^(?:(\d{1,2}):)?(\d{1,3}):(\d{2})$""").matchEntire(s.trim()) ?: fail("$where: write the length as m:ss or h:mm:ss, like 1:23.")
    val h = m.groupValues[1].ifEmpty { "0" }.toLong()
    val min = m.groupValues[2].toLong()
    val sec = m.groupValues[3].toLong()
    if (sec > 59 || (m.groupValues[1].isNotEmpty() && min > 59)) fail("$where: ${s.trim()} is not a real length (seconds and minutes go up to 59).")
    return h * 3600 + min * 60 + sec
}

/** A label as typed: one line, trimmed, 1 to 80 characters. */
fun cleanLabel(raw: String): String {
    val s = raw.replace(Regex("""\s+"""), " ").trim()
    if (s.isEmpty()) fail("Give the note a label, like \"Shopping list\" or \"Call plumber #home\".")
    if (s.length > 80) fail("Keep the label under 80 characters (it has ${s.length}).")
    return s
}

/** The #tags in a label, lower case, without repeats: "Ideas #Work #work #home" -> [#work, #home]. */
fun tagsOf(label: String): List<String> =
    Regex("""#([\p{L}\p{N}_-]+)""").findAll(label).map { "#" + it.groupValues[1].lowercase(Locale.US) }.distinct().toList()

data class Note(val at: LocalDateTime, val seconds: Long, val label: String)

fun noteLine(n: Note) = "${stamp(n.at)}, ${formatLength(n.seconds * 1000)}, ${n.label}"

fun parseNotes(text: String?): List<Note> {
    val out = ArrayList<Note>()
    text.orEmpty().lines().withIndex().filter { it.value.isNotBlank() }.forEach { (i, raw) ->
        val where = "Note line ${i + 1}"
        val p = Rows.fields(raw.trim(), limit = 3)
        if (p.size < 3) fail("$where: write date time, length, label, like \"2026-12-17 09:30:12, 1:23, Shopping list\".")
        val m = Regex("""^(\d{4}-\d{2}-\d{2}) (\d{2}):(\d{2}):(\d{2})$""").matchEntire(p[0]) ?: fail("$where: write the start as YYYY-MM-DD HH:MM:SS.")
        val day = Dates.parse(m.groupValues[1], "the date on note line ${i + 1}")
        val (h, mi, s) = (2..4).map { m.groupValues[it].toInt() }
        if (h > 23 || mi > 59 || s > 59) fail("$where: ${p[0].substringAfter(' ')} is not a real time.")
        val at = day.atTime(h, mi, s)
        if (out.any { it.at == at }) fail("$where: another note already starts at ${p[0]}.")
        out += Note(at, parseLength(p[1], where), cleanLabel(p[2]))
    }
    return out
}

/** "Note 4": the first "Note N" not already used, counting from one more than the number of notes. */
fun defaultLabel(existing: List<String>): String {
    var n = existing.size + 1
    while (existing.any { it.equals("Note $n", true) }) n++
    return "Note $n"
}

/**
 * The notes list rewritten to match the recordings on the phone ([files]: start time and length in ms):
 * each recording keeps its line's label, a new recording gets [newLabels] (or "Note N"), a line whose recording
 * is gone is dropped. Newest first.
 */
fun syncNotes(text: String?, files: List<Pair<LocalDateTime, Long>>, newLabels: Map<LocalDateTime, String> = emptyMap()): String {
    val known = parseNotes(text).associateBy { it.at }
    val labels = ArrayList(known.values.filter { k -> files.any { it.first == k.at } }.map { it.label })
    return files.sortedBy { it.first }.map { (at, ms) ->
        val label = known[at]?.label ?: newLabels[at]?.let { cleanLabel(it) } ?: defaultLabel(labels)
        if (known[at] == null) labels += label
        Note(at, ms / 1000, label)
    }.sortedByDescending { it.at }.joinToString("\n") { noteLine(it) }
}

/** Changes one note's label in the list. */
fun relabel(text: String?, at: LocalDateTime, label: String): String {
    val clean = cleanLabel(label)
    val notes = parseNotes(text)
    if (notes.none { it.at == at }) fail("That note is not in the list any more.")
    return notes.map { if (it.at == at) it.copy(label = clean) else it }.joinToString("\n") { noteLine(it) }
}

/** File name for a shared copy: "Voice note 2026-12-17 0930 Shopping list.m4a", with characters other apps dislike removed. */
fun shareName(at: LocalDateTime, label: String): String {
    val safe = label.replace(Regex("""[^\p{L}\p{N} _-]"""), " ").replace(Regex("""\s+"""), " ").trim().take(40).trim()
    val time = String.format(Locale.US, "%04d-%02d-%02d %02d%02d", at.year, at.monthValue, at.dayOfMonth, at.hour, at.minute)
    return if (safe.isEmpty()) "Voice note $time.m4a" else "Voice note $time $safe.m4a"
}

val QUALITY = listOf("Speech, small files (32 kbps)", "Standard (64 kbps)", "Music, high (128 kbps)")
fun kbps(quality: String?): Int = when (quality) { QUALITY[0] -> 32; QUALITY[2] -> 128; QUALITY[1] -> 64; else -> fail("Choose a recording quality.") }

/** AAC at [kbps] kilobits per second: bytes per minute = kbps x 1000 / 8 x 60. */
fun bytesPerMinute(kbps: Int): Long = kbps * 1000L / 8 * 60

val SORTS = listOf("Newest first", "Oldest first", "Longest first", "By label")

/** Notes matching every word of [query] (a word starting with # must be one of the note's tags), sorted. */
fun findNotes(notes: List<Note>, query: String, sort: String): List<Note> {
    if (query.length > 100) fail("Keep the search under 100 characters.")
    val words = query.lowercase(Locale.US).split(Regex("""\s+""")).filter { it.isNotEmpty() }
    val hit = notes.filter { n ->
        val label = n.label.lowercase(Locale.US)
        val tags = tagsOf(n.label)
        words.all { w -> if (w.startsWith("#")) w in tags else label.contains(w) || stamp(n.at).startsWith(w) }
    }
    return when (sort) {
        SORTS[1] -> hit.sortedBy { it.at }
        SORTS[2] -> hit.sortedWith(compareByDescending<Note> { it.seconds }.thenByDescending { it.at })
        SORTS[3] -> hit.sortedWith(compareBy<Note> { it.label.lowercase(Locale.US) }.thenByDescending { it.at })
        SORTS[0] -> hit.sortedByDescending { it.at }
        else -> fail("Choose how to sort the notes.")
    }
}

fun buildSpec() = AppSpec(
    title = "Voice Notes",
    tagline = "Record and label voice notes",
    fields = listOf(
        Field("notes", "Your notes: start, length, label", FieldType.MULTILINE, "",
            help = "The recorder above adds a line for each recording. Edit a label here or with Rename; put #tags in labels to group them. Delete a recording with its Delete button: a line removed here comes back while the recording exists."),
        Field("search", "Search labels (words or #tag)", FieldType.TEXT, ""),
        Field("sort", "Sort", FieldType.SELECT, SORTS[0], SORTS),
        Field("quality", "Recording quality", FieldType.SELECT, QUALITY[0], QUALITY),
        Field("today", "Today", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val all = parseNotes(v["notes"])
    val rate = kbps(v["quality"])
    val today = Dates.parse(v["today"], "today")
    all.firstOrNull { it.at.toLocalDate().isAfter(today) }?.let { fail("The note from ${stamp(it.at)} is dated after today. Check the phone's date or today's date.") }
    val shown = findNotes(all, v["search"].orEmpty().trim(), v["sort"] ?: SORTS[0])
    val perMin = bytesPerMinute(rate)
    val tagCounts = all.flatMap { tagsOf(it.label) }.groupingBy { it }.eachCount().entries
        .sortedWith(compareByDescending<Map.Entry<String, Int>> { it.value }.thenBy { it.key })
    val week = all.count { ChronoUnit.DAYS.between(it.at.toLocalDate(), today) in 0..6 }
    val longest = shown.maxByOrNull { it.seconds }
    Output(
        items = listOf(
            "Notes shown" to if (all.isEmpty()) "None yet: press Record above" else "${shown.size} of ${all.size}",
            "Total length shown" to formatLength(shown.sumOf { it.seconds } * 1000),
            "Recorded in the last 7 days" to "$week",
            "Longest shown" to (longest?.let { "${formatLength(it.seconds * 1000)}, ${it.label}" } ?: "—"),
            "Space at this quality" to "${Num.fmt(perMin / 1e6, 2)} MB a minute, about ${Num.fmt(perMin * 60 / 1e6, 0)} MB an hour",
        ),
        text = if (tagCounts.isEmpty()) null else "Tags: " + tagCounts.joinToString(", ") { "${it.key} (${it.value})" },
        columns = if (shown.isEmpty()) emptyList() else listOf("Recorded", "Length", "Label"),
        rows = shown.map { listOf(stamp(it.at).dropLast(3), formatLength(it.seconds * 1000), it.label) },
        note = if (all.isNotEmpty() && shown.isEmpty()) "No note matches the search." else
            "Recordings stay in this app's private storage on the phone. Share saves a copy to Music/Voice Notes first (Android 10 and newer).",
    )
}
