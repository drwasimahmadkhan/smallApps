package com.smallapps.islamicduascollection

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate

data class Dua(
    val no: Int,
    val title: String,
    val occasion: String,
    val arabic: String,
    val translit: String,
    val meaning: String,
    val ref: String,
    val note: String = "",
) {
    val fromQuran get() = ref.startsWith("Qur'an")
}

const val MORNING = "Morning and evening"
const val FOOD = "Food and fasting"
const val HOME = "Home"
const val TRAVEL = "Travel"
const val SLEEP = "Sleep and waking"
const val PRAYER = "Prayer and masjid"
const val DISTRESS = "Distress and illness"
const val FORGIVE = "Forgiveness"
const val FAMILY = "Parents and family"
const val KNOWLEDGE = "Knowledge"
const val GUIDANCE = "Guidance and the Hereafter"
const val DAILY = "Daily life"

val OCCASIONS = listOf(MORNING, FOOD, HOME, TRAVEL, SLEEP, PRAYER, DISTRESS, FORGIVE, FAMILY, KNOWLEDGE, GUIDANCE, DAILY)
const val ALL = "All occasions"

private class D(val title: String, val occasion: String, val arabic: String, val translit: String, val meaning: String, val ref: String, val note: String = "")

/**
 * Qur'an duas: Arabic in the common simple (Imla'i) script with full vowel marks and no pause marks; a dua that starts
 * after "and say" in its verse is given as recited on its own (رَبِّ rather than the joined رَّبِّ). English is the
 * Sahih International translation. Hadith duas: the wording given in Hisn al-Muslim, with the collection and number
 * as on sunnah.com.
 */
