package com.smallapps.phrasebook

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

/** One phrase: English, Urdu (script and Roman), Arabic (Modern Standard, script and a simple pronunciation). */
data class Phrase(val cat: String, val en: String, val ur: String, val urSay: String, val ar: String, val arSay: String)

val CATS = listOf("Basics", "Directions", "Transport", "Hotel", "Food", "Shopping", "Health and emergency")

// Arabic is Modern Standard Arabic, which is understood across the Gulf; where Arabic changes with
// the listener, the form for speaking to a man is given (to a woman: min fadliki, kayfa haaluki).
val PHRASES = listOf(
    Phrase("Basics", "Hello (peace be upon you)", "السلام علیکم", "Assalam-o-alaikum", "السلام عليكم", "as-salaamu alaykum"),
    Phrase("Basics", "Reply to hello", "وعلیکم السلام", "Wa-alaikum-assalam", "وعليكم السلام", "wa alaykum as-salaam"),
    Phrase("Basics", "Thank you", "شکریہ", "Shukriya", "شكراً", "shukran"),
    Phrase("Basics", "Please", "براہ کرم", "Barah-e-karam", "من فضلك", "min fadlak"),
    Phrase("Basics", "Yes / No", "جی ہاں / جی نہیں", "Ji haan / Ji nahin", "نعم / لا", "na'am / laa"),
    Phrase("Basics", "Excuse me", "معاف کیجیے", "Maaf kijiye", "لو سمحت", "law samaht"),
    Phrase("Basics", "I don't understand", "میں نہیں سمجھا", "Main nahin samjha (a woman says samjhi)", "لا أفهم", "laa afham"),
    Phrase("Basics", "Do you speak English?", "کیا آپ انگریزی بولتے ہیں؟", "Kya aap angrezi bolte hain?", "هل تتكلم الإنجليزية؟", "hal tatakallam al-ingleeziyya?"),
    Phrase("Basics", "What is your name?", "آپ کا نام کیا ہے؟", "Aap ka naam kya hai?", "ما اسمك؟", "ma ismuka?"),
    Phrase("Basics", "My name is ...", "میرا نام ... ہے", "Mera naam ... hai", "اسمي ...", "ismee ..."),
    Phrase("Basics", "How are you?", "آپ کیسے ہیں؟", "Aap kaise hain?", "كيف حالك؟", "kayfa haaluka?"),
    Phrase("Basics", "Goodbye", "خدا حافظ", "Khuda hafiz", "مع السلامة", "ma'a as-salaama"),
    Phrase("Directions", "Where is the toilet?", "واش روم کہاں ہے؟", "Washroom kahan hai?", "أين الحمام؟", "ayna al-hammaam?"),
    Phrase("Directions", "Where is the mosque?", "مسجد کہاں ہے؟", "Masjid kahan hai?", "أين المسجد؟", "ayna al-masjid?"),
    Phrase("Directions", "Left / Right", "بائیں / دائیں", "Baayen / Daayen", "يسار / يمين", "yasaar / yameen"),
    Phrase("Directions", "Straight ahead", "سیدھا", "Seedha", "إلى الأمام", "ila al-amaam"),
    Phrase("Directions", "How far is it?", "یہ کتنی دور ہے؟", "Yeh kitni door hai?", "كم يبعد؟", "kam yab'ud?"),
    Phrase("Directions", "I am lost", "میں راستہ بھول گیا ہوں", "Main rasta bhool gaya hoon (a woman says gayi)", "أنا تائه", "ana taa'ih (a woman says taa'iha)"),
    Phrase("Transport", "Take me to this address", "مجھے اس پتے پر لے چلیں", "Mujhe is pate par le chalein", "خذني إلى هذا العنوان", "khudhnee ila haadha al-'unwaan"),
    Phrase("Transport", "How much is the fare?", "کرایہ کتنا ہے؟", "Kiraya kitna hai?", "كم الأجرة؟", "kam al-ujra?"),
    Phrase("Transport", "Stop here, please", "یہاں روک دیں", "Yahan rok dein", "توقف هنا من فضلك", "tawaqqaf huna min fadlak"),
    Phrase("Transport", "Where is the airport?", "ایئرپورٹ کہاں ہے؟", "Airport kahan hai?", "أين المطار؟", "ayna al-mataar?"),
    Phrase("Hotel", "I have a booking", "میری بکنگ ہے", "Meri booking hai", "عندي حجز", "'indee hajz"),
    Phrase("Hotel", "Is there a room?", "کیا کمرہ ملے گا؟", "Kya kamra milega?", "هل توجد غرفة؟", "hal tujad ghurfa?"),
    Phrase("Hotel", "What is the Wi-Fi password?", "وائی فائی کا پاس ورڈ کیا ہے؟", "Wi-Fi ka password kya hai?", "ما كلمة سر الواي فاي؟", "ma kalimat sirr al-wai fai?"),
    Phrase("Food", "Water, please", "پانی دیجیے", "Paani dijiye", "ماء من فضلك", "maa' min fadlak"),
    Phrase("Food", "The bill, please", "بل لے آئیں", "Bill le aayein", "الحساب من فضلك", "al-hisaab min fadlak"),
    Phrase("Food", "Is this halal?", "کیا یہ حلال ہے؟", "Kya yeh halal hai?", "هل هذا حلال؟", "hal haadha halaal?"),
    Phrase("Food", "Not spicy, please", "مرچ کم رکھیں", "Mirch kam rakhein", "بدون فلفل حار من فضلك", "bidoon filfil haarr min fadlak"),
    Phrase("Food", "I am vegetarian", "میں سبزی خور ہوں", "Main sabzi khor hoon", "أنا نباتي", "ana nabaati (a woman says nabaatiyya)"),
    Phrase("Shopping", "How much is this?", "یہ کتنے کا ہے؟", "Yeh kitne ka hai?", "بكم هذا؟", "bikam haadha?"),
    Phrase("Shopping", "Too expensive", "بہت مہنگا ہے", "Bohat mehnga hai", "غالي جداً", "ghaali jiddan"),
    Phrase("Shopping", "Can you lower the price?", "کچھ کم کر دیں", "Kuch kam kar dein", "هل يمكن تخفيض السعر؟", "hal yumkin takhfeed as-si'r?"),
    Phrase("Shopping", "Do you take cards?", "کیا کارڈ چلتا ہے؟", "Kya card chalta hai?", "هل تقبلون البطاقة؟", "hal taqbaloon al-bitaaqa?"),
    Phrase("Health and emergency", "Help!", "مدد!", "Madad!", "النجدة!", "an-najda!"),
    Phrase("Health and emergency", "Call an ambulance", "ایمبولینس بلائیں", "Ambulance bulaayein", "اتصل بالإسعاف", "ittasil bil-is'aaf"),
    Phrase("Health and emergency", "Call the police", "پولیس کو بلائیں", "Police ko bulaayein", "اتصل بالشرطة", "ittasil bish-shurta"),
    Phrase("Health and emergency", "I need a doctor", "مجھے ڈاکٹر چاہیے", "Mujhe doctor chahiye", "أحتاج إلى طبيب", "ahtaaj ila tabeeb"),
    Phrase("Health and emergency", "Where is the hospital?", "ہسپتال کہاں ہے؟", "Hospital kahan hai?", "أين المستشفى؟", "ayna al-mustashfa?"),
    Phrase("Health and emergency", "Where is the pharmacy?", "میڈیکل سٹور کہاں ہے؟", "Medical store kahan hai?", "أين الصيدلية؟", "ayna as-saydaliyya?"),
    Phrase("Health and emergency", "I am allergic to ...", "مجھے ... سے الرجی ہے", "Mujhe ... se allergy hai", "عندي حساسية من ...", "'indee hassaasiyya min ..."),
)

