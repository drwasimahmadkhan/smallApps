package com.smallapps.flashcardsmobile

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.temporal.ChronoUnit

/** A card in Leitner box [box] (1 = learn daily). [last] is when it was last studied, null if never. */
data class Card(val front: String, val back: String, val box: Int, val last: LocalDate?) {
    fun next(intervals: List<Int>): LocalDate? = last?.plusDays(intervals[box - 1].toLong())
    fun due(intervals: List<Int>, today: LocalDate) = next(intervals)?.let { !it.isAfter(today) } ?: true
    fun line() = "$front | $back | $box" + (last?.let { " | $it" } ?: "")
}

/** "1, 2, 4, 8, 16": days to wait before seeing a card again, for box 1, 2, 3 and so on. */
fun parseIntervals(s: String?): List<Int> {
    val p = s.orEmpty().split(",", " ").map { it.trim() }.filter { it.isNotEmpty() }
    if (p.size !in 2..10) fail("Give 2 to 10 waiting times in days, one for each box, like \"1, 2, 4, 8, 16\".")
    return p.mapIndexed { i, x -> Num.parseInt(x, "Days for box ${i + 1}", min = 1, max = 3650) }
}

/** Lines like "Capital of Turkey | Ankara | 3 | 2026-12-12": front | back | box | last studied. A new card is just "front | back". */
fun parseDeck(text: String?, boxes: Int, today: LocalDate): List<Card> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add at least one card, like \"Capital of Turkey | Ankara\".")
    if (lines.size > 1000) fail("Keep a deck to 1,000 cards or fewer.")
    return lines.mapIndexed { i, line ->
        val p = line.split("|").map { it.trim() }
        if (p.size !in 2..4 || p[0].isEmpty() || p[1].isEmpty()) fail("Card ${i + 1}: write front | back, like \"Capital of Turkey | Ankara\". Box and date are added as you study.")
        val box = p.getOrNull(2)?.takeIf { it.isNotEmpty() }?.let { Num.parseInt(it, "The box of card ${i + 1}", min = 1, max = boxes) } ?: 1
        val last = p.getOrNull(3)?.takeIf { it.isNotEmpty() }?.let { Dates.parse(it, "the date of card ${i + 1}") }
        if (last != null && last.isAfter(today)) fail("Card ${i + 1}: the date it was studied is after today.")
        Card(p[0], p[1], box, last)
    }
}

/** "1, 3, 7" -> card numbers, checked against the deck size. */
fun parseNumbers(s: String?, label: String, size: Int): List<Int> =
    s.orEmpty().split(",", " ").map { it.trim().removePrefix("#") }.filter { it.isNotEmpty() }
        .map { Num.parseInt(it, "A card number in \"$label\"", min = 1, max = size) }.distinct()

/** Right moves a card up one box (to the top at most); wrong sends it back to box 1. Either way it was studied today. */
fun review(card: Card, right: Boolean, boxes: Int, today: LocalDate) = card.copy(box = if (right) minOf(card.box + 1, boxes) else 1, last = today)

private fun cards(n: Int) = if (n == 1) "1 card" else "$n cards"

fun buildSpec() = AppSpec(
    title = "Flashcards (mobile)",
    tagline = "Study decks with spaced repetition",
    fields = listOf(
        Field("deck", "Deck: front | back | box | last studied", FieldType.MULTILINE,
            "Capital of Turkey | Ankara | 3 | 2026-12-12\nLargest planet | Jupiter | 1 | 2026-12-15\nH2O is | Water | 5 | 2026-12-05\nQuaid-e-Azam was born in | 1876, Karachi | 2 | 2026-12-14\nSpeed of light | about 300,000 km/s | 4 | 2026-12-10\nPhotosynthesis needs | Sunlight, water, carbon dioxide\nLongest river in Pakistan | Indus | 2 | 2026-12-15",
            help = "New cards need only front | back. After studying, copy the updated deck from the result and paste it here."),
        Field("today", "Today", FieldType.DATE, Dates.today()),
        Field("right", "Card numbers you got right today", FieldType.TEXT, ""),
        Field("wrong", "Card numbers you got wrong today", FieldType.TEXT, ""),
        Field("show", "Show answers", FieldType.CHECK, "false"),
        Field("intervals", "Days to wait in each box", FieldType.TEXT, "1, 2, 4, 8, 16", help = "Box 1 every day, box 2 every 2 days, and so on."),
    ),
) { v ->
    val today = Dates.parse(v["today"], "today")
    val iv = parseIntervals(v["intervals"])
    val deck = parseDeck(v["deck"], iv.size, today)
    val right = parseNumbers(v["right"], "got right", deck.size)
    val wrong = parseNumbers(v["wrong"], "got wrong", deck.size)
    right.intersect(wrong.toSet()).firstOrNull()?.let { fail("Card $it is in both the right and the wrong list.") }
    val dueBefore = deck.indices.filter { deck[it].due(iv, today) }
    val after = deck.mapIndexed { i, c -> when (i + 1) { in right -> review(c, true, iv.size, today); in wrong -> review(c, false, iv.size, today); else -> c } }
    val marked = right.size + wrong.size
    val stillDue = after.indices.filter { after[it].due(iv, today) }
    val upcoming = after.mapNotNull { it.next(iv) }.filter { it.isAfter(today) }
    val soonest = upcoming.minOrNull()
    Output(
        items = listOf(
            "Due today" to if (dueBefore.isEmpty()) "Nothing, well done" else "${cards(dueBefore.size)}: " + dueBefore.joinToString(", ") { "#${it + 1}" },
            "Today's score" to if (marked == 0) "Not marked yet" else "${right.size} of $marked right (${Num.fmt(right.size * 100.0 / marked, 0)}%)",
            "Still to study today" to if (stillDue.isEmpty()) "Nothing" else "${cards(stillDue.size)}: " + stillDue.joinToString(", ") { "#${it + 1}" },
            "Next review" to (soonest?.let { d -> "$d (${cards(upcoming.count { it == d })})" } ?: "Nothing scheduled"),
            "Never studied" to cards(after.count { it.last == null }),
            "Learned well (top box)" to "${cards(after.count { it.box == iv.size })} of ${deck.size}",
        ),
        text = if (marked > 0) "Updated deck, copy and paste it back into the deck box:\n" + after.joinToString("\n") { it.line() }
            else if (dueBefore.isEmpty()) null else "Study now:\n" + dueBefore.joinToString("\n") { "${it + 1}. ${deck[it].front}" },
        columns = listOf("#", "Front", "Back", "Box", "Next", "Today"),
        rows = after.mapIndexed { i, c ->
            listOf("${i + 1}", c.front, if (v["show"] == "true") c.back else "•••", "${c.box}", c.next(iv)?.let { n ->
                val d = ChronoUnit.DAYS.between(today, n); if (d <= 0) "Now" else "$n"
            } ?: "Now", when (i + 1) { in right -> "Right, now box ${c.box}"; in wrong -> "Wrong, back to box 1"; else -> if (i in dueBefore) "Due" else "" })
        },
        note = "Leitner boxes: a right answer moves a card up a box and you see it less often; a wrong one sends it back to box 1.",
    )
}