private val RAW = listOf(
    // Morning and evening
    D("Protection by Allah's name", MORNING,
        "بِسْمِ اللَّهِ الَّذِي لَا يَضُرُّ مَعَ اسْمِهِ شَيْءٌ فِي الْأَرْضِ وَلَا فِي السَّمَاءِ وَهُوَ السَّمِيعُ الْعَلِيمُ",
        "Bismillahil-ladhi la yadurru ma'as-mihi shay'un fil-ardi wa la fis-sama'i wa huwas-Sami'ul-'Alim",
        "In the name of Allah, with whose name nothing on the earth or in the heaven can cause harm, and He is the All-Hearing, the All-Knowing.",
        "Sunan Abi Dawud 5088; Jami' at-Tirmidhi 3388", "Say it three times in the morning and three times in the evening."),
    D("Glory and praise", MORNING,
        "سُبْحَانَ اللَّهِ وَبِحَمْدِهِ",
        "SubhanAllahi wa bihamdihi",
        "Glory be to Allah and praise be to Him.",
        "Sahih Muslim 2692", "Said a hundred times in the morning and a hundred times in the evening."),
    // Food and fasting
    D("Before eating", FOOD,
        "بِسْمِ اللَّهِ", "Bismillah", "In the name of Allah.",
        "Sahih al-Bukhari 5376; Sahih Muslim 2022", "Then eat with the right hand and from what is in front of you."),
    D("If you forgot Bismillah at the start of a meal", FOOD,
        "بِسْمِ اللَّهِ أَوَّلَهُ وَآخِرَهُ", "Bismillahi awwalahu wa akhirahu", "In the name of Allah, at its beginning and at its end.",
        "Sunan Abi Dawud 3767"),
    D("After eating or drinking", FOOD,
        "الْحَمْدُ لِلَّهِ", "Alhamdulillah", "All praise is for Allah.",
        "Sahih Muslim 2734", "Allah is pleased with a servant who eats a meal and praises Him for it, or drinks and praises Him for it."),
    D("On breaking the fast", FOOD,
        "ذَهَبَ الظَّمَأُ وَابْتَلَّتِ الْعُرُوقُ وَثَبَتَ الْأَجْرُ إِنْ شَاءَ اللَّهُ",
        "Dhahabaz-zama'u wabtallatil-'uruqu wa thabatal-ajru in sha' Allah",
        "The thirst is gone, the veins are moistened, and the reward is certain, if Allah wills.",
        "Sunan Abi Dawud 2357"),
    // Home
    D("Leaving the home", HOME,
        "بِسْمِ اللَّهِ تَوَكَّلْتُ عَلَى اللَّهِ لَا حَوْلَ وَلَا قُوَّةَ إِلَّا بِاللَّهِ",
        "Bismillah, tawakkaltu 'alallah, la hawla wa la quwwata illa billah",
        "In the name of Allah; I place my trust in Allah; there is no power and no strength except with Allah.",
        "Sunan Abi Dawud 5095; Jami' at-Tirmidhi 3426"),
    D("Entering the home", HOME,
        "بِسْمِ اللَّهِ", "Bismillah", "In the name of Allah.",
        "Sahih Muslim 2018", "When a person mentions Allah on entering his home and at his meal, Satan says to his companions: you have no place to stay and no dinner."),
    D("Entering the toilet", HOME,
        "اللَّهُمَّ إِنِّي أَعُوذُ بِكَ مِنَ الْخُبُثِ وَالْخَبَائِثِ",
        "Allahumma inni a'udhu bika minal-khubuthi wal-khaba'ith",
        "O Allah, I seek refuge in You from the male and female devils.",
        "Sahih al-Bukhari 142; Sahih Muslim 375"),
    D("Leaving the toilet", HOME,
        "غُفْرَانَكَ", "Ghufranak", "I ask You for Your forgiveness.",
        "Sunan Abi Dawud 30; Jami' at-Tirmidhi 7"),
    // Travel
    D("On riding a vehicle", TRAVEL,
        "سُبْحَانَ الَّذِي سَخَّرَ لَنَا هَٰذَا وَمَا كُنَّا لَهُ مُقْرِنِينَ وَإِنَّا إِلَىٰ رَبِّنَا لَمُنقَلِبُونَ",
        "Subhanal-ladhi sakhkhara lana hadha wa ma kunna lahu muqrinin, wa inna ila Rabbina lamunqalibun",
        "Exalted is He who has subjected this to us, and we could not have [otherwise] subdued it. And indeed we, to our Lord, will [surely] return.",
        "Qur'an, Az-Zukhruf 43:13-14"),
    D("Setting out on a journey", TRAVEL,
        "اللَّهُ أَكْبَرُ اللَّهُ أَكْبَرُ اللَّهُ أَكْبَرُ، سُبْحَانَ الَّذِي سَخَّرَ لَنَا هَذَا وَمَا كُنَّا لَهُ مُقْرِنِينَ وَإِنَّا إِلَى رَبِّنَا لَمُنْقَلِبُونَ، " +
            "اللَّهُمَّ إِنَّا نَسْأَلُكَ فِي سَفَرِنَا هَذَا الْبِرَّ وَالتَّقْوَى وَمِنَ الْعَمَلِ مَا تَرْضَى، اللَّهُمَّ هَوِّنْ عَلَيْنَا سَفَرَنَا هَذَا وَاطْوِ عَنَّا بُعْدَهُ، " +
            "اللَّهُمَّ أَنْتَ الصَّاحِبُ فِي السَّفَرِ وَالْخَلِيفَةُ فِي الْأَهْلِ، اللَّهُمَّ إِنِّي أَعُوذُ بِكَ مِنْ وَعْثَاءِ السَّفَرِ وَكَآبَةِ الْمَنْظَرِ وَسُوءِ الْمُنْقَلَبِ فِي الْمَالِ وَالْأَهْلِ",
        "Allahu akbar, Allahu akbar, Allahu akbar. Subhanal-ladhi sakhkhara lana hadha wa ma kunna lahu muqrinin, wa inna ila Rabbina lamunqalibun. " +
            "Allahumma inna nas'aluka fi safarina hadhal-birra wat-taqwa, wa minal-'amali ma tarda. Allahumma hawwin 'alaina safarana hadha watwi 'anna bu'dah. " +
            "Allahumma antas-sahibu fis-safar, wal-khalifatu fil-ahl. Allahumma inni a'udhu bika min wa'tha'is-safar, wa ka'abatil-manzar, wa su'il-munqalabi fil-mali wal-ahl",
        "Allah is the Greatest (three times). Glory be to the One who has subjected this to us, and we could not have subdued it, and to our Lord we will return. " +
            "O Allah, we ask You on this journey of ours for righteousness and piety, and for deeds that please You. O Allah, make this journey easy for us and shorten its distance for us. " +
            "O Allah, You are the Companion on the journey and the One who looks after the family. O Allah, I seek refuge in You from the hardship of travel, from a distressing sight, " +
            "and from an evil outcome in wealth and family.",
        "Sahih Muslim 1342"),
    D("On stopping at a place", TRAVEL,
        "أَعُوذُ بِكَلِمَاتِ اللَّهِ التَّامَّاتِ مِنْ شَرِّ مَا خَلَقَ",
        "A'udhu bikalimatillahit-tammati min sharri ma khalaq",
        "I seek refuge in the perfect words of Allah from the evil of what He has created.",
        "Sahih Muslim 2708", "Whoever stops at a place and says this, nothing will harm him until he leaves that place."),
    // Sleep
    D("Before sleeping", SLEEP,
        "بِاسْمِكَ اللَّهُمَّ أَمُوتُ وَأَحْيَا", "Bismika Allahumma amutu wa ahya", "In Your name, O Allah, I die and I live.",
        "Sahih al-Bukhari 6324"),
    D("On waking up", SLEEP,
        "الْحَمْدُ لِلَّهِ الَّذِي أَحْيَانَا بَعْدَ مَا أَمَاتَنَا وَإِلَيْهِ النُّشُورُ",
        "Alhamdu lillahil-ladhi ahyana ba'da ma amatana wa ilaihin-nushur",
        "All praise is for Allah, who gave us life after He had caused us to die, and to Him is the return.",
        "Sahih al-Bukhari 6324"),
    // Prayer
    D("After wudu", PRAYER,
        "أَشْهَدُ أَنْ لَا إِلَهَ إِلَّا اللَّهُ وَحْدَهُ لَا شَرِيكَ لَهُ وَأَشْهَدُ أَنَّ مُحَمَّدًا عَبْدُهُ وَرَسُولُهُ",
        "Ashhadu an la ilaha illallahu wahdahu la sharika lah, wa ashhadu anna Muhammadan 'abduhu wa rasuluh",
        "I bear witness that there is no god but Allah alone, with no partner, and I bear witness that Muhammad is His servant and Messenger.",
        "Sahih Muslim 234"),
    D("Entering the masjid", PRAYER,
        "اللَّهُمَّ افْتَحْ لِي أَبْوَابَ رَحْمَتِكَ", "Allahummaf-tah li abwaba rahmatik", "O Allah, open for me the doors of Your mercy.",
        "Sahih Muslim 713"),
    D("Leaving the masjid", PRAYER,
        "اللَّهُمَّ إِنِّي أَسْأَلُكَ مِنْ فَضْلِكَ", "Allahumma inni as'aluka min fadlik", "O Allah, I ask You of Your bounty.",
        "Sahih Muslim 713"),
    D("After every prayer: help to worship well", PRAYER,
        "اللَّهُمَّ أَعِنِّي عَلَى ذِكْرِكَ وَشُكْرِكَ وَحُسْنِ عِبَادَتِكَ",
        "Allahumma a'inni 'ala dhikrika wa shukrika wa husni 'ibadatik",
        "O Allah, help me to remember You, to thank You, and to worship You well.",
        "Sunan Abi Dawud 1522", "The Prophet ﷺ advised Mu'adh not to leave it at the end of every prayer."),
    D("Accept from us", PRAYER,
        "رَبَّنَا تَقَبَّلْ مِنَّا إِنَّكَ أَنتَ السَّمِيعُ الْعَلِيمُ",
        "Rabbana taqabbal minna innaka antas-Sami'ul-'Alim",
        "Our Lord, accept [this] from us. Indeed You are the Hearing, the Knowing.",
        "Qur'an, Al-Baqarah 2:127"),
    // Distress
    D("In distress", DISTRESS,
        "لَا إِلَهَ إِلَّا اللَّهُ الْعَظِيمُ الْحَلِيمُ، لَا إِلَهَ إِلَّا اللَّهُ رَبُّ الْعَرْشِ الْعَظِيمِ، لَا إِلَهَ إِلَّا اللَّهُ رَبُّ السَّمَاوَاتِ وَرَبُّ الْأَرْضِ وَرَبُّ الْعَرْشِ الْكَرِيمِ",
        "La ilaha illallahul-'Azimul-Halim, la ilaha illallahu Rabbul-'arshil-'azim, la ilaha illallahu Rabbus-samawati wa Rabbul-ardi wa Rabbul-'arshil-karim",
        "There is no god but Allah, the Magnificent, the Forbearing. There is no god but Allah, Lord of the Magnificent Throne. There is no god but Allah, Lord of the heavens, Lord of the earth and Lord of the Noble Throne.",
        "Sahih al-Bukhari 6346; Sahih Muslim 2730"),
    D("Worry, grief and debt", DISTRESS,
        "اللَّهُمَّ إِنِّي أَعُوذُ بِكَ مِنَ الْهَمِّ وَالْحَزَنِ وَالْعَجْزِ وَالْكَسَلِ وَالْبُخْلِ وَالْجُبْنِ وَضَلَعِ الدَّيْنِ وَغَلَبَةِ الرِّجَالِ",
        "Allahumma inni a'udhu bika minal-hammi wal-hazan, wal-'ajzi wal-kasal, wal-bukhli wal-jubn, wa dala'id-daini wa ghalabatir-rijal",
        "O Allah, I seek refuge in You from worry and grief, from helplessness and laziness, from miserliness and cowardice, and from the burden of debt and being overpowered by men.",
        "Sahih al-Bukhari 6369"),
    D("The dua of Yunus (Dhun-Nun)", DISTRESS,
        "لَا إِلَٰهَ إِلَّا أَنتَ سُبْحَانَكَ إِنِّي كُنتُ مِنَ الظَّالِمِينَ",
        "La ilaha illa anta subhanaka inni kuntu minaz-zalimin",
        "There is no deity except You; exalted are You. Indeed, I have been of the wrongdoers.",
        "Qur'an, Al-Anbiya 21:87"),
    D("Allah is sufficient for us", DISTRESS,
        "حَسْبُنَا اللَّهُ وَنِعْمَ الْوَكِيلُ", "Hasbunallahu wa ni'mal-wakil",
        "Sufficient for us is Allah, and [He is] the best Disposer of affairs.",
        "Qur'an, Aal-Imran 3:173"),
    D("Relying on Allah", DISTRESS,
        "حَسْبِيَ اللَّهُ لَا إِلَٰهَ إِلَّا هُوَ عَلَيْهِ تَوَكَّلْتُ وَهُوَ رَبُّ الْعَرْشِ الْعَظِيمِ",
        "Hasbiyallahu la ilaha illa huwa, 'alaihi tawakkaltu wa huwa Rabbul-'arshil-'azim",
        "Sufficient for me is Allah; there is no deity except Him. On Him I have relied, and He is the Lord of the Great Throne.",
        "Qur'an, At-Tawbah 9:129"),
    D("On hearing of a death or loss", DISTRESS,
        "إِنَّا لِلَّهِ وَإِنَّا إِلَيْهِ رَاجِعُونَ", "Inna lillahi wa inna ilaihi raji'un",
        "Indeed we belong to Allah, and indeed to Him we will return.",
        "Qur'an, Al-Baqarah 2:156"),
    D("Visiting the sick", DISTRESS,
        "لَا بَأْسَ طَهُورٌ إِنْ شَاءَ اللَّهُ", "La ba'sa, tahurun in sha' Allah",
        "No harm; it is a purification, if Allah wills.",
        "Sahih al-Bukhari 3616"),
    D("In need of any good", DISTRESS,
        "رَبِّ إِنِّي لِمَا أَنزَلْتَ إِلَيَّ مِنْ خَيْرٍ فَقِيرٌ", "Rabbi inni lima anzalta ilayya min khairin faqir",
        "My Lord, indeed I am, for whatever good You would send down to me, in need.",
        "Qur'an, Al-Qasas 28:24"),
    D("Refuge from the whispers of devils", DISTRESS,
        "رَبِّ أَعُوذُ بِكَ مِنْ هَمَزَاتِ الشَّيَاطِينِ وَأَعُوذُ بِكَ رَبِّ أَن يَحْضُرُونِ",
        "Rabbi a'udhu bika min hamazatish-shayatin, wa a'udhu bika Rabbi an yahdurun",
        "My Lord, I seek refuge in You from the incitements of the devils, and I seek refuge in You, my Lord, lest they be present with me.",
        "Qur'an, Al-Mu'minun 23:97-98"),
    // Forgiveness
    D("The best way to ask forgiveness (Sayyid al-Istighfar)", FORGIVE,
        "اللَّهُمَّ أَنْتَ رَبِّي لَا إِلَهَ إِلَّا أَنْتَ، خَلَقْتَنِي وَأَنَا عَبْدُكَ، وَأَنَا عَلَى عَهْدِكَ وَوَعْدِكَ مَا اسْتَطَعْتُ، أَعُوذُ بِكَ مِنْ شَرِّ مَا صَنَعْتُ، " +
            "أَبُوءُ لَكَ بِنِعْمَتِكَ عَلَيَّ، وَأَبُوءُ بِذَنْبِي، فَاغْفِرْ لِي، فَإِنَّهُ لَا يَغْفِرُ الذُّنُوبَ إِلَّا أَنْتَ",
        "Allahumma anta Rabbi la ilaha illa ant, khalaqtani wa ana 'abduk, wa ana 'ala 'ahdika wa wa'dika mastata't, a'udhu bika min sharri ma sana't, " +
            "abu'u laka bini'matika 'alayy, wa abu'u bidhanbi, faghfir li, fa innahu la yaghfirudh-dhunuba illa ant",
        "O Allah, You are my Lord; there is no god but You. You created me and I am Your servant, and I keep Your covenant and promise as best I can. " +
            "I seek refuge in You from the evil of what I have done. I acknowledge Your favour upon me and I acknowledge my sin, so forgive me, for none forgives sins but You.",
        "Sahih al-Bukhari 6306", "Whoever says it in the day with firm faith and dies that day before evening, or says it at night and dies before morning, is among the people of Paradise."),
    D("Abu Bakr's dua in prayer", FORGIVE,
        "اللَّهُمَّ إِنِّي ظَلَمْتُ نَفْسِي ظُلْمًا كَثِيرًا وَلَا يَغْفِرُ الذُّنُوبَ إِلَّا أَنْتَ فَاغْفِرْ لِي مَغْفِرَةً مِنْ عِنْدِكَ وَارْحَمْنِي إِنَّكَ أَنْتَ الْغَفُورُ الرَّحِيمُ",
        "Allahumma inni zalamtu nafsi zulman kathiran wa la yaghfirudh-dhunuba illa ant, faghfir li maghfiratan min 'indik, warhamni, innaka antal-Ghafurur-Rahim",
        "O Allah, I have wronged myself greatly, and none forgives sins but You, so grant me forgiveness from Yourself and have mercy on me. You are the Forgiving, the Merciful.",
        "Sahih al-Bukhari 834; Sahih Muslim 2705", "Taught by the Prophet ﷺ to Abu Bakr to say in his prayer."),
    D("The dua of Adam and Hawwa", FORGIVE,
        "رَبَّنَا ظَلَمْنَا أَنفُسَنَا وَإِن لَّمْ تَغْفِرْ لَنَا وَتَرْحَمْنَا لَنَكُونَنَّ مِنَ الْخَاسِرِينَ",
        "Rabbana zalamna anfusana wa in lam taghfir lana wa tarhamna lanakunanna minal-khasirin",
        "Our Lord, we have wronged ourselves, and if You do not forgive us and have mercy upon us, we will surely be among the losers.",
        "Qur'an, Al-A'raf 7:23"),
    D("Forgive and have mercy", FORGIVE,
        "رَبِّ اغْفِرْ وَارْحَمْ وَأَنتَ خَيْرُ الرَّاحِمِينَ", "Rabbighfir warham wa anta khairur-rahimin",
        "My Lord, forgive and have mercy, and You are the best of the merciful.",
        "Qur'an, Al-Mu'minun 23:118"),
    D("Do not blame us if we forget", FORGIVE,
        "رَبَّنَا لَا تُؤَاخِذْنَا إِن نَّسِينَا أَوْ أَخْطَأْنَا رَبَّنَا وَلَا تَحْمِلْ عَلَيْنَا إِصْرًا كَمَا حَمَلْتَهُ عَلَى الَّذِينَ مِن قَبْلِنَا " +
            "رَبَّنَا وَلَا تُحَمِّلْنَا مَا لَا طَاقَةَ لَنَا بِهِ وَاعْفُ عَنَّا وَاغْفِرْ لَنَا وَارْحَمْنَا أَنتَ مَوْلَانَا فَانصُرْنَا عَلَى الْقَوْمِ الْكَافِرِينَ",
        "Rabbana la tu'akhidhna in nasina aw akhta'na. Rabbana wa la tahmil 'alaina isran kama hamaltahu 'alal-ladhina min qablina. " +
            "Rabbana wa la tuhammilna ma la taqata lana bih, wa'fu 'anna waghfir lana warhamna, anta mawlana fansurna 'alal-qawmil-kafirin",
        "Our Lord, do not impose blame upon us if we have forgotten or erred. Our Lord, and lay not upon us a burden like that which You laid upon those before us. " +
            "Our Lord, and burden us not with that which we have no ability to bear. And pardon us; and forgive us; and have mercy upon us. You are our protector, so give us victory over the disbelieving people.",
        "Qur'an, Al-Baqarah 2:286"),
    D("For the believers who came before us", FORGIVE,
        "رَبَّنَا اغْفِرْ لَنَا وَلِإِخْوَانِنَا الَّذِينَ سَبَقُونَا بِالْإِيمَانِ وَلَا تَجْعَلْ فِي قُلُوبِنَا غِلًّا لِّلَّذِينَ آمَنُوا رَبَّنَا إِنَّكَ رَءُوفٌ رَّحِيمٌ",
        "Rabbanagh-fir lana wa li-ikhwaninal-ladhina sabaquna bil-iman, wa la taj'al fi qulubina ghillal-lilladhina amanu, Rabbana innaka Ra'ufur-Rahim",
        "Our Lord, forgive us and our brothers who preceded us in faith and put not in our hearts [any] resentment toward those who have believed. Our Lord, indeed You are Kind and Merciful.",
        "Qur'an, Al-Hashr 59:10"),
    // Parents and family
    D("For parents", FAMILY,
        "رَبِّ ارْحَمْهُمَا كَمَا رَبَّيَانِي صَغِيرًا", "Rabbir-hamhuma kama rabbayani saghira",
        "My Lord, have mercy upon them as they brought me up [when I was] small.",
        "Qur'an, Al-Isra 17:24"),
    D("For spouses and children", FAMILY,
        "رَبَّنَا هَبْ لَنَا مِنْ أَزْوَاجِنَا وَذُرِّيَّاتِنَا قُرَّةَ أَعْيُنٍ وَاجْعَلْنَا لِلْمُتَّقِينَ إِمَامًا",
        "Rabbana hab lana min azwajina wa dhurriyyatina qurrata a'yunin waj'alna lil-muttaqina imama",
        "Our Lord, grant us from among our wives and offspring comfort to our eyes and make us an example for the righteous.",
        "Qur'an, Al-Furqan 25:74"),
    D("Prayer for me, my children and my parents", FAMILY,
        "رَبِّ اجْعَلْنِي مُقِيمَ الصَّلَاةِ وَمِن ذُرِّيَّتِي رَبَّنَا وَتَقَبَّلْ دُعَاءِ رَبَّنَا اغْفِرْ لِي وَلِوَالِدَيَّ وَلِلْمُؤْمِنِينَ يَوْمَ يَقُومُ الْحِسَابُ",
        "Rabbij-'alni muqimas-salati wa min dhurriyyati, Rabbana wa taqabbal du'a'. Rabbanagh-fir li wa li-walidayya wa lil-mu'minina yawma yaqumul-hisab",
        "My Lord, make me an establisher of prayer, and [many] from my descendants. Our Lord, and accept my supplication. Our Lord, forgive me and my parents and the believers the Day the account is established.",
        "Qur'an, Ibrahim 14:40-41"),
    // Knowledge
    D("Increase me in knowledge", KNOWLEDGE,
        "رَبِّ زِدْنِي عِلْمًا", "Rabbi zidni 'ilma", "My Lord, increase me in knowledge.",
        "Qur'an, Ta-Ha 20:114"),
    D("Before studying or speaking (the dua of Musa)", KNOWLEDGE,
        "رَبِّ اشْرَحْ لِي صَدْرِي وَيَسِّرْ لِي أَمْرِي وَاحْلُلْ عُقْدَةً مِّن لِّسَانِي يَفْقَهُوا قَوْلِي",
        "Rabbish-rah li sadri, wa yassir li amri, wahlul 'uqdatam-min lisani, yafqahu qawli",
        "My Lord, expand for me my breast [with assurance] and ease for me my task and untie the knot from my tongue that they may understand my speech.",
        "Qur'an, Ta-Ha 20:25-28"),
    D("Beneficial knowledge (after Fajr)", KNOWLEDGE,
        "اللَّهُمَّ إِنِّي أَسْأَلُكَ عِلْمًا نَافِعًا وَرِزْقًا طَيِّبًا وَعَمَلًا مُتَقَبَّلًا",
        "Allahumma inni as'aluka 'ilman nafi'an, wa rizqan tayyiban, wa 'amalan mutaqabbala",
        "O Allah, I ask You for beneficial knowledge, good provision, and deeds that are accepted.",
        "Sunan Ibn Majah 925", "Said by the Prophet ﷺ after the Fajr prayer."),
    // Guidance
    D("Good in this world and the Hereafter", GUIDANCE,
        "رَبَّنَا آتِنَا فِي الدُّنْيَا حَسَنَةً وَفِي الْآخِرَةِ حَسَنَةً وَقِنَا عَذَابَ النَّارِ",
        "Rabbana atina fid-dunya hasanatan wa fil-akhirati hasanatan wa qina 'adhaban-nar",
        "Our Lord, give us in this world [that which is] good and in the Hereafter [that which is] good and protect us from the punishment of the Fire.",
        "Qur'an, Al-Baqarah 2:201", "The dua the Prophet ﷺ made most often (Sahih al-Bukhari 6389)."),
    D("Keep our hearts firm after guidance", GUIDANCE,
        "رَبَّنَا لَا تُزِغْ قُلُوبَنَا بَعْدَ إِذْ هَدَيْتَنَا وَهَبْ لَنَا مِن لَّدُنكَ رَحْمَةً إِنَّكَ أَنتَ الْوَهَّابُ",
        "Rabbana la tuzigh qulubana ba'da idh hadaitana wa hab lana mil-ladunka rahmah, innaka antal-Wahhab",
        "Our Lord, let not our hearts deviate after You have guided us and grant us from Yourself mercy. Indeed, You are the Bestower.",
        "Qur'an, Aal-Imran 3:8"),
    D("Mercy and right guidance (the youths of the cave)", GUIDANCE,
        "رَبَّنَا آتِنَا مِن لَّدُنكَ رَحْمَةً وَهَيِّئْ لَنَا مِنْ أَمْرِنَا رَشَدًا",
        "Rabbana atina mil-ladunka rahmatan wa hayyi' lana min amrina rashada",
        "Our Lord, grant us from Yourself mercy and prepare for us from our affair right guidance.",
        "Qur'an, Al-Kahf 18:10"),
    D("Turner of hearts", GUIDANCE,
        "يَا مُقَلِّبَ الْقُلُوبِ ثَبِّتْ قَلْبِي عَلَى دِينِكَ", "Ya Muqallibal-qulub, thabbit qalbi 'ala dinik",
        "O Turner of hearts, keep my heart firm on Your religion.",
        "Jami' at-Tirmidhi 2140", "The Prophet ﷺ said it often."),
    // Daily life
    D("Sneezing and replying", DAILY,
        "الْحَمْدُ لِلَّهِ — يَرْحَمُكَ اللَّهُ — يَهْدِيكُمُ اللَّهُ وَيُصْلِحُ بَالَكُمْ",
        "Alhamdulillah — Yarhamukallah — Yahdikumullahu wa yuslihu balakum",
        "The one who sneezes says: All praise is for Allah. The one who hears says: May Allah have mercy on you. The one who sneezed replies: May Allah guide you and set your affairs right.",
        "Sahih al-Bukhari 6224"),
    D("When it rains", DAILY,
        "اللَّهُمَّ صَيِّبًا نَافِعًا", "Allahumma sayyiban nafi'a", "O Allah, (make it) a beneficial rain.",
        "Sahih al-Bukhari 1032"),
)

