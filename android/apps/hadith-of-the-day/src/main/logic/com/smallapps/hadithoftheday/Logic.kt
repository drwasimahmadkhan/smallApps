package com.smallapps.hadithoftheday

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate

/** [arabic] is given only for short sayings whose Arabic wording is well known; it is empty otherwise. */
data class Hadith(val no: Int, val topic: String, val text: String, val narrator: String, val ref: String, val arabic: String = "")

private class H(val topic: String, val text: String, val narrator: String, val ref: String, val arabic: String = "")

/**
 * Well-known sahih hadith from Sahih al-Bukhari and Sahih Muslim, many of them in an-Nawawi's Forty Hadith. Numbers are
 * the ones sunnah.com shows (Bukhari in the Fath al-Bari numbering, Muslim in the Abdul Baqi numbering), not the older
 * USC-MSA volume and book numbers. English is a plain translation close to the common ones; "(…)" marks a shortened text.
 */
private val RAW = listOf(
    H("Intentions",
        "Actions are only by intentions, and every person will have only what he intended. So whoever emigrated for Allah and His Messenger, " +
            "his emigration is for Allah and His Messenger; and whoever emigrated for some worldly gain or to marry a woman, his emigration is for what he emigrated for.",
        "Umar ibn al-Khattab", "Sahih al-Bukhari 1; Sahih Muslim 1907 (wording of an-Nawawi's Forty Hadith, no. 1)"),
    H("The five pillars",
        "Islam is built on five: testifying that there is no god but Allah and that Muhammad is the Messenger of Allah, establishing the prayer, " +
            "giving zakah, Hajj to the House, and fasting in Ramadan.",
        "Abdullah ibn Umar", "Sahih al-Bukhari 8; Sahih Muslim 16"),
    H("Islam, Iman and Ihsan",
        "(From the long hadith in which Jibril came asking questions:) Islam is that you testify that there is no god but Allah and that Muhammad is the Messenger of Allah, " +
            "establish the prayer, give zakah, fast Ramadan, and make Hajj to the House if you are able. Iman is that you believe in Allah, His angels, His Books, " +
            "His Messengers and the Last Day, and that you believe in the divine decree, its good and its bad. Ihsan is that you worship Allah as though you see Him, " +
            "and though you do not see Him, He surely sees you.",
        "Umar ibn al-Khattab", "Sahih Muslim 8"),
    H("Love for your brother",
        "None of you truly believes until he loves for his brother what he loves for himself.",
        "Anas ibn Malik", "Sahih al-Bukhari 13; Sahih Muslim 45",
        "لَا يُؤْمِنُ أَحَدُكُمْ حَتَّى يُحِبَّ لِأَخِيهِ مَا يُحِبُّ لِنَفْسِهِ"),
    H("Who is a Muslim",
        "A Muslim is the one from whose tongue and hand the Muslims are safe, and an emigrant is the one who leaves what Allah has forbidden.",
        "Abdullah ibn Amr", "Sahih al-Bukhari 10",
        "الْمُسْلِمُ مَنْ سَلِمَ الْمُسْلِمُونَ مِنْ لِسَانِهِ وَيَدِهِ، وَالْمُهَاجِرُ مَنْ هَجَرَ مَا نَهَى اللَّهُ عَنْهُ"),
    H("Speak good or stay silent",
        "Whoever believes in Allah and the Last Day, let him speak good or stay silent. Whoever believes in Allah and the Last Day, let him honour his neighbour. " +
            "And whoever believes in Allah and the Last Day, let him honour his guest.",
        "Abu Hurairah", "Sahih al-Bukhari 6018; Sahih Muslim 47 (wording of an-Nawawi's Forty Hadith, no. 15)"),
    H("Do not become angry",
        "A man said to the Prophet ﷺ: Advise me. He said: Do not become angry. The man asked again several times, and each time he said: Do not become angry.",
        "Abu Hurairah", "Sahih al-Bukhari 6116",
        "لَا تَغْضَبْ"),
    H("The religion is sincerity",
        "The religion is sincerity (naseehah). We said: To whom? He said: To Allah, to His Book, to His Messenger, and to the leaders of the Muslims and their common people.",
        "Tamim ad-Dari", "Sahih Muslim 55",
        "الدِّينُ النَّصِيحَةُ. قُلْنَا: لِمَنْ؟ قَالَ: لِلَّهِ وَلِكِتَابِهِ وَلِرَسُولِهِ وَلِأَئِمَّةِ الْمُسْلِمِينَ وَعَامَّتِهِمْ"),
    H("Changing a wrong",
        "Whoever of you sees a wrong, let him change it with his hand; if he is not able, then with his tongue; and if he is not able, then with his heart, and that is the weakest of faith.",
        "Abu Sa'id al-Khudri", "Sahih Muslim 49"),
    H("Brotherhood",
        "Do not envy one another, do not inflate prices against one another, do not hate one another, do not turn your backs on one another, and do not undercut one another in trade; " +
            "but be, O servants of Allah, brothers. A Muslim is the brother of a Muslim: he does not wrong him, abandon him, lie to him or look down on him. " +
            "Taqwa is here, and he pointed to his chest three times. It is evil enough for a person to look down on his Muslim brother. " +
            "All of a Muslim is sacred to another Muslim: his blood, his wealth and his honour.",
        "Abu Hurairah", "Sahih Muslim 2564"),
    H("Helping others",
        "(…) Whoever relieves a believer of one of the hardships of this world, Allah will relieve him of one of the hardships of the Day of Resurrection. " +
            "Whoever makes things easy for someone in difficulty, Allah will make things easy for him in this world and the Hereafter. " +
            "Whoever covers the faults of a Muslim, Allah will cover his faults in this world and the Hereafter. Allah helps His servant as long as the servant helps his brother. " +
            "Whoever takes a path seeking knowledge, Allah makes easy for him a path to Paradise. (…)",
        "Abu Hurairah", "Sahih Muslim 2699"),
    H("The lawful and the unlawful",
        "What is lawful is clear and what is unlawful is clear, and between them are doubtful matters that many people do not know. " +
            "Whoever avoids the doubtful matters has protected his religion and his honour. (…) Truly, in the body there is a piece of flesh: " +
            "if it is sound, the whole body is sound, and if it is corrupt, the whole body is corrupt. Truly, it is the heart.",
        "an-Nu'man ibn Bashir", "Sahih al-Bukhari 52; Sahih Muslim 1599"),
    H("Allah accepts only the good",
        "Allah is Good and accepts only what is good. (…)",
        "Abu Hurairah", "Sahih Muslim 1015"),
    H("Injustice is forbidden (hadith qudsi)",
        "Allah the Exalted said: O My servants, I have forbidden injustice for Myself and have made it forbidden among you, so do not wrong one another. " +
            "O My servants, all of you are astray except those I guide, so seek guidance from Me and I will guide you. (…)",
        "Abu Dharr al-Ghifari", "Sahih Muslim 2577"),
    H("Excellence in everything",
        "Allah has prescribed excellence (ihsan) in all things. So if you kill, kill well; and if you slaughter, slaughter well. " +
            "Let each of you sharpen his blade and spare suffering to the animal he slaughters.",
        "Shaddad ibn Aws", "Sahih Muslim 1955"),
    H("Charity every day",
        "Every joint of a person owes a charity every day the sun rises: to judge justly between two people is charity; to help a man with his mount, " +
            "lifting him onto it or lifting his luggage onto it, is charity; a good word is charity; every step you take to the prayer is charity; " +
            "and removing something harmful from the road is charity.",
        "Abu Hurairah", "Sahih al-Bukhari 2989; Sahih Muslim 1009"),
    H("Righteousness and sin",
        "Righteousness is good character, and sin is what wavers in your heart and you dislike people finding out about it.",
        "an-Nawwas ibn Sam'an", "Sahih Muslim 2553"),
    H("Believe, then be steadfast",
        "I said: O Messenger of Allah, tell me something about Islam that I will not need to ask anyone else about. He said: Say, I believe in Allah, and then be steadfast.",
        "Sufyan ibn Abdullah ath-Thaqafi", "Sahih Muslim 38"),
    H("Purity is half of faith",
        "Purity is half of faith. Alhamdulillah fills the scale, and SubhanAllah and Alhamdulillah fill what is between the heavens and the earth. " +
            "Prayer is light, charity is proof, patience is brightness, and the Qur'an is a proof for you or against you. (…)",
        "Abu Malik al-Ash'ari", "Sahih Muslim 223"),
    H("Drawing near to Allah (hadith qudsi)",
        "Allah said: Whoever shows enmity to a close friend of Mine, I have declared war on him. My servant does not draw near to Me with anything more beloved to Me " +
            "than what I have made obligatory on him, and My servant keeps drawing near to Me with voluntary deeds until I love him. (…)",
        "Abu Hurairah", "Sahih al-Bukhari 6502"),
    H("A stranger in this world",
        "The Messenger of Allah ﷺ took me by the shoulder and said: Be in this world as if you were a stranger or a traveller. " +
            "Ibn Umar used to say: In the evening do not wait for the morning, and in the morning do not wait for the evening; " +
            "take from your health for your sickness, and from your life for your death.",
        "Abdullah ibn Umar", "Sahih al-Bukhari 6416",
        "كُنْ فِي الدُّنْيَا كَأَنَّكَ غَرِيبٌ أَوْ عَابِرُ سَبِيلٍ"),
    H("Truthfulness",
        "Truthfulness leads to righteousness, and righteousness leads to Paradise. A man keeps telling the truth until he is recorded with Allah as truthful. " +
            "Lying leads to wickedness, and wickedness leads to the Fire. A man keeps lying until he is recorded with Allah as a liar.",
        "Abdullah ibn Mas'ud", "Sahih al-Bukhari 6094; Sahih Muslim 2607"),
    H("Learning the Qur'an",
        "The best of you are those who learn the Qur'an and teach it.",
        "Uthman ibn Affan", "Sahih al-Bukhari 5027",
        "خَيْرُكُمْ مَنْ تَعَلَّمَ الْقُرْآنَ وَعَلَّمَهُ"),
    H("True strength",
        "The strong person is not the one who overcomes others by wrestling; the strong person is the one who controls himself when he is angry.",
        "Abu Hurairah", "Sahih al-Bukhari 6114; Sahih Muslim 2609"),
    H("Charity, forgiveness and humility",
        "Charity does not decrease wealth. Allah increases a servant who forgives only in honour. And no one humbles himself for the sake of Allah except that Allah raises him.",
        "Abu Hurairah", "Sahih Muslim 2588"),
    H("Deeds that continue",
        "When a person dies, his deeds come to an end except for three: a continuing charity, knowledge that is benefited from, or a righteous child who prays for him.",
        "Abu Hurairah", "Sahih Muslim 1631"),
    H("The strong believer",
        "The strong believer is better and more beloved to Allah than the weak believer, while there is good in both. Strive for what benefits you, seek help from Allah " +
            "and do not give up. If something befalls you, do not say: If only I had done such-and-such. Rather say: Allah has decreed, and what He wills He does, " +
            "for \"if only\" opens the door to the work of Satan.",
        "Abu Hurairah", "Sahih Muslim 2664"),
    H("All of it is good",
        "How wonderful is the affair of the believer, for all of it is good, and that is for no one except the believer. If something good happens to him, he is thankful, " +
            "and that is good for him. If something harmful befalls him, he is patient, and that is good for him.",
        "Suhaib ar-Rumi", "Sahih Muslim 2999"),
    H("Remembering Allah",
        "The example of the one who remembers his Lord and the one who does not remember Him is like that of the living and the dead.",
        "Abu Musa al-Ash'ari", "Sahih al-Bukhari 6407"),
    H("Two words",
        "Two words are beloved to the Most Merciful, light on the tongue and heavy on the scale: SubhanAllahi wa bihamdihi, SubhanAllahil-Azim " +
            "(Glory be to Allah and praise be to Him; glory be to Allah the Magnificent).",
        "Abu Hurairah", "Sahih al-Bukhari 7563; Sahih Muslim 2694"),
    H("Like one body",
        "You see the believers, in their mercy, love and kindness to one another, like one body: when one part of it hurts, the rest of the body joins it in sleeplessness and fever.",
        "an-Nu'man ibn Bashir", "Sahih al-Bukhari 6011; Sahih Muslim 2586"),
    H("Meeting a brother's need",
        "A Muslim is the brother of a Muslim: he does not wrong him and does not hand him over to harm. Whoever meets his brother's need, Allah will meet his need. " +
            "Whoever relieves a Muslim of a hardship, Allah will relieve him of one of the hardships of the Day of Resurrection. " +
            "And whoever covers a Muslim's faults, Allah will cover his faults on the Day of Resurrection.",
        "Abdullah ibn Umar", "Sahih al-Bukhari 2442; Sahih Muslim 2580"),
    H("Spread the salam",
        "You will not enter Paradise until you believe, and you will not believe until you love one another. Shall I not tell you of something which, if you do it, " +
            "you will love one another? Spread the greeting of peace (salam) among yourselves.",
        "Abu Hurairah", "Sahih Muslim 54"),
    H("Do what you can",
        "What I have forbidden you, avoid; and what I have commanded you, do as much of it as you can. Those before you were destroyed only by their many questions " +
            "and their disagreeing with their prophets.",
        "Abu Hurairah", "Sahih al-Bukhari 7288; Sahih Muslim 1337 (wording of an-Nawawi's Forty Hadith, no. 9)"),
    H("Innovation is rejected",
        "Whoever introduces into this matter of ours something that is not part of it, it is rejected.",
        "Aishah", "Sahih al-Bukhari 2697; Sahih Muslim 1718"),
    H("Fasting and the tongue",
        "Whoever does not give up false speech and acting on it, Allah has no need of his giving up his food and drink.",
        "Abu Hurairah", "Sahih al-Bukhari 1903"),
    H("Fasting Ramadan",
        "Whoever fasts Ramadan out of faith and hoping for reward, his past sins will be forgiven.",
        "Abu Hurairah", "Sahih al-Bukhari 38; Sahih Muslim 760"),
    H("The religion is easy",
        "The religion is easy, and no one makes the religion too hard on himself except that it overcomes him. So keep to what is right, come as close to it as you can, " +
            "and be glad of good news. (…)",
        "Abu Hurairah", "Sahih al-Bukhari 39"),
    H("Make things easy",
        "Make things easy and do not make them difficult; give good news and do not drive people away.",
        "Anas ibn Malik", "Sahih al-Bukhari 69",
        "يَسِّرُوا وَلَا تُعَسِّرُوا، وَبَشِّرُوا وَلَا تُنَفِّرُوا"),
    H("A cheerful face",
        "Do not think little of any good deed, even meeting your brother with a cheerful face.",
        "Abu Dharr al-Ghifari", "Sahih Muslim 2626"),
    H("Manners of eating",
        "I was a boy in the care of the Messenger of Allah ﷺ and my hand used to wander about the dish. He said to me: Young man, say Bismillah, " +
            "eat with your right hand, and eat from what is in front of you.",
        "Umar ibn Abi Salamah", "Sahih al-Bukhari 5376; Sahih Muslim 2022"),
    H("Planting a tree",
        "No Muslim plants a tree or sows a crop and then a bird, a person or an animal eats from it, except that it is counted as charity for him.",
        "Anas ibn Malik", "Sahih al-Bukhari 2320; Sahih Muslim 1553"),
    H("Your mother",
        "A man came to the Messenger of Allah ﷺ and asked: Who among people most deserves my good companionship? He said: Your mother. He asked: Then who? " +
            "He said: Your mother. He asked: Then who? He said: Your mother. He asked: Then who? He said: Then your father.",
        "Abu Hurairah", "Sahih al-Bukhari 5971; Sahih Muslim 2548"),
    H("Mercy to people",
        "Allah does not show mercy to the one who does not show mercy to people.",
        "Jarir ibn Abdullah", "Sahih al-Bukhari 7376; Sahih Muslim 2319"),
    H("Glory be to Allah, a hundred times",
        "Whoever says SubhanAllahi wa bihamdihi (Glory be to Allah and praise be to Him) a hundred times in a day, his sins will be wiped away even if they are like the foam of the sea.",
        "Abu Hurairah", "Sahih al-Bukhari 6405; Sahih Muslim 2691"),
)