val LANGS = listOf("Arabic (Saudi Arabia, UAE, Gulf)", "Urdu (Pakistan)")

/** "English = phrase = how to say it" (the last part is optional). */
fun parseMine(text: String?, arabic: Boolean): List<Phrase> =
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = line.split("=").map { it.trim() }
        if (p.size !in 2..3 || p[0].isEmpty() || p[1].isEmpty()) fail("My phrases, line ${i + 1}: write English = phrase = how to say it, like \"Fresh juice = عصير طازج = aseer taazaj\".")
        if (p[0].length > 200 || p[1].length > 200) fail("My phrases, line ${i + 1} is too long (200 letters at most each part).")
        val say = p.getOrElse(2) { "" }
        if (arabic) Phrase("Mine", p[0], "", "", p[1], say) else Phrase("Mine", p[0], p[1], say, "", "")
    }.also { if (it.size > 200) fail("Keep 200 of your own phrases or fewer.") }

fun buildSpec() = AppSpec(
    title = "Phrasebook",
    tagline = "Useful phrases offline",
    fields = listOf(
        Field("lang", "Language", FieldType.SELECT, LANGS[0], LANGS),
        Field("cat", "Topic", FieldType.SELECT, "All", listOf("All") + CATS + "My phrases"),
        Field("search", "Find (English or how to say it)", FieldType.TEXT, ""),
        Field("show", "Show phrase number big", default = "1", help = "Turn the phone round and show it to the person you are talking to."),
        Field("mine", "My phrases (for the language above): English = phrase = how to say it", FieldType.MULTILINE, "",
            help = "Add phrases you learn, like: Fresh juice = عصير طازج = aseer taazaj"),
    ),
) { v ->
    val arabic = v["lang"] != LANGS[1]
    val all = PHRASES + parseMine(v["mine"], arabic)
    val cat = v["cat"] ?: "All"
    val q = v["search"].orEmpty().trim()
    fun script(p: Phrase) = if (arabic) p.ar else p.ur
    fun say(p: Phrase) = if (arabic) p.arSay else p.urSay
    val numbered = all.mapIndexed { i, p -> i + 1 to p }
    val shown = numbered.filter { (_, p) -> cat == "All" || p.cat == cat || (cat == "My phrases" && p.cat == "Mine") }
        .filter { (_, p) -> q.isEmpty() || p.en.contains(q, true) || say(p).contains(q, true) || script(p).contains(q) }
    if (shown.isEmpty()) fail(if (q.isNotEmpty()) "No phrase in this topic has \"$q\". Try another word or set Topic to All." else "You have not added your own phrases yet. Add them in the last box.")
    val n = Num.parseInt(v["show"], "Phrase number", min = 1, max = all.size)
    val big = all[n - 1]
    Output(
        items = listOf(
            "#$n ${big.en}" to script(big),
            "Say it" to say(big).ifEmpty { "—" },
            "Phrases here" to "${shown.size} of ${all.size}" + if (all.size > PHRASES.size) " (${all.size - PHRASES.size} of your own)" else "",
        ),
        columns = listOf("#", "English", if (arabic) "Arabic" else "Urdu", "Say it"),
        rows = shown.map { (i, p) -> listOf("$i", p.en, script(p), say(p)) },
        note = if (arabic) "Arabic here is Modern Standard Arabic, understood across the Gulf; people will often answer in their local dialect. Where Arabic changes for a man or a woman, the form for speaking to a man is shown. 'Say it' is a simple guide; ' marks a sound made in the throat."
        else "Urdu as spoken in Pakistan. Where Urdu changes for a man or a woman speaker, the man's form is shown and the other is noted.",
    )
}
