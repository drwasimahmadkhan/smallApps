package com.smallapps.hajjandumrahguide

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate

/**
 * One step. [day] is the day of Dhul Hijjah it belongs to (-1 = not tied to a date), [at] a time of that day.
 * [essential] marks ihram, Tawaf, the standing at Arafah and Tawaf al-Ifadah: without them the Umrah or Hajj
 * is not valid in any of the four Sunni schools (as a pillar or, for ihram in the Hanafi school, a condition).
 */
data class Step(val day: Int, val title: String, val how: String, val essential: Boolean = false, val at: String = "")

val TALBIYAH = "Labbayk Allahumma labbayk, labbayka la sharika laka labbayk, innal-hamda wan-ni'mata laka wal-mulk, la sharika lak " +
    "(Sahih al-Bukhari 1549)"

/** The Umrah, also the first part of Hajj Tamattu'. */
val UMRAH = listOf(
    Step(-1, "Get ready for ihram", "Bath (ghusl), trim nails and tidy hair. Men wear two plain unstitched white sheets and sandals that leave the ankles and the middle of the top of the foot bare; women wear their normal modest clothes, with the face and hands uncovered (no niqab or gloves). Many pray two rak'ahs before making the intention."),
    Step(-1, "Intention and Talbiyah at the miqat", "Before you pass the miqat, make the intention for Umrah and say the Talbiyah: $TALBIYAH. Men say it aloud, women quietly. On a plane, the crew announces the miqat; many put on the ihram clothes at home or at the airport. From now on: no perfume, no cutting hair or nails, no marital relations, and men do not cover the head.", essential = true),
    Step(-1, "Enter Masjid al-Haram and begin Tawaf", "Enter with the right foot. Stop the Talbiyah when you start the Tawaf. Be in wudu. Men uncover the right shoulder (idtiba') for this Tawaf."),
    Step(-1, "Tawaf: 7 rounds of the Ka'bah", "Start at the line of the Black Stone (Hajar al-Aswad), with the Ka'bah on your left. At the start of each round, touch or kiss the Black Stone if you can easily, or else raise your hand towards it, saying Bismillah, Allahu Akbar. Men walk briskly (raml) in the first 3 rounds. Finish the 7th round at the Black Stone line.", essential = true),
    Step(-1, "Two rak'ahs and Zamzam", "Cover the right shoulder again. Pray two rak'ahs behind Maqam Ibrahim if there is room, or anywhere in the mosque. Then drink Zamzam water."),
    Step(-1, "Sa'i: 7 walks between Safa and Marwah", "Start at Safa and end at Marwah: Safa to Marwah is one, Marwah back to Safa is the second. Men jog lightly between the green lights. Wudu is recommended but not required. The Shafi'i, Maliki and Hanbali schools count Sa'i as a pillar; in the Hanafi school it is wajib (required, and missing it needs a sacrifice)."),
    Step(-1, "Shave or shorten the hair", "Men shave the head (better) or shorten the hair all over; women cut about a fingertip's length from the end of their hair. Your Umrah is complete and the ihram rules end."),
)