val HADITH: List<Hadith> = RAW.mapIndexed { i, h -> Hadith(i + 1, h.topic, h.text, h.narrator, h.ref, h.arabic) }

/** The same hadith for everyone on a date: the list in order, one a day, starting again after the last. */
fun hadithFor(d: LocalDate): Hadith = HADITH[Math.floorMod(d.toEpochDay(), HADITH.size.toLong()).toInt()]

/** Lower case, apostrophes dropped ("Mas'ud" -> "masud"), anything else that is not a letter or digit a space, so words never run together. */
/** A number must be a whole word ("1" finds Bukhari 1, not Bukhari 13); other words may be part of a word ("forgiv" finds forgive). */
private fun has(text: String, word: String) = if (word.all { it.isDigit() }) " $text ".contains(" $word ") else text.contains(word)

private fun latin(s: String) = s.lowercase().replace(Regex("['’‘ʿʾ]"), "").map { if (it.isLetterOrDigit()) it else ' ' }.joinToString("").trim()

/** Hadith whose topic, text, narrator or reference holds every word of [query]; a number alone picks that hadith. */
fun search(query: String?): List<Hadith> {
    val q = query.orEmpty().trim()
    if (q.isEmpty()) return HADITH
    if (q.length > 60) fail("Keep the search under 60 letters.")
    if (q.all { it.isDigit() }) {
        val n = Num.parseInt(q, "Hadith number", min = 1, max = HADITH.size)
        return listOf(HADITH[n - 1])
    }
    val words = q.split(Regex("\\s+")).map { latin(it) }.filter { it.isNotEmpty() }
    if (words.isEmpty()) fail("Search by a word like anger or neighbour, a narrator like Anas, a book like Muslim, or a hadith number.")
    return HADITH.filter { h -> latin("${h.topic} ${h.text} ${h.narrator} ${h.ref}").let { t -> words.all { has(t, it) } } }
}

