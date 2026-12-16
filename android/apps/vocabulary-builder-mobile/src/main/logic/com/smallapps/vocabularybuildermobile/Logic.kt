package com.smallapps.vocabularybuildermobile

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.temporal.ChronoUnit

data class Word(val word: String, val type: String, val meaning: String, val urdu: String, val example: String)

// Useful words for school, CSS/IELTS-style exams and work. Meanings written in plain English.
private const val DATA = """
abundant|adjective|existing in large amounts; more than enough|وافر|Mangoes are abundant in Multan in June.
accurate|adjective|correct in every detail; exact|درست|Check that the meter reading is accurate.
adequate|adjective|enough for a particular need|کافی|Drink an adequate amount of water in summer.
advocate|verb|to publicly support or recommend something|حمایت کرنا|She advocates free education for girls.
ambiguous|adjective|having more than one possible meaning; unclear|مبہم|The instructions were ambiguous, so we asked again.
anticipate|verb|to expect something and get ready for it|توقع کرنا|We anticipate heavy traffic before Eid.
apparent|adjective|easy to see or understand; obvious|ظاہر|It was apparent that he had not slept.
arrogant|adjective|behaving as if more important than other people|مغرور|The arrogant player ignored his coach.
authentic|adjective|real and genuine, not a copy|اصلی / مستند|Buy authentic medicines from a licensed pharmacy.
benevolent|adjective|kind and wanting to help others|مہربان / خیر خواہ|A benevolent neighbour paid the child's school fees.
candid|adjective|honest and direct|صاف گو|Thank you for your candid opinion.
cautious|adjective|careful to avoid danger or mistakes|محتاط|Be cautious when crossing the road.
coherent|adjective|logical and clear, with parts that fit together|مربوط|Write a coherent answer with clear points.
compassion|noun|sympathy and concern for the suffering of others|ہمدردی|The doctor treated every patient with compassion.
comprehensive|adjective|including all or nearly all parts|جامع|The book is a comprehensive guide to the exam.
concise|adjective|giving information clearly in few words|مختصر|Keep your email concise.
consequence|noun|a result of an action|نتیجہ|Missing the bill had a costly consequence.
consistent|adjective|staying the same over time|مستقل|Consistent practice improves your English.
contemplate|verb|to think deeply about something|غور کرنا|He contemplated moving to Karachi for work.
convey|verb|to communicate an idea, feeling or message|پہنچانا|Please convey my salaam to your parents.
crucial|adjective|extremely important|نہایت اہم|Sleep is crucial before an exam.
curious|adjective|eager to know or learn|متجسس|Curious children ask many questions.
deceive|verb|to make someone believe something false|دھوکا دینا|Do not let fake calls deceive you.
decisive|adjective|able to decide quickly; settling a result|فیصلہ کن|The last over was decisive.
diligent|adjective|working carefully and with steady effort|محنتی|The diligent student revised every day.
diminish|verb|to become or make smaller or less|کم ہونا|The pain diminished after rest.
eloquent|adjective|fluent and persuasive in speaking or writing|فصیح|She gave an eloquent speech at the ceremony.
eminent|adjective|famous and respected in a field|ممتاز|An eminent scientist visited our school.
endure|verb|to bear something difficult patiently|برداشت کرنا|Farmers endure the summer heat.
enhance|verb|to improve the quality or value of something|بہتر بنانا|Good lighting enhances the room.
essential|adjective|absolutely necessary|ضروری|Water is essential for life.
evident|adjective|clear and obvious|واضح|It was evident that the team had practised.
exaggerate|verb|to describe something as bigger or worse than it is|مبالغہ کرنا|Don't exaggerate; it was only a small scratch.
feasible|adjective|possible and practical to do|قابل عمل|Is it feasible to finish by Friday?
frugal|adjective|careful with money; not wasteful|کفایت شعار|A frugal family saves every month.
generous|adjective|willing to give more than is expected|سخی / فیاض|He is generous with his time.
genuine|adjective|truly what it is said to be; sincere|حقیقی / سچا|Her apology was genuine.
gratitude|noun|the feeling of being thankful|شکر گزاری|She wrote a note of gratitude to her teacher.
hesitate|verb|to pause before doing something because you are unsure|ہچکچانا|Don't hesitate to ask for help.
humble|adjective|not proud; modest|عاجز / منکسر|He stayed humble after his success.
hypothesis|noun|an idea that is tested by experiment|مفروضہ|The students tested their hypothesis in the lab.
imminent|adjective|about to happen very soon|قریب الوقوع|The dark clouds showed that rain was imminent.
impartial|adjective|treating all sides fairly|غیر جانبدار|A judge must be impartial.
inevitable|adjective|certain to happen; unavoidable|ناگزیر|Change is inevitable.
inquire|verb|to ask for information|دریافت کرنا|Inquire at the counter about the train times.
integrity|noun|the quality of being honest and having strong moral principles|دیانت داری|A person of integrity keeps promises.
lenient|adjective|less strict than expected|نرمی برتنے والا|The teacher was lenient about late homework.
meticulous|adjective|very careful about small details|باریک بین|She keeps meticulous accounts of the house expenses.
modest|adjective|not boastful; also not large or expensive|منکسر المزاج / معمولی|They live in a modest house.
negligent|adjective|failing to take proper care|لاپروا|A negligent driver caused the accident.
notable|adjective|worth noticing; important|قابل ذکر|There was a notable rise in prices.
obscure|adjective|not well known, or hard to understand|غیر معروف / مبہم|He quoted an obscure poet.
obstacle|noun|something that blocks the way or progress|رکاوٹ|Lack of money was the biggest obstacle.
optimistic|adjective|hopeful about the future|پر امید|She is optimistic about her results.
persevere|verb|to keep trying in spite of difficulty|ثابت قدم رہنا|Persevere and you will pass.
pessimistic|adjective|expecting bad things to happen|مایوس|Don't be pessimistic before the result comes.
plausible|adjective|seeming reasonable or likely to be true|معقول|His excuse sounded plausible.
precise|adjective|exact and accurate|بالکل درست|Give the precise address for delivery.
prejudice|noun|an unfair opinion formed without enough knowledge|تعصب|We should judge people without prejudice.
prevalent|adjective|common at a particular time or place|عام / رائج|Dengue is prevalent after the monsoon.
procrastinate|verb|to keep delaying something that should be done|ٹال مٹول کرنا|Don't procrastinate; start your assignment today.
prominent|adjective|important, or easy to notice|نمایاں|The mosque is a prominent landmark.
prudent|adjective|wise and careful when planning ahead|دور اندیش|It is prudent to keep some savings.
punctual|adjective|arriving or doing things on time|وقت کا پابند|Be punctual for your interview.
reluctant|adjective|unwilling and hesitant|ہچکچاتا ہوا|He was reluctant to lend his car.
resilient|adjective|able to recover quickly from difficulty|حوصلہ مند|Resilient people bounce back from failure.
scarce|adjective|in short supply; not enough|کمیاب|Water becomes scarce in summer.
scrutinize|verb|to examine very carefully|باریکی سے جانچنا|Scrutinize the contract before signing.
sincere|adjective|honest; meaning what you say|مخلص|Please accept my sincere thanks.
skeptical|adjective|doubting that something is true|شکی|I am skeptical of offers that sound too good.
spontaneous|adjective|happening naturally, without planning|بے ساختہ|The crowd broke into spontaneous applause.
substantial|adjective|large in amount or importance|خاطر خواہ|They made a substantial profit.
subtle|adjective|small and not obvious|باریک / لطیف|There is a subtle difference between the two colours.
superficial|adjective|on the surface only; not deep|سطحی|It was only a superficial wound.
sustainable|adjective|able to continue without causing damage|پائیدار|Solar power is a sustainable source of energy.
tedious|adjective|long and boring|اکتا دینے والا|Filling the same form again is tedious.
tolerate|verb|to allow or accept something unpleasant|برداشت کرنا|The school does not tolerate bullying.
transparent|adjective|clear enough to see through; open and honest|شفاف|The hiring process should be transparent.
trivial|adjective|of little importance|معمولی|Don't argue over trivial matters.
ubiquitous|adjective|found everywhere|ہر جگہ موجود|Mobile phones are ubiquitous today.
unanimous|adjective|agreed by everyone|متفقہ|The decision was unanimous.
vague|adjective|not clear or detailed|غیر واضح|He gave a vague answer about the price.
versatile|adjective|able to do or be used for many different things|ہمہ جہت|Shalwar kameez is a versatile outfit.
vigilant|adjective|watching carefully for danger|چوکس|Stay vigilant against phone scams.
vivid|adjective|very bright, clear or detailed|واضح / شوخ|She has vivid memories of her village.
wary|adjective|cautious about possible danger|ہوشیار|Be wary of strangers asking for your OTP.
zeal|noun|great energy and enthusiasm|جوش / ولولہ|He worked with zeal for the flood victims.
alleviate|verb|to make pain or a problem less severe|کم کرنا|Rest can alleviate a headache.
collaborate|verb|to work together with others|مل کر کام کرنا|The two schools collaborated on a science fair.
elaborate|verb|to explain in more detail|تفصیل سے بیان کرنا|Could you elaborate on your plan?
"""