/** Hajj Tamattu' after the Umrah above, in the order most guides teach it. */
val HAJJ_DAYS = listOf(
    Step(8, "8 Dhul Hijjah: ihram for Hajj and go to Mina", "Put on ihram again where you are staying in Makkah, make the intention for Hajj and say the Talbiyah. Go to Mina and pray Zuhr, Asr, Maghrib, Isha and the next Fajr there.", essential = true),
    Step(9, "9 Dhul Hijjah: the Day of Arafah", "After sunrise go to Arafat. Stand (wuquf) in Arafat from after midday until sunset in dua, dhikr and Qur'an. Pray Zuhr and Asr there as your group's scholar advises (the schools differ on joining them). Being in Arafat in this time is the heart of Hajj: \"Hajj is Arafah\" (Jami' at-Tirmidhi 889).", essential = true),
    Step(9, "Night of the 10th: Muzdalifah", "After sunset leave Arafat for Muzdalifah, without praying Maghrib in Arafat. Pray Maghrib and Isha together in Muzdalifah and spend the night there. Pick up small pebbles, about the size of a chickpea.", at = "after sunset"),
    Step(10, "10 Dhul Hijjah: stone Jamrat al-Aqabah", "Pray Fajr in Muzdalifah and make dua until it is light, then go to Mina before sunrise. Throw 7 pebbles, one at a time, at the big pillar, Jamrat al-Aqabah, saying Allahu Akbar with each. Stop the Talbiyah when you begin."),
    Step(10, "Sacrifice (hady)", "An animal is sacrificed for each Tamattu' pilgrim, usually through your group or the official sacrifice coupon. Ask for confirmation of when it was done."),
    Step(10, "Shave or shorten the hair", "Men shave or shorten the hair, women cut a fingertip's length. Most ihram rules now end, except marital relations. In the Hanafi school, followed by most Pakistanis, the order stoning, sacrifice, then shaving is required for Tamattu'."),
    Step(10, "Tawaf al-Ifadah and Sa'i", "Go to Makkah for Tawaf al-Ifadah (7 rounds, a pillar of Hajj), then the Sa'i of Hajj. It may be done on the 10th or the next days; in the Hanafi school, before sunset on the 12th. After it, all ihram rules end.", essential = true),
    Step(11, "11 Dhul Hijjah: stone all three Jamarat", "Spend the night in Mina. After midday, throw 7 pebbles at each pillar in this order: the small one (al-Ula), the middle one (al-Wusta), then the big one (al-Aqabah). Make dua after the first two."),
    Step(12, "12 Dhul Hijjah: stone all three again", "After midday, stone the three pillars again, 7 pebbles each, in the same order. If you are leaving early, leave Mina before sunset (Hanafi: before dawn on the 13th, though before sunset is better)."),
    Step(13, "13 Dhul Hijjah (if you stay): stone all three", "If you stay on (most schools: if you are still in Mina at sunset on the 12th; Hanafi: at dawn on the 13th), stone the three pillars again on the 13th, after midday as most guides teach."),
    Step(-1, "Farewell Tawaf (Tawaf al-Wada')", "Just before you leave Makkah, do a last Tawaf of 7 rounds. Women in their monthly period are excused from it."),
)

val PACKING = listOf(
    "Passport, visa and copies (photo on the phone too)", "Hajj or Umrah ID card and wristband from your group", "Vaccination certificate (Saudi Arabia requires meningitis ACWY; check current rules)",
    "Return ticket and hotel details", "Saudi riyals in cash and a card", "Two sets of ihram sheets and an ihram belt (men)",
    "Comfortable sandals that leave the ankle bare (men)", "Unscented soap, shampoo and deodorant (perfume is not allowed in ihram)", "Small scissors or nail clipper for cutting hair after Sa'i",
    "Your medicines and prescriptions", "Unscented sunscreen, umbrella and cap for outside ihram", "Refillable water bottle",
    "Small pouch for pebbles", "Light mat or sheet for Muzdalifah", "Prayer mat and small dua book",
    "Phone charger, power bank and plug adapter (Saudi sockets are mostly the three-pin UK type)", "Bag for shoes in the mosques", "Face masks and hand sanitiser (unscented)",
)

val MODES = listOf("Umrah", "Hajj Tamattu' (Umrah, then Hajj)", "Packing list")

fun steps(mode: Int, stay13: Boolean): List<Step> = when (mode) {
    0 -> UMRAH
    1 -> UMRAH + HAJJ_DAYS.filter { stay13 || it.day != 13 }
    else -> PACKING.map { Step(-1, it, "") }
}

/** Pebbles for Tamattu': 7 on the 10th, then 21 a day (7 for each of 3 pillars) on the 11th, 12th and, if you stay, the 13th. */
fun pebbles(stay13: Boolean): Int = 7 + 21 * (if (stay13) 3 else 2)

/** "1, 3, 5-8" -> {1, 3, 5, 6, 7, 8}. Each number must be from 1 to [max]. */
fun parseDone(text: String?, max: Int): Set<Int> {
    val parts = text.orEmpty().split(Regex("[,\\s]+")).filter { it.isNotEmpty() }
    val out = sortedSetOf<Int>()
    for (p in parts) {
        val m = Regex("""^(\d{1,3})(?:-(\d{1,3}))?$""").matchEntire(p)
            ?: fail("In Done, \"$p\" is not a step number. Write numbers like 1, 2, 5-8.")
        val a = m.groupValues[1].toInt(); val b = m.groupValues[2].ifEmpty { m.groupValues[1] }.toInt()
        if (b < a) fail("In Done, write the range $p from the smaller number, like $b-$a.")
        if (a < 1 || b > max) fail("In Done, step numbers go from 1 to $max; \"$p\" is outside that.")
        out.addAll(a..b)
    }
    return out
}

