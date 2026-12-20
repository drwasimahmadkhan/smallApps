package com.smallapps.kindnesschallenge

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.temporal.ChronoUnit

val PLACES = listOf("At home", "School or work", "Out and about", "Online")

/** Free or nearly free kind acts, written for this app, eight for each place. */
val BY_PLACE: List<List<String>> = listOf(
    listOf("Make tea for everyone at home without being asked.", "Wash the dishes after dinner so someone else can rest.",
        "Call a grandparent or elderly relative just to ask how they are.", "Tell a family member one thing you admire about them.",
        "Tidy a shared space, like the lounge or the shoe rack.", "Let someone else choose what to cook or watch tonight.",
        "Help a younger brother, sister or cousin with their homework.", "Sit with an elder and listen to a story from their younger days."),
    listOf("Greet the guard, cleaner or office helper by name and thank them.", "Share your notes with a classmate who was absent.",
        "Invite someone who is sitting alone to join you at lunch.", "Praise a classmate's or colleague's good work in front of others.",
        "Bring an extra snack and share it.", "Help a new student or colleague find their way around.",
        "Clean up after yourself and one extra thing in the classroom or office.", "Say sorry to someone you were short with."),
    listOf("Give a bottle of cold water to a delivery rider, sanitation worker or traffic warden.", "Let another car, bike or rickshaw go ahead of you in traffic.",
        "Give your seat to someone who needs it more, on the bus or in a waiting room.", "Do not bargain over a few rupees with a poor vendor; pay with a smile.",
        "Put out a bowl of water for birds or street animals.", "Pick up litter on your street and put it in a bin.",
        "Give clothes you no longer wear, clean and in good condition, to someone who needs them.", "Help an elderly person carry their shopping."),
    listOf("Send a kind message to a friend you have not talked to in a while.", "Leave a thankful review for a small local business you like.",
        "Reply to a message from a relative that you have been putting off.", "Check before you forward: do not pass on a rumour today.",
        "Congratulate someone sincerely on their good news.", "Answer someone's question helpfully in a group chat.",
        "Share a genuine blood-donation or lost-child request after checking it is real.", "Thank a teacher, past or present, in a message."),
)

/** All acts taking turns by place, so the days move between home, school, outside and online. */
val ALL: List<String> = (0 until BY_PLACE.maxOf { it.size }).flatMap { k -> BY_PLACE.mapNotNull { it.getOrNull(k) } }
val PLACE_CHOICES = listOf("Anywhere") + PLACES

/** The act for day [day] (1 = the start date). The start date picks where in the list a challenge begins. */
fun actFor(list: List<String>, start: LocalDate, day: Int): String =
    list[Math.floorMod(start.toEpochDay() + day - 1, list.size.toLong()).toInt()]

fun bestStreak(marks: String): Int {
    var best = 0; var run = 0
    for (c in marks) if (c == 'Y') { run++; best = maxOf(best, run) } else run = 0
    return best
}

fun buildSpec() = AppSpec(
    title = "Kindness Challenge",
    tagline = "Daily kind act ideas",
    fields = listOf(
        Field("start", "Challenge start date", FieldType.DATE, "2026-12-01", help = "Day 1 of your challenge. Change it to start your own."),
        Field("today", "Today", FieldType.DATE, Dates.today()),
        Field("length", "Challenge length (days)", default = "30"),
        Field("place", "Ideas for", FieldType.SELECT, PLACE_CHOICES[0], PLACE_CHOICES),
        Field("done", "Done so far: one letter a day", FieldType.TEXT, "YYYNYYYYYYYYYYY",
            help = "Y if you did a kind act that day, N if not. The first letter is day 1; add one letter at the end of each day."),
    ),
) { v ->
    val start = Dates.parse(v["start"], "the start date")
    val today = Dates.parse(v["today"], "today")
    val length = Num.parseInt(v["length"], "Challenge length", min = 1, max = 366)
    val place = PLACE_CHOICES.indexOf(v["place"]).coerceAtLeast(0)
    val list = if (place == 0) ALL else BY_PLACE[place - 1]
    val marks = v["done"].orEmpty().replace(" ", "").uppercase()
    if (marks.any { it != 'Y' && it != 'N' }) fail("In Done so far, use only Y (did a kind act) or N (did not), one letter a day.")
    val dayNo = ChronoUnit.DAYS.between(start, today) + 1 // 1 on the start date
    val reached = dayNo.coerceIn(0, length.toLong()).toInt() // days of the challenge that have begun
    if (marks.length > reached) fail(
        if (reached == 0) "The challenge has not started yet, so leave Done so far empty."
        else "Done so far has ${marks.length} letters, but only $reached ${if (reached == 1) "day has" else "days have"} begun. Remove the extra letters."
    )
    val end = start.plusDays(length - 1L)
    val finished = dayNo > length
    // Days before today (or the whole challenge, once it is over) that have no letter yet.
    val unmarked = (if (finished) length else (reached - 1).coerceAtLeast(0)) - marks.length
    val yes = marks.count { it == 'Y' }
    val streak = if (unmarked > 0) 0 else marks.takeLastWhile { it == 'Y' }.length
    val markOf = { d: Int -> when { d <= marks.length -> if (marks[d - 1] == 'Y') "✓ Done" else "✗ Missed"; d.toLong() == dayNo -> "Today"; d < dayNo -> "Not marked"; else -> "" } }
    Output(
        items = listOf(
            "Today" to when {
                dayNo < 1 -> "Starts ${Dates.long(start)}, in ${1 - dayNo} ${if (dayNo == 0L) "day" else "days"}. Day 1: ${actFor(list, start, 1)}"
                finished -> "Finished on ${Dates.long(end)}. Set a new start date for another round."
                else -> "Day $dayNo of $length: ${actFor(list, start, dayNo.toInt())}"
            },
            "Kind acts done" to if (marks.isEmpty()) "None marked yet" else "$yes of ${marks.length} days marked (${Num.pct(yes * 100.0 / marks.length, 0)})",
            "Current streak" to if (unmarked > 0) "0 (${if (unmarked == 1) "1 day" else "$unmarked days"} not marked)" else "$streak ${if (streak == 1) "day" else "days"}",
            "Best streak" to "${bestStreak(marks)} ${if (bestStreak(marks) == 1) "day" else "days"}",
            "Days left" to when { finished -> "0"; dayNo < 1 -> "$length (all of them)"; else -> "${length - dayNo + 1} including today" },
        ),
        columns = listOf("Day", "Date", "Kind act", "Mark"),
        rows = (1..length).map { d -> listOf("$d", start.plusDays(d - 1L).toString(), actFor(list, start, d), markOf(d)) },
        note = "Ideas are free or nearly free and repeat after ${list.size} days. Keep it simple and sincere, and do not post other people's photos online without asking. " +
            "Copy result shares your progress.",
    )
}