/** Favourite hadith numbers typed as "1, 4, 23"; blank is none. */
fun parseFavourites(text: String?): Set<Int> {
    val parts = text.orEmpty().split(Regex("[,\\s]+")).filter { it.isNotEmpty() }
    if (parts.size > HADITH.size) fail("There are only ${HADITH.size} hadith; list each favourite once.")
    return parts.map { Num.parseInt(it, "the favourite \"$it\"", min = 1, max = HADITH.size) }.toSortedSet()
}

/** The favourites text with [no] added, or removed when it is already there. */
fun toggleFavourite(text: String?, no: Int): String {
    if (no !in 1..HADITH.size) fail("There is no hadith number $no.")
    val favs = parseFavourites(text).toMutableSet()
    if (!favs.remove(no)) favs.add(no)
    return favs.sorted().joinToString(", ")
}

/** The hadith of [date] as text to share. */
fun shareText(date: LocalDate): String {
    val h = hadithFor(date)
    return buildString {
        append("Hadith of the Day, ").append(Dates.long(date)).append("\n\n")
        if (h.arabic.isNotEmpty()) append(h.arabic).append("\n\n")
        append(h.text).append("\n\n")
        append("Narrated by ").append(h.narrator).append("\n")
        append("Source: ").append(h.ref).append(" (numbering as on sunnah.com)")
    }
}

