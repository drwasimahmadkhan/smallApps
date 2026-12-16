package com.smallapps.englishtourdudictionaryoffline

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Output
import com.smallapps.common.fail

/** One headword: English, part of speech, Urdu script, and Roman Urdu to help say it. */
data class Word(val en: String, val type: String, val ur: String, val say: String, val mine: Boolean = false)

// Everyday Pakistani Urdu for common English words. Where Urdu has two usual words, both are given.
private const val DATA = """
water|noun|پانی|paani
food|noun|کھانا|khaana
bread|noun|روٹی|roti
rice|noun|چاول|chaawal
milk|noun|دودھ|doodh
tea|noun|چائے|chaai
sugar|noun|چینی|cheeni
salt|noun|نمک|namak
meat|noun|گوشت|gosht
fish|noun|مچھلی|machhli
egg|noun|انڈا|anda
fruit|noun|پھل|phal
apple|noun|سیب|saib
mango|noun|آم|aam
banana|noun|کیلا|kela
orange|noun|مالٹا / سنگترہ|maalta / sangtara
vegetable|noun|سبزی|sabzi
onion|noun|پیاز|pyaaz
potato|noun|آلو|aaloo
tomato|noun|ٹماٹر|tamaatar
lentils|noun|دال|daal
house|noun|گھر|ghar
room|noun|کمرہ|kamra
door|noun|دروازہ|darwaaza
window|noun|کھڑکی|khirki
roof|noun|چھت|chhat
wall|noun|دیوار|deewaar
bed|noun|بستر / پلنگ|bistar / palang
chair|noun|کرسی|kursi
table|noun|میز|mez
book|noun|کتاب|kitaab
pen|noun|قلم|qalam
paper|noun|کاغذ|kaaghaz
school|noun|اسکول|school
teacher|noun|استاد|ustaad
student|noun|طالب علم|taalib-e-ilm
friend|noun|دوست|dost
mother|noun|ماں / امی|maan / ammi
father|noun|باپ / ابو|baap / abbu
brother|noun|بھائی|bhaai
sister|noun|بہن|behan
son|noun|بیٹا|beta
daughter|noun|بیٹی|beti
child|noun|بچہ|bachcha
man|noun|آدمی / مرد|aadmi / mard
woman|noun|عورت|aurat
family|noun|خاندان|khaandaan
husband|noun|شوہر|shohar
wife|noun|بیوی|biwi
grandfather|noun|دادا / نانا|daada (father's father) / naana (mother's father)
grandmother|noun|دادی / نانی|daadi (father's mother) / naani (mother's mother)
name|noun|نام|naam
day|noun|دن|din
night|noun|رات|raat
morning|noun|صبح|subah
evening|noun|شام|shaam
week|noun|ہفتہ|hafta
month|noun|مہینہ|maheena
year|noun|سال|saal
today|adverb|آج|aaj
tomorrow|adverb|کل (آنے والا)|kal (the coming one)
yesterday|adverb|کل (گزرا ہوا)|kal (the one gone by)
time|noun|وقت|waqt
hour|noun|گھنٹہ|ghanta
minute|noun|منٹ|minat
sun|noun|سورج|sooraj
moon|noun|چاند|chaand
star|noun|ستارہ|sitaara
sky|noun|آسمان|aasmaan
rain|noun|بارش|baarish
wind|noun|ہوا|hawa
fire|noun|آگ|aag
earth|noun|زمین|zameen
tree|noun|درخت|darakht
flower|noun|پھول|phool
river|noun|دریا|darya
mountain|noun|پہاڑ|pahaar
sea|noun|سمندر|samandar
road|noun|سڑک|sarak
city|noun|شہر|shehar
village|noun|گاؤں|gaaon
country|noun|ملک|mulk
market|noun|بازار|bazaar
shop|noun|دکان|dukaan
money|noun|پیسہ|paisa
price|noun|قیمت|qeemat
work|noun|کام|kaam
office|noun|دفتر|daftar
doctor|noun|ڈاکٹر|doctor
medicine|noun|دوا|dawa
hospital|noun|ہسپتال|haspataal
body|noun|جسم|jism
head|noun|سر|sar
eye|noun|آنکھ|aankh
ear|noun|کان|kaan
nose|noun|ناک|naak
mouth|noun|منہ|munh
hand|noun|ہاتھ|haath
foot|noun|پاؤں|paaon
heart|noun|دل|dil
blood|noun|خون|khoon
health|noun|صحت|sehat
car|noun|گاڑی|gaari
train|noun|ریل گاڑی|rail gaari
bus|noun|بس|bus
aeroplane|noun|ہوائی جہاز|hawaai jahaaz
ship|noun|بحری جہاز|bahri jahaaz
animal|noun|جانور|jaanwar
dog|noun|کتا|kutta
cat|noun|بلی|billi
cow|noun|گائے|gaaye
goat|noun|بکری|bakri
horse|noun|گھوڑا|ghora
bird|noun|پرندہ|parinda
chicken|noun|مرغی|murghi
clothes|noun|کپڑے|kapre
shoe|noun|جوتا|joota
colour|noun|رنگ|rang
language|noun|زبان|zabaan
word|noun|لفظ|lafz
question|noun|سوال|sawaal
answer|noun|جواب|jawaab
news|noun|خبر|khabar
letter|noun|خط|khat
love|noun|محبت / پیار|mohabbat / pyaar
happiness|noun|خوشی|khushi
sorrow|noun|غم|gham
fear|noun|ڈر / خوف|dar / khauf
truth|noun|سچ|sach
lie|noun|جھوٹ|jhoot
peace|noun|امن / سکون|aman / sukoon
war|noun|جنگ|jang
help|noun|مدد|madad
problem|noun|مسئلہ|masla
idea|noun|خیال|khayaal
life|noun|زندگی|zindagi
death|noun|موت|maut
world|noun|دنیا|duniya
people|noun|لوگ|log
government|noun|حکومت|hukoomat
law|noun|قانون|qaanoon
mosque|noun|مسجد|masjid
prayer|noun|نماز / دعا|namaaz (the five daily prayers) / dua (asking Allah)
knowledge|noun|علم|ilm
go|verb|جانا|jaana
come|verb|آنا|aana
eat|verb|کھانا|khaana
drink|verb|پینا|peena
sleep|verb|سونا|sona
wake up|verb|جاگنا|jaagna
sit|verb|بیٹھنا|baithna
stand|verb|کھڑا ہونا|khara hona
walk|verb|چلنا|chalna
run|verb|دوڑنا|daurna
see|verb|دیکھنا|dekhna
hear|verb|سننا|sunna
speak|verb|بولنا|bolna
say|verb|کہنا|kehna
read|verb|پڑھنا|parhna
write|verb|لکھنا|likhna
learn|verb|سیکھنا|seekhna
teach|verb|پڑھانا / سکھانا|parhaana / sikhaana
understand|verb|سمجھنا|samajhna
know|verb|جاننا|jaanna
think|verb|سوچنا|sochna
give|verb|دینا|dena
take|verb|لینا|lena
buy|verb|خریدنا|khareedna
sell|verb|بیچنا|bechna
open|verb|کھولنا|kholna
close|verb|بند کرنا|band karna
make|verb|بنانا|banaana
do|verb|کرنا|karna
play|verb|کھیلنا|khelna
cook|verb|پکانا|pakaana
wash|verb|دھونا|dhona
call|verb|بلانا / فون کرنا|bulaana / phone karna
ask|verb|پوچھنا|poochhna
tell|verb|بتانا|bataana
wait|verb|انتظار کرنا|intezaar karna
search|verb|ڈھونڈنا|dhoondna
forget|verb|بھولنا|bhoolna
remember|verb|یاد رکھنا|yaad rakhna
want|verb|چاہنا|chaahna
live|verb|رہنا|rehna
die|verb|مرنا|marna
laugh|verb|ہنسنا|hansna
cry|verb|رونا|rona
good|adjective|اچھا|achchha
bad|adjective|برا|bura
big|adjective|بڑا|bara
small|adjective|چھوٹا|chhota
new|adjective|نیا|naya
old|adjective|پرانا / بوڑھا|puraana (things) / boorha (people)
hot|adjective|گرم|garam
cold|adjective|ٹھنڈا|thanda
beautiful|adjective|خوبصورت|khoobsurat
clean|adjective|صاف|saaf
dirty|adjective|گندا|ganda
easy|adjective|آسان|aasaan
difficult|adjective|مشکل|mushkil
fast|adjective|تیز|tez
slow|adjective|آہستہ|aahista
happy|adjective|خوش|khush
sad|adjective|اداس|udaas
hungry|adjective|بھوکا|bhooka
thirsty|adjective|پیاسا|pyaasa
tired|adjective|تھکا ہوا|thaka hua
sick|adjective|بیمار|beemaar
rich|adjective|امیر|ameer
poor|adjective|غریب|ghareeb
strong|adjective|مضبوط / طاقتور|mazboot / taaqatwar
weak|adjective|کمزور|kamzor
long|adjective|لمبا|lamba
right|adjective|صحیح / دایاں|saheeh (correct) / daayaan (side)
wrong|adjective|غلط|ghalat
sweet|adjective|میٹھا|meetha
bitter|adjective|کڑوا|karwa
expensive|adjective|مہنگا|mehnga
cheap|adjective|سستا|sasta
empty|adjective|خالی|khaali
full|adjective|بھرا ہوا|bhara hua
red|adjective|لال / سرخ|laal / surkh
green|adjective|ہرا / سبز|hara / sabz
blue|adjective|نیلا|neela
yellow|adjective|پیلا|peela
white|adjective|سفید|safed
black|adjective|کالا / سیاہ|kaala / siyaah
near|adverb|قریب / نزدیک|qareeb / nazdeek
far|adverb|دور|door
here|adverb|یہاں|yahan
there|adverb|وہاں|wahan
now|adverb|اب|ab
always|adverb|ہمیشہ|hamesha
never|adverb|کبھی نہیں|kabhi nahin
yes|other|ہاں / جی|haan / ji
no|other|نہیں|nahin
please|other|براہ کرم|barah-e-karam
thank you|other|شکریہ|shukriya
sorry|other|معاف کیجیے|maaf kijiye
what|question|کیا|kya
who|question|کون|kaun
where|question|کہاں|kahan
when|question|کب|kab
why|question|کیوں|kyun
how|question|کیسے|kaise
how much|question|کتنا|kitna
and|other|اور|aur
or|other|یا|ya
but|other|لیکن|lekin
with|other|کے ساتھ|ke saath
without|other|کے بغیر|ke baghair
I|pronoun|میں|main
you|pronoun|آپ / تم|aap (polite) / tum
he|pronoun|وہ|woh
she|pronoun|وہ|woh
we|pronoun|ہم|hum
they|pronoun|وہ|woh
one|number|ایک|aik
two|number|دو|do
three|number|تین|teen
four|number|چار|chaar
five|number|پانچ|paanch
six|number|چھ|chhe
seven|number|سات|saat
eight|number|آٹھ|aath
nine|number|نو|nau
ten|number|دس|das
hundred|number|سو|sau
thousand|number|ہزار|hazaar
lakh|number|لاکھ|laakh (one hundred thousand)
Monday|noun|پیر|peer
Tuesday|noun|منگل|mangal
Wednesday|noun|بدھ|budh
Thursday|noun|جمعرات|jumeraat
Friday|noun|جمعہ|juma
Saturday|noun|ہفتہ|hafta
Sunday|noun|اتوار|itwaar
"""