val DUAS: List<Dua> = RAW.mapIndexed { i, d -> Dua(i + 1, d.title, d.occasion, d.arabic, d.translit, d.meaning, d.ref, d.note) }

private val MARKS = Regex("[\\u0610-\\u061A\\u064B-\\u065F\\u0670\\u06D6-\\u06ED\\u0640]")

/** Arabic without vowel marks, with every alif form as a plain alif and ta marbuta as ha, so "ربنا اتنا" finds "رَبَّنَا آتِنَا". */
fun plainArabic(s: String): String =
    s.replace(MARKS, "").replace(Regex("[أإآٱ]"), "ا").replace('ة', 'ه').replace('ى', 'ي')

/** Lower case, apostrophes dropped ("Sami'ul" -> "samiul"), anything else that is not a letter or digit a space, so words never run together. */
/** A number must be a whole word ("1" finds Bukhari 1, not Bukhari 13); other words may be part of a word ("forgiv" finds forgive). */
private fun has(text: String, word: String) = if (word.all { it.isDigit() }) " $text ".contains(" $word ") else text.contains(word)

private fun latin(s: String) = s.lowercase().replace(Regex("['’‘ʿʾ]"), "").map { if (it.isLetterOrDigit()) it else ' ' }.joinToString("").trim()

/** Duas matching [query]: a dua number, a Qur'an reference like 2:201, English or transliteration words, or Arabic. */
fun search(query: String?, list: List<Dua> = DUAS): List<Dua> {
    val q = query.orEmpty().trim()
    if (q.isEmpty()) return list
    if (q.length > 60) fail("Keep the search under 60 letters.")
    if (q.all { it.isDigit() }) {
        val n = Num.parseInt(q, "Dua number", min = 1, max = DUAS.size)
        return list.filter { it.no == n }
    }
    val arabic = plainArabic(q).filter { it in '\u0621'..'\u064A' || it == ' ' }.trim()
    if (arabic.isNotEmpty()) {
        // Arabic is matched as a phrase, so "ربنا اتنا" finds 2:201 and 18:10 but not ذرياتنا in 25:74.
        val phrase = arabic.split(Regex("\\s+")).joinToString(" ")
        return list.filter { d -> plainArabic(d.arabic).replace(Regex("[^\\u0621-\\u064A]+"), " ").contains(phrase) }
    }
    if (Regex("""^\d{1,3}\s*:\s*\d{1,3}$""").matches(q)) {
        // A Qur'an reference: 2:201 finds Al-Baqarah 2:201; 20:25 finds the range 20:25-28.
        val (s, a) = q.split(':').map { it.trim().toInt() }
        return list.filter { d ->
            val m = Regex("""(\d+):(\d+)(?:-(\d+))?""").find(d.ref) ?: return@filter false
            val from = m.groupValues[2].toInt()
            val to = m.groupValues[3].ifEmpty { m.groupValues[2] }.toInt()
            d.fromQuran && m.groupValues[1].toInt() == s && a in from..to
        }
    }
    val words = q.lowercase().split(Regex("\\s+")).map { latin(it) }.filter { it.isNotEmpty() }
    if (words.isEmpty()) fail("Search by a word like sleep or forgive, a reference like 2:201, a dua number, or Arabic words.")
    return list.filter { d ->
        val hay = latin(listOf(d.title, d.occasion, d.meaning, d.translit, d.ref, d.note).joinToString(" "))
        words.all { has(hay, it) }
    }
}

