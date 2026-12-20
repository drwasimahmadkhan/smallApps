package com.smallapps.dailyaffirmations

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate

val THEMES = listOf("Self-worth", "Studies", "Work", "Health", "Calm", "Gratitude", "Family and friends")

/** Short first-person reminders written for this app (not quotes), eight for each theme. */
val BY_THEME: List<List<String>> = listOf(
    listOf("I am enough as I am, and I am still growing.", "My worth does not depend on anyone's praise.", "I can make mistakes and still be a good person.",
        "I speak to myself as kindly as I would to a friend.", "I am allowed to take up space and share my ideas.", "I am proud of how far I have come.",
        "I do not need to compare my journey with anyone else's.", "I keep the promises I make to myself."),
    listOf("I can learn anything step by step.", "Every page I read today makes me stronger.", "Mistakes show me what to practise next.",
        "I ask questions when I do not understand, and that is smart.", "I study a little every day, and it adds up.", "I can stay focused for the next 25 minutes.",
        "My marks do not decide my worth; my effort is mine to give.", "I am getting better at this every time I try."),
    listOf("I do one thing at a time and do it well.", "I bring something useful to my work every day.", "I can handle today's tasks calmly.",
        "I earn an honest living and I am proud of it.", "I can say no politely when my plate is full.", "I finish what I start, one step at a time.",
        "Problems at work are puzzles I can solve.", "I learn something new from every day at work."),
    listOf("I drink enough water and rest when I need to.", "I move my body in a way that feels good today.", "I treat my body with care and respect.",
        "I go to bed on time so I wake up fresh.", "Small healthy choices add up to a healthy life.", "I listen to my body and see a doctor when something is wrong.",
        "I take a few deep breaths whenever I feel tense.", "I am thankful for what my body can do."),
    listOf("I breathe in slowly and let my shoulders relax.", "I can pause before I reply.", "This feeling will pass; I have got through hard days before.",
        "I let go of what I cannot control.", "I focus on what I can do right now.", "I am safe in this moment.",
        "I do not have to solve everything today.", "Peace begins with one calm breath."),
    listOf("I notice three good things in my day.", "I am thankful for the food on my table.", "I am grateful for the people who help me.",
        "I find something to appreciate even on a hard day.", "I say thank you and mean it.", "I have more blessings than I can count.",
        "I enjoy the simple things: a cup of chai, a kind word, fresh air.", "Today is a gift and I will use it well."),
    listOf("I listen to my family with patience.", "I show love through small kind actions.", "I forgive easily and do not hold grudges.",
        "I make time for the people who matter to me.", "I speak gently, even when I disagree.", "I am a good friend and I attract good friends.",
        "I help at home without being asked.", "I respect my elders and care for those younger than me."),
)

/** All built-in reminders taking turns by theme, so a day's reminders mix themes. */
val ALL: List<String> = (0 until BY_THEME.maxOf { it.size }).flatMap { k -> BY_THEME.mapNotNull { it.getOrNull(k) } }

val THEME_CHOICES = listOf("All themes") + THEMES
val USE = listOf("Built-in", "My own", "Both")

/** "8:05", "08:05" or "20:30" -> minutes after midnight. */
fun parseTime(s: String?, label: String): Int {
    val m = Regex("^(\\d{1,2}):(\\d{2})$").matchEntire(s.orEmpty().trim()) ?: fail("Enter $label as HH:MM in 24-hour time, like 08:00 or 21:30.")
    val h = m.groupValues[1].toInt(); val min = m.groupValues[2].toInt()
    if (h > 23 || min > 59) fail("${label.replaceFirstChar { it.uppercase() }} is not a real time. Use 00:00 to 23:59.")
    return h * 60 + min
}

fun hhmm(min: Int) = String.format(java.util.Locale.US, "%02d:%02d", min / 60, min % 60)

/** 420 -> "7 h", 280 -> "4 h 40 min", 45 -> "45 min". */
fun span(min: Int): String = when { min < 60 -> "$min min"; min % 60 == 0 -> "${min / 60} h"; else -> "${min / 60} h ${min % 60} min" }

