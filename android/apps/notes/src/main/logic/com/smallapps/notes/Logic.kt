package com.smallapps.notes

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Output
import com.smallapps.common.fail

data class Note(val n: Int, val title: String, val body: String, val pinned: Boolean) {
    val tags: List<String> get() = TAG.findAll("$title\n$body").map { it.groupValues[1].lowercase() }.distinct().toList()
    val all: String get() = "$title\n$body"
    val words: Int get() = all.split(Regex("""\s+""")).count { it.isNotEmpty() }
}

private val TAG = Regex("""(?<![\w#])#([\p{L}\d_-]+)""")

/** Notes are separated by a blank line. The first line is the title; "* " in front pins it; #words are tags. */
fun parseNotes(text: String?): List<Note> {
    val t = text.orEmpty()
    if (t.length > 200_000) fail("The notes are too long (over 200,000 characters). Move old notes out.")
    val blocks = t.replace("\r", "").split(Regex("""\n\s*\n""")).map { it.trim('\n', ' ', '\t') }.filter { it.isNotBlank() }
    if (blocks.isEmpty()) fail("Write a note: a title on the first line, then the note. Leave a blank line between notes.")
    if (blocks.size > 2000) fail("Keep to 2,000 notes or fewer.")
    return blocks.mapIndexed { i, b ->
        val lines = b.lines()
        var title = lines[0].trim()
        val pinned = title.startsWith("*")
        if (pinned) title = title.removePrefix("*").trim()
        if (title.isEmpty()) fail("Note ${i + 1} has a \"*\" but no title.")
        Note(i + 1, title, lines.drop(1).joinToString("\n").trim(), pinned)
    }
}

data class Query(val words: List<String>, val tags: List<String>, val not: List<String>) {
    val empty get() = words.isEmpty() && tags.isEmpty() && not.isEmpty()
}

/** Words must all appear (any case); "two words" in quotes is a phrase; #tag needs that tag; -word leaves out notes with it. */
fun parseQuery(s: String?): Query {
    val q = s.orEmpty().trim()
    if (q.length > 200) fail("Keep the search to 200 characters.")
    if (q.count { it == '"' } % 2 == 1) fail("A quote mark is not closed. Put a phrase in two quote marks, like \"family dinner\".")
    val words = ArrayList<String>(); val tags = ArrayList<String>(); val not = ArrayList<String>()
    Regex("""(-?)("([^"]*)"|\S+)""").findAll(q).forEach { m ->
        val neg = m.groupValues[1] == "-"
        val term = (if (m.groupValues[2].startsWith("\"")) m.groupValues[3] else m.groupValues[2]).trim().lowercase()
        when {
            term.isEmpty() -> {}
            neg -> not += term
            term.startsWith("#") && term.length > 1 -> tags += term.drop(1)
            term == "#" -> {}
            else -> words += term
        }
    }
    return Query(words, tags, not)
}

fun Note.matches(q: Query): Boolean {
    val low = all.lowercase()
    return q.words.all { it in low } && q.tags.all { it in tags } && q.not.none { (if (it.startsWith("#")) it.drop(1) in tags else it in low) }
}

/** About [width] characters around the first search word, so you can see why a note matched. */
fun snippet(note: Note, q: Query, width: Int = 60): String {
    val body = note.body.replace(Regex("""\s+"""), " ").trim()
    if (body.isEmpty()) return ""
    val at = q.words.map { body.lowercase().indexOf(it) }.filter { it >= 0 }.minOrNull() ?: 0
    val from = maxOf(0, minOf(at - width / 3, body.length - width))
    val to = minOf(body.length, from + width)
    return (if (from > 0) "…" else "") + body.substring(from, to).trim() + (if (to < body.length) "…" else "")
}

fun buildSpec() = AppSpec(
    title = "Notes",
    tagline = "Fast notes with search",
    fields = listOf(
        Field("notes", "Notes (title on the first line, a blank line between notes)", FieldType.MULTILINE,
            "* Bills to pay\nLESCO reference 04 11125 1234567 U, due 22nd of each month #bills\nSNGPL consumer number 1234567890 #bills\n\n" +
                "Shopping\nAtta 20 kg, cooking oil 5 litres, sugar 2 kg, eggs 2 dozen #shopping\n\n" +
                "Ideas for Ammi's birthday\nShawl from the market, cake from the bakery, family dinner on Sunday #family\n\n" +
                "Car\nOil changed at 45,000 km, next change at 50,000 km. Tyres 32 psi #car\n\n" +
                "Books to read\nPeer-e-Kamil, The Reluctant Fundamentalist, Atomic Habits #reading",
            help = "Put * in front of a title to pin it to the top. Write #tags anywhere in a note."),
        Field("search", "Search", FieldType.TEXT, "", help = "All words must match. Use \"a phrase\", #tag, or -word to leave notes out."),
        Field("sort", "Order", FieldType.SELECT, "Pinned first", listOf("Pinned first", "As written", "Title A to Z", "Longest first")),
        Field("full", "Show the full text of matching notes", FieldType.CHECK, "false"),
    ),
) { v ->
    val notes = parseNotes(v["notes"])
    val q = parseQuery(v["search"])
    val found = notes.filter { it.matches(q) }.let { l ->
        when (v["sort"]) {
            "As written" -> l
            "Title A to Z" -> l.sortedBy { it.title.lowercase() }
            "Longest first" -> l.sortedByDescending { it.words }
            else -> l.sortedBy { if (it.pinned) 0 else 1 }
        }
    }
    val tagCount = notes.flatMap { it.tags }.groupingBy { it }.eachCount().entries.sortedWith(compareBy({ -it.value }, { it.key }))
    Output(
        items = listOf(
            "Matching notes" to if (q.empty) "All ${notes.size}" else if (found.isEmpty()) "None of ${notes.size}" else "${found.size} of ${notes.size}",
            "Titles" to found.joinToString(", ") { it.title }.ifEmpty { "—" },
            "Tags" to tagCount.joinToString(", ") { "#${it.key} (${it.value})" }.ifEmpty { "No tags yet. Add #words to a note." },
            "Pinned" to "${notes.count { it.pinned }}",
            "Words" to "${found.sumOf { it.words }} in the matching notes",
        ),
        text = if (v["full"] == "true" && found.isNotEmpty()) found.joinToString("\n\n") { (if (it.pinned) "* " else "") + it.all.trim() } else null,
        columns = listOf("#", "Title", "Tags", "Text"),
        rows = found.map { listOf("${it.n}" + if (it.pinned) " *" else "", it.title, it.tags.joinToString(" ") { t -> "#$t" }, snippet(it, q)) },
        note = "Notes stay on this phone in the app's storage. Use Copy result to share or back them up.",
    )
}