const val LISTS_NEXT = "The next 7 days"
const val LISTS_SEARCH = "Search results"
const val LISTS_FAVS = "My favourites"
val LISTS = listOf(LISTS_NEXT, LISTS_SEARCH, LISTS_FAVS)

val SOURCES_NOTE = "All hadith are from Sahih al-Bukhari and Sahih Muslim, many of them also in an-Nawawi's Forty Hadith. " +
    "Reference numbers follow sunnah.com (Bukhari in the Fath al-Bari numbering, Muslim in the Abdul Baqi numbering), not the older USC-MSA volume and book numbers. " +
    "The English is a plain translation close to the common ones; (…) marks a shortened text, and Arabic is shown only for short sayings. " +
    "Everyone sees the same hadith on the same date: the ${HADITH.size} hadith go round in order."

private fun short(d: LocalDate, h: Hadith) = "${d.dayOfWeek.name.take(3).lowercase().replaceFirstChar { it.uppercase() }} ${d.dayOfMonth} ${d.month.name.take(3).lowercase().replaceFirstChar { it.uppercase() }}: ${h.topic}"

fun buildSpec() = AppSpec(
    title = "Hadith of the Day",
    tagline = "One hadith each day",
    fields = listOf(
        Field("date", "Date", FieldType.DATE, Dates.today(), help = "Use the buttons above to go to the previous or next day."),
        Field("list", "List below", FieldType.SELECT, LISTS_NEXT, LISTS),
        Field("search", "Search", FieldType.TEXT, "", help = "A word (anger, neighbour, charity), a narrator (Anas), a book (Muslim) or a hadith number."),
        Field("favs", "My favourites (hadith numbers)", FieldType.TEXT, "", help = "Filled in by the star button above, or type numbers like 1, 4, 23."),
    ),
) { v ->
    val date = Dates.parse(v["date"], "the date")
    val h = hadithFor(date)
    val favs = parseFavourites(v["favs"])
    val found = search(v["search"])
    val prev = date.minusDays(1)
    val next = date.plusDays(1)
    val rows = when (v["list"]) {
        LISTS_SEARCH -> found.map { listOf("${it.no}", it.topic, it.ref, if (it.no in favs) "★" else "") }
        LISTS_FAVS -> HADITH.filter { it.no in favs }.map { listOf("${it.no}", it.topic, it.ref, "★") }
        else -> (0L..6L).map { date.plusDays(it) }.map { d -> hadithFor(d).let { x -> listOf(d.toString(), x.topic, x.ref, if (x.no in favs) "★" else "") } }
    }
    Output(
        items = listOf(
            "Hadith of ${Dates.long(date)}" to "${h.no}. ${h.topic}",
            "Narrated by" to h.narrator,
            "Source" to h.ref,
            "Previous day" to short(prev, hadithFor(prev)),
            "Next day" to short(next, hadithFor(next)),
            "Favourites" to if (favs.isEmpty()) "None yet: tap ☆ above" else "${favs.size}: " + favs.joinToString(", "),
            "Search" to if (v["search"].isNullOrBlank()) "All ${HADITH.size} hadith" else "${found.size} of ${HADITH.size} match",
        ),
        text = shareText(date),
        columns = listOf(if (v["list"] == LISTS_NEXT || v["list"] !in LISTS) "Date" else "#", "Topic", "Source", "★"),
        rows = rows,
        note = SOURCES_NOTE,
    )
}
