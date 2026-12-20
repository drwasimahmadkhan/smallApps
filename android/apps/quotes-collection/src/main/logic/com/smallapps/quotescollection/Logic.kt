package com.smallapps.quotescollection

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate

/** One saved quote; [line] is its line number in the box, so messages and repeats point to the right place. */
data class Saved(val line: Int, val text: String, val by: String, val tags: List<String>, val favourite: Boolean)

private val TAG = Regex("^[\\p{L}\\p{N}][\\p{L}\\p{N}_-]*$")

/**
 * One quote per line: "quote | who said it | tags". Who and tags are optional; a * at the start marks a
 * favourite. Tags are single words separated by spaces or commas, with or without #.
 */
fun parseQuotes(text: String?): List<Saved> {
    val lines = text.orEmpty().lines()
    val filled = lines.withIndex().filter { it.value.isNotBlank() }
    if (filled.isEmpty()) fail("Add a quote, one per line, like \"* Well done is better than well said. | Benjamin Franklin | work\".")
    if (filled.size > 1000) fail("Keep the collection to 1,000 quotes or fewer.")
    return filled.map { (i, raw) ->
        val n = i + 1
        var line = raw.trim()
        val fav = line.startsWith("*")
        if (fav) line = line.drop(1).trim()
        val p = line.split('|').map { it.trim() }
        if (p.size > 3) fail("Line $n: use at most two | marks: quote | who said it | tags.")
        val q = p[0].trim('"', '“', '”', '\'').trim()
        if (q.isEmpty()) fail("Line $n: write the quote before the first |.")
        if (q.length > 500) fail("Line $n: keep a quote to 500 characters or fewer.")
        val by = p.getOrElse(1) { "" }.ifEmpty { "Unknown" }
        if (by.length > 80) fail("Line $n: keep the name of who said it to 80 characters or fewer.")
        val tags = p.getOrElse(2) { "" }.split(Regex("[,\\s]+")).map { it.removePrefix("#").lowercase() }.filter { it.isNotEmpty() }.distinct()
        tags.firstOrNull { !TAG.matches(it) }?.let { fail("Line $n: tag \"$it\" should be one word, like work or family.") }
        if (tags.size > 10) fail("Line $n: use 10 tags or fewer.")
        Saved(n, q, by, tags, fav)
    }
}

/** Letters and digits only, lower case: "Well done, is better!" and "well done is better" count as the same quote. */
fun key(s: String) = s.lowercase().filter { it.isLetterOrDigit() }

/** Pairs of lines that hold the same quote (ignoring case, spaces and punctuation). */
fun repeats(all: List<Saved>): List<Pair<Int, Int>> =
    all.groupBy { key(it.text) }.values.filter { it.size > 1 }.flatMap { g -> g.drop(1).map { g[0].line to it.line } }.sortedBy { it.second }

val SHOW = listOf("All quotes", "Favourites only")
val SORTS = listOf("As written", "By who said it", "Shortest first", "Favourites first")

fun share(q: Saved) = "“${q.text}” — ${q.by}"

fun buildSpec() = AppSpec(
    title = "Quotes Collection",
    tagline = "Save favourite quotes",
    fields = listOf(
        Field("quotes", "My quotes: quote | who said it | tags", FieldType.MULTILINE,
            "* Well done is better than well said. | Benjamin Franklin | work\n" +
                "Imagination is more important than knowledge. | Albert Einstein | learning\n" +
                "Lost time is never found again. | Benjamin Franklin | time work\n" +
                "* Mehnat ka phal meetha hota hai. | Ammi | family work\n" +
                "Knowledge itself is power. | Francis Bacon | learning",
            help = "Put * at the start to mark a favourite. Who said it and tags are optional. Save the text somewhere safe too: it lives only on this phone."),
        Field("search", "Search words or names (optional)", FieldType.TEXT, ""),
        Field("tag", "Only this tag (optional)", FieldType.TEXT, ""),
        Field("show", "Show", FieldType.SELECT, SHOW[0], SHOW),
        Field("sort", "Order", FieldType.SELECT, SORTS[0], SORTS),
        Field("date", "Date for the quote of the day", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val all = parseQuotes(v["quotes"])
    val search = v["search"].orEmpty().trim()
    if (search.length > 50) fail("Search with a few words (50 characters or fewer).")
    val tag = v["tag"].orEmpty().trim().removePrefix("#").lowercase()
    if (tag.isNotEmpty() && !TAG.matches(tag)) fail("Type one tag word, like work, or leave Only this tag empty.")
    val favOnly = SHOW.indexOf(v["show"]) == 1
    val sort = SORTS.indexOf(v["sort"]).coerceAtLeast(0)
    val date: LocalDate = Dates.parse(v["date"], "the date")

    // Every search word must appear in the quote, the name or the tags.
    val words = search.lowercase().split(Regex("\\s+")).filter { it.isNotEmpty() }
    val shown = all.filter { q ->
        (!favOnly || q.favourite) && (tag.isEmpty() || tag in q.tags) &&
            words.all { w -> q.text.lowercase().contains(w) || q.by.lowercase().contains(w) || q.tags.any { it.contains(w) } }
    }.let { s ->
        when (sort) {
            1 -> s.sortedWith(compareBy<Saved> { it.by.lowercase() }.thenBy { it.line })
            2 -> s.sortedWith(compareBy<Saved> { it.text.length }.thenBy { it.line })
            3 -> s.sortedWith(compareBy<Saved> { !it.favourite }.thenBy { it.line })
            else -> s
        }
    }
    val favs = all.filter { it.favourite }
    val pool = favs.ifEmpty { all }
    val today = pool[Math.floorMod(date.toEpochDay(), pool.size.toLong()).toInt()]
    val byCount = all.groupBy { it.by.lowercase() }.values.sortedWith(compareByDescending<List<Saved>> { it.size }.thenBy { it[0].line })
    val tagCount = all.flatMap { it.tags }.groupingBy { it }.eachCount().entries.sortedWith(compareByDescending<Map.Entry<String, Int>> { it.value }.thenBy { it.key })
    val reps = repeats(all)
    Output(
        items = listOf(
            "Saved" to "${all.size} ${if (all.size == 1) "quote" else "quotes"}, ${favs.size} ${if (favs.size == 1) "favourite" else "favourites"}",
            "Showing" to if (shown.size == all.size) "All ${all.size}" else "${shown.size} of ${all.size}",
            "Most quoted" to byCount.first().let { "${it[0].by} (${it.size})" } + ", ${byCount.size} ${if (byCount.size == 1) "person" else "people"} in all",
            "Tags" to tagCount.joinToString(", ") { "${it.key} ${it.value}" }.ifEmpty { "None yet" },
            "Same quote twice" to reps.joinToString(", ") { "lines ${it.first} and ${it.second}" }.ifEmpty { "None" },
            "Quote of the day" to share(today) + if (favs.isEmpty()) "" else " (from your favourites)",
        ),
        text = if (shown.isEmpty()) "No quotes match. Clear the search or tag to see them all."
        else "Ready to copy (${shown.size}):\n" + shown.joinToString("\n") { share(it) },
        columns = listOf("Line", "★", "Quote", "Who", "Tags"),
        rows = shown.map { listOf("${it.line}", if (it.favourite) "★" else "", it.text, it.by, it.tags.joinToString(" ")) },
        note = "Your quotes are saved on this phone as you type; use Copy result to back them up or share them. " +
            "Check who really said a quote before you share it: many famous lines are wrongly credited online.",
    )
}
