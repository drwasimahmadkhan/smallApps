package com.smallapps.a99namesofallah

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

data class Name(val no: Int, val arabic: String, val name: String, val meaning: String)

/**
 * The 99 Names as in the widely recited list based on al-Tirmidhi (Jami' at-Tirmidhi, hadith 3507), with common English
 * meanings. Some copies of that hadith count "Allah" as the first name and have no separate Al-Ahad; the popular list below has Al-Ahad as 67.
 */
val NAMES = listOf(
    Name(1, "الرحمن", "Ar-Rahman", "The Most Gracious"),
    Name(2, "الرحيم", "Ar-Rahim", "The Most Merciful"),
    Name(3, "الملك", "Al-Malik", "The King, The Sovereign"),
    Name(4, "القدوس", "Al-Quddus", "The Most Holy, The Pure"),
    Name(5, "السلام", "As-Salam", "The Source of Peace"),
    Name(6, "المؤمن", "Al-Mu'min", "The Giver of Security and Faith"),
    Name(7, "المهيمن", "Al-Muhaymin", "The Guardian, The Overseer"),
    Name(8, "العزيز", "Al-Aziz", "The Almighty"),
    Name(9, "الجبار", "Al-Jabbar", "The Compeller"),
    Name(10, "المتكبر", "Al-Mutakabbir", "The Supreme in Greatness"),
    Name(11, "الخالق", "Al-Khaliq", "The Creator"),
    Name(12, "البارئ", "Al-Bari", "The Maker, The Producer"),
    Name(13, "المصور", "Al-Musawwir", "The Fashioner of Forms"),
    Name(14, "الغفار", "Al-Ghaffar", "The Ever-Forgiving"),
    Name(15, "القهار", "Al-Qahhar", "The Subduer, The All-Prevailing"),
    Name(16, "الوهاب", "Al-Wahhab", "The Bestower"),
    Name(17, "الرزاق", "Ar-Razzaq", "The Provider"),
    Name(18, "الفتاح", "Al-Fattah", "The Opener, The Judge"),
    Name(19, "العليم", "Al-Alim", "The All-Knowing"),
    Name(20, "القابض", "Al-Qabid", "The Withholder, The Constrictor"),
    Name(21, "الباسط", "Al-Basit", "The Extender, The Expander"),
    Name(22, "الخافض", "Al-Khafid", "The Abaser"),
    Name(23, "الرافع", "Ar-Rafi", "The Exalter"),
    Name(24, "المعز", "Al-Mu'izz", "The Giver of Honour"),
    Name(25, "المذل", "Al-Mudhill", "The Giver of Humiliation"),
    Name(26, "السميع", "As-Sami", "The All-Hearing"),
    Name(27, "البصير", "Al-Basir", "The All-Seeing"),
    Name(28, "الحكم", "Al-Hakam", "The Judge"),
    Name(29, "العدل", "Al-Adl", "The Utterly Just"),
    Name(30, "اللطيف", "Al-Latif", "The Subtle, The Most Gentle"),
    Name(31, "الخبير", "Al-Khabir", "The All-Aware"),
    Name(32, "الحليم", "Al-Halim", "The Forbearing"),
    Name(33, "العظيم", "Al-Azim", "The Magnificent"),
    Name(34, "الغفور", "Al-Ghafur", "The All-Forgiving"),
    Name(35, "الشكور", "Ash-Shakur", "The Most Appreciative"),
    Name(36, "العلي", "Al-Ali", "The Most High"),
    Name(37, "الكبير", "Al-Kabir", "The Most Great"),
    Name(38, "الحفيظ", "Al-Hafiz", "The Preserver"),
    Name(39, "المقيت", "Al-Muqit", "The Nourisher, The Sustainer"),
    Name(40, "الحسيب", "Al-Hasib", "The Reckoner, The Sufficient"),
    Name(41, "الجليل", "Al-Jalil", "The Majestic"),
    Name(42, "الكريم", "Al-Karim", "The Most Generous"),
    Name(43, "الرقيب", "Ar-Raqib", "The Watchful"),
    Name(44, "المجيب", "Al-Mujib", "The Responsive, The Answerer of Prayers"),
    Name(45, "الواسع", "Al-Wasi", "The All-Encompassing"),
    Name(46, "الحكيم", "Al-Hakim", "The All-Wise"),
    Name(47, "الودود", "Al-Wadud", "The Most Loving"),
    Name(48, "المجيد", "Al-Majeed", "The Most Glorious"),
    Name(49, "الباعث", "Al-Ba'ith", "The Resurrector"),
    Name(50, "الشهيد", "Ash-Shahid", "The Witness"),
    Name(51, "الحق", "Al-Haqq", "The Truth"),
    Name(52, "الوكيل", "Al-Wakil", "The Trustee, The Disposer of Affairs"),
    Name(53, "القوي", "Al-Qawiyy", "The All-Strong"),
    Name(54, "المتين", "Al-Matin", "The Firm"),
    Name(55, "الولي", "Al-Waliyy", "The Protecting Friend"),
    Name(56, "الحميد", "Al-Hamid", "The Praiseworthy"),
    Name(57, "المحصي", "Al-Muhsi", "The Counter of All"),
    Name(58, "المبدئ", "Al-Mubdi", "The Originator"),
    Name(59, "المعيد", "Al-Mu'id", "The Restorer"),
    Name(60, "المحيي", "Al-Muhyi", "The Giver of Life"),
    Name(61, "المميت", "Al-Mumit", "The Bringer of Death"),
    Name(62, "الحي", "Al-Hayy", "The Ever-Living"),
    Name(63, "القيوم", "Al-Qayyum", "The Self-Subsisting Sustainer of All"),
    Name(64, "الواجد", "Al-Wajid", "The Finder, The Perceiver"),
    Name(65, "الماجد", "Al-Maajid", "The Noble, The Illustrious"),
    Name(66, "الواحد", "Al-Wahid", "The One"),
    Name(67, "الأحد", "Al-Ahad", "The Unique, The Only One"),
    Name(68, "الصمد", "As-Samad", "The Eternal Refuge, on whom all depend"),
    Name(69, "القادر", "Al-Qadir", "The All-Able"),
    Name(70, "المقتدر", "Al-Muqtadir", "The All-Determiner, The Powerful"),
    Name(71, "المقدم", "Al-Muqaddim", "The Expediter, who brings forward"),
    Name(72, "المؤخر", "Al-Mu'akhkhir", "The Delayer, who puts back"),
    Name(73, "الأول", "Al-Awwal", "The First"),
    Name(74, "الآخر", "Al-Akhir", "The Last"),
    Name(75, "الظاهر", "Az-Zahir", "The Manifest"),
    Name(76, "الباطن", "Al-Batin", "The Hidden"),
    Name(77, "الوالي", "Al-Wali", "The Governor, The Patron"),
    Name(78, "المتعالي", "Al-Muta'ali", "The Most Exalted"),
    Name(79, "البر", "Al-Barr", "The Source of All Goodness"),
    Name(80, "التواب", "At-Tawwab", "The Ever-Accepter of Repentance"),
    Name(81, "المنتقم", "Al-Muntaqim", "The Avenger"),
    Name(82, "العفو", "Al-Afuww", "The Pardoner"),
    Name(83, "الرءوف", "Ar-Ra'uf", "The Most Kind"),
    Name(84, "مالك الملك", "Malik-ul-Mulk", "The Owner of All Sovereignty"),
    Name(85, "ذو الجلال والإكرام", "Dhul-Jalali wal-Ikram", "The Lord of Majesty and Generosity"),
    Name(86, "المقسط", "Al-Muqsit", "The Equitable"),
    Name(87, "الجامع", "Al-Jami", "The Gatherer"),
    Name(88, "الغني", "Al-Ghaniyy", "The Self-Sufficient, The Rich"),
    Name(89, "المغني", "Al-Mughni", "The Enricher"),
    Name(90, "المانع", "Al-Mani", "The Preventer, The Withholder"),
    Name(91, "الضار", "Ad-Darr", "The Distresser"),
    Name(92, "النافع", "An-Nafi", "The Benefactor"),
    Name(93, "النور", "An-Nur", "The Light"),
    Name(94, "الهادي", "Al-Hadi", "The Guide"),
    Name(95, "البديع", "Al-Badi", "The Incomparable Originator"),
    Name(96, "الباقي", "Al-Baqi", "The Everlasting"),
    Name(97, "الوارث", "Al-Warith", "The Inheritor"),
    Name(98, "الرشيد", "Ar-Rashid", "The Guide to the Right Path"),
    Name(99, "الصبور", "As-Sabur", "The Most Patient"),
)