val WORDS: List<Word> = DATA.trim().lines().map { it.split("|").let { p -> Word(p[0], p[1], p[2], p[3]) } }

val MODES = listOf("English to Urdu", "Urdu to English")

/** Edit distance (insert, delete, change one letter), for "did you mean". */
fun distance(a: String, b: String): Int {
    var prev = IntArray(b.length + 1) { it }
    for (i in 1..a.length) {
        val cur = IntArray(b.length + 1); cur[0] = i
        for (j in 1..b.length) cur[j] = minOf(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + if (a[i - 1] == b[j - 1]) 0 else 1)
        prev = cur
    }
    return prev[b.length]
}

/** "english = urdu = how to say it = type"; the last two parts are optional. */
fun parseMine(text: String?): List<Word> =
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = line.split("=").map { it.trim() }
        if (p.size !in 2..4 || p[0].isEmpty() || p[1].isEmpty()) fail("My words, line ${i + 1}: write English = Urdu = how to say it, like \"kite = پتنگ = patang\".")
        if (p.any { it.length > 100 }) fail("My words, line ${i + 1} is too long (100 letters at most each part).")
        Word(p[0], p.getOrElse(3) { "" }.ifEmpty { "my word" }, p[1], p.getOrElse(2) { "" }, mine = true)
    }.also { if (it.size > 500) fail("Keep 500 of your own words or fewer.") }

