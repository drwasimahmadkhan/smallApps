package com.smallapps.offlinenotesfortrips

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

private val GROUPED = Regex("""^\d{1,3}((,\d{3})+|(,\d{2})*,\d{3})(\.\d+)?$""")

/** Rupees with or without thousands commas (2,500 or 1,00,000); "2,5" is refused rather than read as 25. */
fun rupees(s: String, label: String): Double {
    val t = s.trim().removePrefix("Rs.").removePrefix("Rs").trim()
    if (t.contains(",") && !GROUPED.matches(t)) fail("$label: \"$s\" is not an amount. Write it like 2500 or 2,500.")
    return Num.parse(t, label, min = 0.0, max = 100_000_000.0)
}

data class TripNote(val place: String, val type: String, val text: String, val cost: Double?, val done: Boolean, val line: Int)

/** Types in the order a trip sheet lists them; any other type comes after, A to Z. */
val TYPE_ORDER = listOf("Stay", "Transport", "See", "Do", "Food", "Buy", "Contact", "Tip")
val TODO_TYPES = setOf("See", "Do", "Buy")

/** Lines like "Hunza | See | Baltit Fort | 1000": destination | type | note | cost in Rs (optional). Start a note with [x] once done. */
fun parseNotes(text: String?): List<TripNote> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add a note, like \"Hunza | See | Baltit Fort | 1000\".")
    if (lines.size > 3000) fail("Keep to 3,000 notes or fewer.")
    return lines.mapIndexed { i, line ->
        val n = i + 1
        val p = line.split("|").map { it.trim() }
        if (p.size !in 3..4 || p.take(3).any { it.isEmpty() }) fail("Line $n: write destination | type | note | cost, like \"Hunza | See | Baltit Fort | 1000\" (cost is optional).")
        var note = p[2]
        val done = Regex("""^\[[xX✓]]\s*""").containsMatchIn(note)
        note = note.replace(Regex("""^\[[ xX✓]?]\s*"""), "")
        if (note.isEmpty()) fail("Line $n has a tick but no note.")
        val type = p[1].lowercase().replaceFirstChar { it.uppercase() }
        TripNote(p[0], type, note, p.getOrNull(3)?.takeIf { it.isNotEmpty() }?.let { rupees(it, "The cost on line $n") }, done, i)
    }
}

private fun typeRank(t: String) = TYPE_ORDER.indexOf(t).let { if (it < 0) TYPE_ORDER.size else it }
private fun rs(x: Double) = "Rs " + Num.fmt(x, 0)

fun buildSpec() = AppSpec(
    title = "Offline Notes for Trips",
    tagline = "Notes per destination",
    fields = listOf(
        Field("notes", "Notes: destination | type | note | cost", FieldType.MULTILINE,
            "Hunza | Stay | Eagle's Nest Hotel, Duikar, sunrise view | 12000\nHunza | See | Baltit Fort | 1000\nHunza | See | [x] Attabad Lake boat ride | 2,500\n" +
                "Hunza | Food | Walnut cake and apricot juice in Karimabad\nHunza | Transport | Jeep to Duikar from Karimabad | 3000\n" +
                "Hunza | Tip | Fill the tank in Gilgit, few pumps further up\nHunza | Contact | Hotel manager Karim 0300-1234567\n" +
                "Skardu | Stay | Lake-side guest house | 25,000\nSkardu | See | Deosai plains (open June to September)\nSkardu | See | Upper Kachura lake\n" +
                "Lahore | Food | Fort Road food street\nLahore | See | [x] Badshahi Mosque",
            help = "Types: Stay, Transport, See, Do, Food, Buy, Contact, Tip (or your own). Put [x] before a note once done."),
        Field("place", "Destination (empty for all)", FieldType.TEXT, "Hunza"),
        Field("search", "Search notes", FieldType.TEXT, ""),
        Field("hideDone", "Hide what is done", FieldType.CHECK, "false"),
    ),
) { v ->
    val all = parseNotes(v["notes"])
    val places = all.map { it.place }.distinctBy { it.lowercase() }
    val want = v["place"].orEmpty().trim()
    val place = if (want.isEmpty()) null else places.firstOrNull { it.equals(want, true) } ?: places.filter { it.lowercase().startsWith(want.lowercase()) }.let {
        if (it.size == 1) it[0] else if (it.isEmpty()) fail("No notes for \"$want\". Your destinations: ${places.joinToString(", ")}.") else fail("\"$want\" could be ${it.joinToString(", ")}.")
    }
    val words = v["search"].orEmpty().lowercase().split(Regex("""\s+""")).filter { it.isNotEmpty() }
    val mine = all.filter { (place == null || it.place.equals(place, true)) && words.all { w -> w in "${it.place} ${it.type} ${it.text}".lowercase() } }
    val shown = mine.filter { !(v["hideDone"] == "true" && it.done) }.sortedWith(compareBy({ places.indexOfFirst { p -> p.equals(it.place, true) } }, { typeRank(it.type) }, { it.type }, { it.line }))
    val planned = mine.sumOf { it.cost ?: 0.0 }
    val doneCost = mine.filter { it.done }.sumOf { it.cost ?: 0.0 }
    val todo = mine.filter { it.type in TODO_TYPES && !it.done }
    val sheet = if (place == null || shown.isEmpty()) null else buildString {
        append(place.uppercase())
        shown.groupBy { it.type }.forEach { (t, l) ->
            append("\n").append(t).append(":")
            l.forEach { append("\n  ").append(if (it.done) "[x] " else "- ").append(it.text).append(it.cost?.let { c -> " (${rs(c)})" } ?: "") }
        }
    }
    Output(
        items = listOf(
            (place?.let { "Notes for $it" } ?: "Destinations") to if (place == null) "${places.size}: ${places.joinToString(", ")}" else "${mine.size}" + if (words.isNotEmpty()) " matching" else "",
            "Still to see, do or buy" to if (todo.isEmpty()) "Nothing left" else "${todo.size}: " + todo.joinToString(", ") { it.text },
            "Done" to "${mine.count { it.done }}",
            "Planned spending" to rs(planned) + if (doneCost > 0) " (${rs(doneCost)} of it done)" else "",
            "Contacts" to mine.filter { it.type == "Contact" }.joinToString("; ") { it.text }.ifEmpty { "None noted" },
        ),
        text = sheet,
        columns = if (place == null && words.isEmpty()) listOf("Destination", "Notes", "Still to do", "Done", "Planned Rs")
            else listOf("Destination", "Type", "Note", "Cost", "Done"),
        rows = if (place == null && words.isEmpty()) places.map { p ->
            val l = all.filter { it.place.equals(p, true) }
            listOf(p, "${l.size}", "${l.count { it.type in TODO_TYPES && !it.done }}", "${l.count { it.done }}", Num.fmt(l.sumOf { it.cost ?: 0.0 }, 0))
        } else shown.map { listOf(it.place, it.type, it.text, it.cost?.let { c -> rs(c) } ?: "", if (it.done) "✓" else "") },
        note = "Everything stays on this phone, so it works with no signal in the mountains. Copy result gives you the trip sheet to paste anywhere.",
    )
}