private val ARTICLE = Regex("""^\s*(al|ar|as|ash|ad|an|at|az|adh)[-\s'’]+""", RegexOption.IGNORE_CASE)

/** Letters and digits only, lower case, without a leading "Al-": "Al-Mu'min" -> "mumin". */
fun key(s: String) = s.replace(ARTICLE, "").lowercase().filter { it.isLetterOrDigit() }

/** Names whose number, Arabic, transliteration or meaning matches [query]; all names when it is empty. */
fun search(query: String): List<Name> {
    val q = query.trim()
    if (q.isEmpty()) return NAMES
    if (q.length > 60) fail("Keep the search under 60 letters.")
    if (q.all { it.isDigit() }) {
        val n = Num.parseInt(q, "Name number", min = 1, max = 99)
        return listOf(NAMES[n - 1])
    }
    val k = key(q)
    if (k.isEmpty()) fail("Search by a number (1 to 99), a name like Rahman, or a word in the meaning like forgiving.")
    val arabic = q.removePrefix("ال").ifEmpty { q }
    return NAMES.filter { n -> key(n.name).contains(k) || n.meaning.lowercase().contains(q.lowercase()) || n.arabic.contains(arabic) }
}

/** One name for each day, cycling through all 99 in order. */
fun nameOfTheDay(d: java.time.LocalDate) = NAMES[Math.floorMod(d.toEpochDay(), 99L).toInt()]