private fun norm(s: String) = s.trim().lowercase().replace(Regex("\\s+"), " ")

/** Roman Urdu and Urdu script parts to search, without the notes in brackets. */
private fun urduKeys(w: Word) = (w.say.replace(Regex("\\([^)]*\\)"), "").split("/") + w.ur.replace(Regex("\\([^)]*\\)"), "").split("/")).map { norm(it) }.filter { it.isNotEmpty() }

/** Rank: 0 exact, 1 starts with, 2 contains; null = no match. */
fun rank(w: Word, q: String, urduToEnglish: Boolean): Int? {
    val keys = if (urduToEnglish) urduKeys(w) else listOf(norm(w.en), norm(w.en).removePrefix("to "))
    return when {
        keys.any { it == q } -> 0
        keys.any { it.startsWith(q) } -> 1
        q.length >= 3 && keys.any { it.contains(q) } -> 2
        else -> null
    }
}

fun buildSpec() = AppSpec(
    title = "English to Urdu Dictionary (offline)",
    tagline = "Common words offline",
    fields = listOf(
        Field("word", "Word to look up", FieldType.TEXT, "water", help = "Leave empty to see every word from A to Z."),
        Field("mode", "Direction", FieldType.SELECT, MODES[0], MODES),
        Field("mine", "My words: English = Urdu = how to say it", FieldType.MULTILINE, "",
            help = "Add words you need, like: kite = پتنگ = patang"),
    ),
) { v ->
    val mine = parseMine(v["mine"])
    val all = WORDS + mine
    val raw = v["word"].orEmpty()
    if (raw.length > 60) fail("Type one word or a short phrase (60 letters at most).")
    val urduToEnglish = v["mode"] == MODES[1]
    var q = norm(raw)
    if (!urduToEnglish) q = q.removePrefix("to ").trim()
    if (!urduToEnglish && q.isNotEmpty() && !Regex("^[a-z][a-z '\\-]*$").matches(q)) fail("Type an English word using letters only, or switch Direction to Urdu to English.")
    val hits = if (q.isEmpty()) all.sortedBy { it.en.lowercase() }.map { it to 0 }
    else all.mapNotNull { w -> rank(w, q, urduToEnglish)?.let { w to it } }.sortedWith(compareBy({ it.second }, { it.first.en.length }, { it.first.en.lowercase() }))
    val suggest = if (hits.isEmpty() && !urduToEnglish && q.length >= 3)
        WORDS.map { it to distance(q, it.en.lowercase()) }.filter { it.second <= if (q.length >= 6) 2 else 1 }.sortedBy { it.second }.take(3).map { it.first.en }
    else emptyList()
    val best = hits.firstOrNull()?.first
    Output(
        items = listOf(
            (if (q.isEmpty()) "Dictionary" else raw.trim()) to when {
                q.isEmpty() -> "${all.size} words, A to Z below"
                best == null -> "Not in this dictionary"
                urduToEnglish -> "${best.en} (${best.ur})"
                else -> "${best.ur} (${best.say})"
            },
            "Type" to (if (q.isEmpty() || best == null) "—" else best.type),
            "Matches" to (if (q.isEmpty()) "${WORDS.size} built in + ${mine.size} of yours" else "${hits.size}" + if (hits.count { it.second == 0 } > 1) " (${hits.count { it.second == 0 }} exact)" else ""),
            "Did you mean" to (if (suggest.isNotEmpty()) suggest.joinToString(", ") else if (best == null && q.isNotEmpty()) "No close word. Add it under My words." else "—"),
        ),
        columns = listOf("English", "Urdu", "Say it", "Type"),
        rows = hits.take(300).map { (w, _) -> listOf(w.en, w.ur, w.say, w.type) },
        note = "${WORDS.size} everyday words, kept on the phone so it works without internet. Roman Urdu spellings vary; search by the start of a word (\"pa\" finds paani). Kal means both yesterday and tomorrow, as in speech.",
    )
}