val WORDS: List<Word> = DATA.trim().lines().map { it.split("|").let { p -> Word(p[0], p[1], p[2], p[3], p[4]) } }

/** Review a word again 1, 3, 7, 14 and 30 days after it was new (a simple spaced-repetition plan). */
val GAPS = listOf(1, 3, 7, 14, 30)

/** "word = meaning = example" (the example is optional). */
fun parseMine(text: String?): List<Word> =
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = line.split("=").map { it.trim() }
        if (p.size !in 2..3 || p[0].isEmpty() || p[1].isEmpty()) fail("My words, line ${i + 1}: write word = meaning = example, like \"serene = calm and peaceful = The lake was serene.\"")
        if (p.any { it.length > 200 }) fail("My words, line ${i + 1} is too long.")
        Word(p[0], "my word", p[1], "", p.getOrElse(2) { "" })
    }.also { if (it.size > 500) fail("Keep 500 of your own words or fewer.") }

/** Words for day k (1-based): n words a day, going round the list again when it ends. */
fun wordsFor(day: Long, n: Int, list: List<Word>): List<Int> =
    (0 until n).map { j -> (((day - 1) * n + j) % list.size).toInt() }

fun buildSpec() = AppSpec(
    title = "Vocabulary Builder (mobile)",
    tagline = "Daily new words",
    fields = listOf(
        Field("start", "I started on", FieldType.DATE, "2026-12-01"),
        Field("today", "Today", FieldType.DATE, Dates.today()),
        Field("perDay", "New words a day", default = "2"),
        Field("quiz", "Quiz me (hide meanings)", FieldType.CHECK, "false"),
        Field("mine", "My words (added after the built-in list): word = meaning = example", FieldType.MULTILINE, ""),
    ),
) { v ->
    val start = Dates.parse(v["start"], "Start date")
    val today = Dates.parse(v["today"], "Today")
    if (start.isAfter(today)) fail("The start date is after today. Pick the day you started, or today.")
    val n = Num.parseInt(v["perDay"], "New words a day", min = 1, max = 10)
    val list = WORDS + parseMine(v["mine"])
    val day = ChronoUnit.DAYS.between(start, today) + 1
    if (day > 36500) fail("The start date is more than 100 years ago.")
    val quiz = v["quiz"] == "true"
    val fresh = wordsFor(day, n, list)
    val reviews = GAPS.filter { day - it >= 1 }.flatMap { g -> wordsFor(day - g, n, list).map { it to g } }.filter { (i, _) -> i !in fresh }.distinctBy { it.first }
    val introduced = minOf(day * n, list.size.toLong())
    val round = (day * n - 1) / list.size + 1  // the round of the last word shown today
    fun row(i: Int, whenText: String) = list[i].let { w ->
        listOf(w.word, w.type, if (quiz) "?" else w.meaning, if (quiz) "?" else w.urdu.ifEmpty { "—" }, w.example.ifEmpty { "—" }, whenText)
    }
    Output(
        items = listOf(
            "Today's new words" to fresh.joinToString(", ") { list[it].word },
            "Day" to "Day $day (" + when {
                n == 1 -> "word ${fresh[0] + 1}"
                fresh.last() > fresh.first() -> "words ${fresh.first() + 1}-${fresh.last() + 1}"
                else -> "words " + fresh.joinToString(", ") { "${it + 1}" }
            } + " of ${list.size})" + if (round > 1) ", round $round" else "",
            "Review today" to reviews.joinToString(", ") { list[it.first].word }.ifEmpty { "Nothing yet" },
            "Learned so far" to if (round > 1) "All ${list.size} words; now going round again" else "$introduced of ${list.size} words",
        ),
        columns = listOf("Word", "Type", "Meaning", "Urdu", "Example", "Why today"),
        rows = fresh.map { row(it, "New") } + reviews.map { (i, g) -> row(i, if (g == 1) "Review: new yesterday" else "Review: new $g days ago") },
        note = (if (quiz) "Quiz: say each meaning aloud, then untick Quiz me to check. " else "") +
            "Reviews follow a simple spaced plan: 1, 3, 7, 14 and 30 days after a word was new. Changing the start date or words per day changes which words come on which day.",
    )
}