fun buildSpec() = AppSpec(
    title = "99 Names of Allah",
    tagline = "Names with meanings",
    fields = listOf(
        Field("search", "Search", FieldType.TEXT, "", help = "A number (1 to 99), a name like Rahman, a word of the meaning like forgiving, or Arabic."),
        Field("from", "Show from number", default = "1"),
        Field("to", "Show to number", default = "99"),
        Field("learned", "Names I have learned by heart (in order)", default = "0", help = "Raise it as you memorise them; 0 to start."),
        Field("date", "Date for the name of the day", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val from = Num.parseInt(v["from"], "Show from", min = 1, max = 99)
    val to = Num.parseInt(v["to"], "Show to", min = 1, max = 99)
    if (to < from) fail("\"Show to\" ($to) must not be below \"Show from\" ($from).")
    val learned = Num.parseInt(v["learned"]?.ifBlank { "0" }, "Names learned", min = 0, max = 99)
    val day = nameOfTheDay(Dates.parse(v["date"], "Date"))
    val found = search(v["search"].orEmpty()).filter { it.no in from..to }
    val next = NAMES.getOrNull(learned)
    Output(
        items = listOf(
            "Showing" to if (found.isEmpty()) "No name matches. Try another spelling, like Raheem or Rahim." else "${found.size} of 99",
            "Name of the day" to "${day.no}. ${day.name} (${day.arabic}): ${day.meaning}",
            "Learned by heart" to "$learned of 99 (${Num.pct(learned * 100.0 / 99, 0)})",
            "Next to learn" to (next?.let { "${it.no}. ${it.name} (${it.arabic}): ${it.meaning}" } ?: "All 99 learned. MashaAllah!"),
        ),
        columns = listOf("#", "Arabic", "Name", "Meaning", "Learned"),
        rows = found.map { listOf("${it.no}", it.arabic, it.name, it.meaning, if (it.no <= learned) "Yes" else "") },
        note = "Names and order follow the widely recited list based on the narration of al-Tirmidhi (Jami' at-Tirmidhi, hadith 3507). " +
            "Copies of that narration differ slightly: some count the name Allah itself and do not list Al-Ahad (67) separately. " +
            "Meanings are common English renderings; translators word them differently, and scholars note that Allah's names are not limited to these 99.",
    )
}