fun buildSpec() = AppSpec(
    title = "Hajj & Umrah Guide",
    tagline = "Rituals and checklist offline",
    fields = listOf(
        Field("mode", "Guide", FieldType.SELECT, MODES[0], MODES),
        Field("done", "Done (step numbers, like 1-4, 6)", FieldType.TEXT, "",
            help = "Tick off steps as you finish them; the next step is shown at the top."),
        Field("day8", "Date of 8 Dhul Hijjah (optional, YYYY-MM-DD)", FieldType.TEXT, "",
            help = "Enter it once the moon sighting is announced; the Hajj days then show their dates."),
        Field("stay13", "Staying in Mina for the 13th", FieldType.CHECK, "false"),
    ),
) { v ->
    val mode = MODES.indexOf(v["mode"]).coerceAtLeast(0)
    val stay13 = v["stay13"] == "true"
    val list = steps(mode, stay13)
    val done = parseDone(v["done"], list.size)
    val d8Raw = v["day8"].orEmpty().trim()
    val day8: LocalDate? = if (d8Raw.isEmpty()) null else Dates.parse(d8Raw, "the date of 8 Dhul Hijjah", minYear = 2000, maxYear = 2100)
    fun whenOf(s: Step) = when {
        s.day <= 0 -> if (mode == 2) "Before you go" else if (mode == 1 && s.title.startsWith("Farewell")) "Before leaving Makkah" else if (mode == 1) "Before 8 Dhul Hijjah" else "In order"
        day8 == null -> "${s.day} Dhul Hijjah" + if (s.at.isEmpty()) "" else ", ${s.at}"
        else -> "${s.day} Dhul Hijjah, ${Dates.long(day8.plusDays(s.day - 8L))}" + if (s.at.isEmpty()) "" else ", ${s.at}"
    }
    val next = list.indices.firstOrNull { (it + 1) !in done }
    val items = mutableListOf(
        "Progress" to "${done.size} of ${list.size} ${if (mode == 2) "items packed" else "steps done"}",
        "Next" to if (next == null) (if (mode == 2) "All packed." else "All steps done. May Allah accept it.") else "${next + 1}. ${list[next].title}",
    )
    if (mode != 2) items += "Essential (cannot be skipped or made up)" to list.withIndex().filter { it.value.essential }.joinToString(", ") { "${it.index + 1}" }
    if (mode == 1) {
        items += "Pebbles needed" to "${pebbles(stay13)}: 7 on the 10th, then 21 a day on the 11th and 12th" + if (stay13) " and 13th" else ""
        items += "Hajj days" to (day8?.let { "8 Dhul Hijjah is ${Dates.long(it)}; the Day of Arafah is ${Dates.long(it.plusDays(1))}" } ?: "Enter the date of 8 Dhul Hijjah to see them")
    }
    if (mode == 0) items += "Talbiyah" to TALBIYAH
    Output(
        items = items,
        columns = if (mode == 2) listOf("#", "Item", "Packed") else listOf("#", "When", "Step", "What to do", "Done"),
        rows = list.mapIndexed { i, s ->
            val tick = if ((i + 1) in done) "✓" else ""
            if (mode == 2) listOf("${i + 1}", s.title, tick)
            else listOf("${i + 1}", whenOf(s), s.title + if (s.essential) " (essential)" else "", s.how, tick)
        },
        note = if (mode == 2) "A general list; your group or the official Hajj scheme may give you more items or rules." else
            "Follows the order taught in common Hajj guides for Pakistani pilgrims (Hanafi notes where the schools differ) and the hadith named. " +
                "This is a short reminder, not a fatwa: learn the rites before you travel and ask your group's scholar about anything you miss or are unsure of, " +
                "as some missed steps need a sacrifice (dam). Hajj Ifrad and Qiran are not covered. Women in their monthly period may do every rite except Tawaf.",
    )
}