/** Favourite dua numbers typed as "3, 12, 40"; blank is none. Each must be a dua number. */
fun parseFavourites(text: String?): Set<Int> {
    val parts = text.orEmpty().split(Regex("[,\\s]+")).filter { it.isNotEmpty() }
    if (parts.size > DUAS.size) fail("There are only ${DUAS.size} duas; list each favourite once.")
    return parts.map { Num.parseInt(it, "the favourite \"$it\"", min = 1, max = DUAS.size) }.toSortedSet()
}

/** The favourites text with [no] added, or removed when it is already there. */
fun toggleFavourite(text: String?, no: Int): String {
    if (no !in 1..DUAS.size) fail("There is no dua number $no.")
    val favs = parseFavourites(text).toMutableSet()
    if (!favs.remove(no)) favs.add(no)
    return favs.sorted().joinToString(", ")
}

/** The duas shown for the form's values: search, then occasion, then favourites only. */
fun shown(v: Map<String, String>): List<Dua> {
    val favs = parseFavourites(v["favs"])
    val occasion = v["occasion"] ?: ALL
    if (occasion != ALL && occasion !in OCCASIONS) fail("Pick an occasion from the list.")
    return search(v["search"]).filter { (occasion == ALL || it.occasion == occasion) && (v["onlyFavs"] != "true" || it.no in favs) }
}