/** [n] reminder times spread evenly from [from] to [to], both ends included, rounded to the minute. */
fun times(from: Int, to: Int, n: Int): List<Int> =
    if (n == 1) listOf(from) else (0 until n).map { k -> from + Math.round(k * (to - from) / (n - 1).toDouble()).toInt() }

fun parseOwn(text: String?): List<String> {
    val lines = text.orEmpty().lines().map { it.trim().removePrefix("-").trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add your own reminders, one per line, like \"I can do hard things.\"")
    if (lines.size > 300) fail("Keep your own list to 300 reminders or fewer.")
    lines.forEachIndexed { i, l -> if (l.length > 200) fail("Your reminder ${i + 1} is long; keep each one under 200 characters.") }
    return lines.distinctBy { it.lowercase() }
}

/** The reminders for a day: the list walks on by [n] each day, so tomorrow continues where today stopped. */
fun forDay(list: List<String>, date: LocalDate, n: Int): List<String> =
    (0 until n).map { k -> list[Math.floorMod(date.toEpochDay() * n + k, list.size.toLong()).toInt()] }

fun buildSpec() = AppSpec(
    title = "Daily Affirmations",
    tagline = "Positive reminders",
    fields = listOf(
        Field("date", "Date", FieldType.DATE, Dates.today()),
        Field("theme", "Theme (built-in reminders)", FieldType.SELECT, THEME_CHOICES[0], THEME_CHOICES),
        Field("use", "Use", FieldType.SELECT, USE[0], USE),
        Field("own", "My own reminders (one per line)", FieldType.MULTILINE, "I can do hard things.\nI am patient with myself today."),
        Field("count", "Reminders a day", default = "3"),
        Field("from", "First reminder at (HH:MM)", FieldType.TEXT, "08:00"),
        Field("to", "Last reminder by (HH:MM)", FieldType.TEXT, "22:00"),
    ),
) { v ->
    val date = Dates.parse(v["date"], "the date")
    val theme = THEME_CHOICES.indexOf(v["theme"]).coerceAtLeast(0)
    val use = USE.indexOf(v["use"]).coerceAtLeast(0)
    val n = Num.parseInt(v["count"], "Reminders a day", min = 1, max = 12)
    val from = parseTime(v["from"], "the first reminder time")
    val to = parseTime(v["to"], "the last reminder time")
    if (n > 1 && to <= from) fail("The last reminder time must be later than the first, on the same day (like 08:00 to 22:00).")
    if (n > 1 && (to - from) / (n - 1) < 15) fail("$n reminders between ${hhmm(from)} and ${hhmm(to)} would be under 15 minutes apart. Choose fewer or widen the hours.")
    val built = if (theme == 0) ALL else BY_THEME[theme - 1]
    val list = when (use) { 0 -> built; 1 -> parseOwn(v["own"]); else -> built + parseOwn(v["own"]) }
    val today = forDay(list, date, n)
    val at = times(from, to, n)
    val gap = if (n > 1) (to - from) / (n - 1).toDouble() else 0.0
    Output(
        items = listOf(
            "Today's first reminder" to today[0],
            "Reminders" to if (n == 1) "1 a day at ${hhmm(from)}" else "$n a day, about every ${span(Math.round(gap).toInt())} (${hhmm(at.first())} to ${hhmm(at.last())})",
            "In your list" to "${list.size}" + if (list.size < n) " (fewer than a day's reminders, so some repeat today)" else ", a full round takes ${Num.fmtSmart(Math.ceil(list.size / n.toDouble()))} ${if (list.size <= n) "day" else "days"}",
            "Tomorrow starts with" to forDay(list, date.plusDays(1), n)[0],
        ),
        text = "Today (${Dates.long(date)}):\n" + at.indices.joinToString("\n") { "${hhmm(at[it])}  ${today[it]}" },
        columns = listOf("Time", "Reminder"),
        rows = at.indices.map { listOf(hhmm(at[it]), today[it]) },
        note = "This app cannot send notifications, so set phone alarms or calendar reminders at these times, then open the app and say the reminder aloud, slowly, once or twice. " +
            "Affirmations support a good mood; they are not a treatment. If low mood lasts more than two weeks, please talk to someone you trust or a doctor.",
    )
}
