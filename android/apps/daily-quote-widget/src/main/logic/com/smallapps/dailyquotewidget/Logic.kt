package com.smallapps.dailyquotewidget

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate

data class Quote(val text: String, val by: String, val source: String = "", val mood: String = "")

val MOODS = listOf("Any", "Courage and hope", "Learning", "Hard work", "Faith (Qur'an)")

/**
 * Only quotes whose words and speaker are well documented, each with where it was said or written.
 * Qur'an verses are quoted from the Sahih International English translation.
 */
val BUILT_IN = listOf(
    Quote("The only thing we have to fear is fear itself.", "Franklin D. Roosevelt", "first inaugural address, 1933", MOODS[1]),
    Quote("Ask not what your country can do for you – ask what you can do for your country.", "John F. Kennedy", "inaugural address, 1961", MOODS[3]),
    Quote("If I have seen further it is by standing on the shoulders of Giants.", "Isaac Newton", "letter to Robert Hooke, 1676", MOODS[2]),
    Quote("Imagination is more important than knowledge.", "Albert Einstein", "interview with George Sylvester Viereck, 1929", MOODS[2]),
    Quote("Life is like riding a bicycle. To keep your balance you must keep moving.", "Albert Einstein", "letter to his son Eduard, 1930 (translated)", MOODS[3]),
    Quote("Well done is better than well said.", "Benjamin Franklin", "Poor Richard's Almanack, 1737", MOODS[3]),
    Quote("Lost time is never found again.", "Benjamin Franklin", "Poor Richard's Almanack, 1748", MOODS[3]),
    Quote("A journey of a thousand miles begins with a single step.", "Laozi", "Tao Te Ching, chapter 64 (translated)", MOODS[3]),
    Quote("Slow but steady wins the race.", "Aesop", "moral of The Tortoise and the Hare (translated)", MOODS[3]),
    Quote("Never give in, never give in, never, never, never, never…", "Winston Churchill", "speech at Harrow School, 1941", MOODS[1]),
    Quote("Darkness cannot drive out darkness; only light can do that. Hate cannot drive out hate; only love can do that.", "Martin Luther King Jr.", "Strength to Love, 1963", MOODS[1]),
    Quote("I learned that courage was not the absence of fear, but the triumph over it.", "Nelson Mandela", "Long Walk to Freedom, 1994", MOODS[1]),
    Quote("Your time is limited, so don't waste it living someone else's life.", "Steve Jobs", "Stanford commencement address, 2005", MOODS[1]),
    Quote("Stay hungry. Stay foolish.", "Steve Jobs", "Stanford commencement address, 2005, quoting the Whole Earth Catalog", MOODS[2]),
    Quote("The best way to predict the future is to invent it.", "Alan Kay", "Xerox PARC, 1971", MOODS[2]),
    Quote("You miss 100% of the shots you don't take.", "Wayne Gretzky", "The Hockey News, 1983", MOODS[1]),
    Quote("Do. Or do not. There is no try.", "Yoda", "The Empire Strikes Back, 1980", MOODS[3]),
    Quote("It is our choices, Harry, that show what we truly are, far more than our abilities.", "Albus Dumbledore", "J. K. Rowling, Harry Potter and the Chamber of Secrets, 1998", MOODS[1]),
    Quote("Knowledge itself is power.", "Francis Bacon", "Meditationes Sacrae, 1597 (Latin: ipsa scientia potestas est, translated)", MOODS[2]),
    Quote("Indeed, with hardship [will be] ease.", "Qur'an 94:6", "Sahih International translation", MOODS[4]),
    Quote("Allah does not charge a soul except [with that within] its capacity.", "Qur'an 2:286", "Sahih International translation", MOODS[4]),
    Quote("Indeed, Allah will not change the condition of a people until they change what is in themselves.", "Qur'an 13:11", "Sahih International translation", MOODS[4]),
    Quote("My Lord, increase me in knowledge.", "Qur'an 20:114", "Sahih International translation", MOODS[4]),
)

val SOURCES = listOf("Built-in quotes", "My own quotes", "Both")

/** Own quotes, one per line: "quote | who said it". */
fun parseOwn(text: String?): List<Quote> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.size > 500) fail("Keep your own list to 500 quotes or fewer.")
    return lines.mapIndexed { i, line ->
        val p = line.split('|').map { it.trim() }
        if (p.size != 2 || p[0].isEmpty() || p[1].isEmpty()) fail("Line ${i + 1}: write the quote, a |, then who said it, like \"Never stop learning. | My teacher\".")
        if (p[0].length > 400) fail("Line ${i + 1}: keep a quote under 400 characters.")
        Quote(p[0].trim('"', '“', '”'), p[1])
    }
}

fun pick(list: List<Quote>, date: LocalDate): Int = Math.floorMod(date.toEpochDay(), list.size.toLong()).toInt()

fun share(q: Quote) = "“${q.text}” — ${q.by}"

fun buildSpec() = AppSpec(
    title = "Daily Quote Widget",
    tagline = "Motivational quote each day",
    fields = listOf(
        Field("date", "Date", FieldType.DATE, Dates.today()),
        Field("from", "Quotes from", FieldType.SELECT, SOURCES[0], SOURCES),
        Field("mood", "Kind of quote (built-in only)", FieldType.SELECT, MOODS[0], MOODS),
        Field("own", "My own quotes (quote | who said it)", FieldType.MULTILINE, "Mehnat ka phal meetha hota hai. | Ammi\nA little progress each day adds up. | My class teacher"),
        Field("days", "Show the next N days", default = "7"),
    ),
) { v ->
    val date = Dates.parse(v["date"], "the date")
    val from = SOURCES.indexOf(v["from"]).coerceAtLeast(0)
    val mood = MOODS.indexOf(v["mood"]).coerceAtLeast(0)
    val days = Num.parseInt(v["days"], "Days to show", min = 1, max = 31)
    val own = if (from == 0) emptyList() else parseOwn(v["own"])
    val builtIn = if (mood == 0) BUILT_IN else BUILT_IN.filter { it.mood == MOODS[mood] }
    val list = when (from) { 0 -> builtIn; 1 -> own; else -> builtIn + own }
    if (list.isEmpty()) fail(if (from == 1) "Add your own quotes, one per line, like \"Never stop learning. | My teacher\"." else "No quotes to show. Choose another kind of quote.")
    val q = list[pick(list, date)]
    Output(
        items = listOf(
            "Quote for ${Dates.long(date)}" to "“${q.text}”",
            "Said by" to q.by,
            "Where" to q.source.ifEmpty { "Your own list" },
            "Tomorrow" to share(list[pick(list, date.plusDays(1))]),
            "Quotes in rotation" to "${list.size}" + if (list.size < days + 1) " (some repeat within ${days + 1} days)" else "",
        ),
        text = "Ready to share:\n" + share(q),
        columns = listOf("Date", "Quote", "By"),
        rows = (1..days).map { k -> val d = date.plusDays(k.toLong()); val x = list[pick(list, d)]; listOf(d.toString(), x.text, x.by) },
        note = "Android widgets are not possible in this app, so open it each day for the quote, or use Copy result to send it on WhatsApp. " +
            "Built-in quotes are only ones whose words and speaker are well documented; Qur'an verses are from the Sahih International translation. " +
            "The kind-of-quote choice narrows the built-in quotes only; your own quotes are always included when chosen.",
    )
}