/** One dua as text to copy or share. */
fun copyText(d: Dua): String = buildString {
    append(d.title).append(" (").append(d.occasion).append(")\n\n")
    append(d.arabic).append("\n\n")
    append(d.translit).append("\n\n")
    append(d.meaning).append("\n\n")
    append("Source: ").append(d.ref)
    if (d.note.isNotEmpty()) append("\n").append(d.note)
}

/** The same dua for everyone on a date, going through the list in order. */
fun duaOfTheDay(d: LocalDate): Dua = DUAS[Math.floorMod(d.toEpochDay(), DUAS.size.toLong()).toInt()]

const val SOURCES_NOTE = "Qur'an duas: Arabic in the common simple script with full vowel marks (no pause marks); a dua that begins after " +
    "\"and say\" in its verse is shown as recited on its own. English meanings of verses: Sahih International translation. " +
    "Hadith duas: wording as given in Hisn al-Muslim (Fortress of the Muslim), with the collection and number as numbered on sunnah.com; " +
    "narrations of one dua sometimes differ by a word. Please check against a printed Mushaf or ask a teacher before memorising."

fun buildSpec() = AppSpec(
    title = "Islamic Duas Collection",
    tagline = "Daily duas offline",
    fields = listOf(
        Field("search", "Search", FieldType.TEXT, "", help = "A word (sleep, travel, forgive), a reference like 2:201, a dua number, or Arabic words."),
        Field("occasion", "Occasion", FieldType.SELECT, ALL, listOf(ALL) + OCCASIONS),
        Field("onlyFavs", "Show only my favourites", FieldType.CHECK, "false"),
        Field("favs", "My favourites (dua numbers)", FieldType.TEXT, "", help = "Filled in by the star button above, or type numbers like 1, 7, 45."),
        Field("date", "Date for the dua of the day", FieldType.DATE, Dates.today()),
    ),
) { v ->
    val list = shown(v)
    val favs = parseFavourites(v["favs"])
    val day = duaOfTheDay(Dates.parse(v["date"], "the date"))
    val quran = list.count { it.fromQuran }
    Output(
        items = listOf(
            "Showing" to if (list.isEmpty()) "No dua matches. Try another word, or clear the search and occasion." else "${list.size} of ${DUAS.size} duas",
            "From the Qur'an / from hadith" to "$quran / ${list.size - quran}",
            "Dua of the day" to "${day.no}. ${day.title} (${day.ref})",
            "Favourites" to if (favs.isEmpty()) "None yet: tap ☆ on a dua above" else "${favs.size}: " + favs.joinToString(", "),
        ),
        text = if (list.size in 1..5) list.joinToString("\n\n————\n\n") { "${it.no}. " + copyText(it) } else null,
        columns = listOf("#", "Dua", "Occasion", "Source", "★"),
        rows = list.map { listOf("${it.no}", it.title, it.occasion, it.ref, if (it.no in favs) "★" else "") },
        note = (if (list.size > 5) "Narrow the search to 5 duas or fewer to see their full texts here; the reader above shows each one in full. " else "") + SOURCES_NOTE,
    )
}
