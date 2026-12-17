package com.smallapps.sciencefacts

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate

data class Fact(val topic: String, val text: String, val source: String)

val TOPICS = listOf("Space", "Earth and weather", "Human body", "Animals", "Plants", "Physics", "Chemistry", "Scientists")

private fun t(topic: Int, source: String, vararg facts: String) = facts.map { Fact(TOPICS[topic], it, source) }

/** Well-established facts in our own words; the source names where each one can be checked. */
val BY_TOPIC: List<List<Fact>> = listOf(
    t(0, "NASA",
        "Sunlight takes about 8 minutes 20 seconds to reach Earth, so we always see the Sun as it was a few minutes ago.",
        "The Sun holds about 99.8% of all the mass in our Solar System.",
        "A day on Venus (one full spin, about 243 Earth days) is longer than its year (about 225 Earth days).",
        "About 1,300 Earths could fit inside Jupiter, the largest planet.",
        "The Moon is moving away from Earth by about 3.8 cm a year, measured by bouncing lasers off mirrors left by Apollo astronauts.",
        "Mars looks red because its dust and rocks are rich in iron oxide, which is rust.",
        "Saturn is less dense than water: about 0.69 grams per cubic centimetre, against water's 1.",
        "We always see the same side of the Moon because it spins once on its axis in the same time it takes to orbit Earth.",
        "A light-year is a distance, not a time: how far light travels in a year, about 9.46 trillion km.",
        "Neptune takes about 165 Earth years to go once around the Sun."),
    t(1, "USGS, NOAA and NASA",
        "About 71% of Earth's surface is covered by water, and about 96.5% of Earth's water is in the salty oceans.",
        "Mount Everest is 8,848.86 m high (China-Nepal survey, 2020). K2 in Pakistan, at 8,611 m, is the second-highest mountain on Earth.",
        "Air is about 78% nitrogen and 21% oxygen; most of the rest is argon, with a small amount of carbon dioxide.",
        "Lightning can heat the air it passes through to about 28,000 °C (50,000 °F), around five times hotter than the surface of the Sun.",
        "Seasons come from the tilt of Earth's axis (about 23.4°), not our distance from the Sun. Earth is closest to the Sun in early January.",
        "The deepest known point in the ocean, Challenger Deep in the Mariana Trench, is nearly 11 km deep.",
        "A year is about 365.24 days long, which is why the calendar adds a leap day in most years divisible by four.",
        "The Himalaya and Karakoram rose, and are still rising, as the Indian plate pushes into the Eurasian plate.",
        "Count the seconds between a lightning flash and its thunder and divide by 3 to get roughly how many kilometres away it struck."),
    t(2, "Standard anatomy and physiology textbooks",
        "An adult human skeleton has 206 bones.",
        "A newborn baby has about 270 to 300 bones and bony parts; many fuse together as the child grows.",
        "The thigh bone (femur) is the longest bone in the body; the stapes in the middle ear is the smallest.",
        "A red blood cell lives about 120 days before the body recycles it.",
        "At about 70 beats a minute, a heart beats roughly 100,000 times a day.",
        "Children have 20 milk teeth; adults have up to 32 permanent teeth, including four wisdom teeth.",
        "The skin is the largest organ of the human body.",
        "Most human cells have 46 chromosomes, arranged in 23 pairs.",
        "An adult has about 5 litres of blood, roughly 7% of body weight.",
        "Normal body temperature is around 37 °C (98.6 °F), but it varies a little between people and through the day."),
    t(3, "NOAA Fisheries, WWF-Pakistan and zoology textbooks",
        "The blue whale is the largest animal known to have ever lived, up to about 30 m long.",
        "An octopus has three hearts and blue blood.",
        "The cheetah is the fastest land animal, reaching about 100 km/h in short sprints.",
        "The Indus river dolphin, found mainly in Pakistan's Indus River, is nearly blind and finds its way by echolocation.",
        "The markhor, a wild goat with long spiral horns, is Pakistan's national animal.",
        "Honeybees show each other where flowers are with a 'waggle dance' that gives the direction and distance (Karl von Frisch, Nobel Prize 1973).",
        "Bats are the only mammals that can truly fly.",
        "Spiders are not insects: spiders have eight legs and insects have six.",
        "A camel's hump stores fat, not water.",
        "Snakes flick their tongues to pick up scent particles and 'smell' them with an organ in the roof of the mouth."),
    t(4, "Botany textbooks, Guinness World Records and Science (2016)",
        "Plants make their own food by photosynthesis, using sunlight to turn carbon dioxide and water into sugar and oxygen.",
        "Leaves look green because chlorophyll absorbs red and blue light and reflects green light.",
        "Some kinds of bamboo can grow about 90 cm in a single day.",
        "In places with clear seasons, a tree adds one growth ring a year, so counting rings gives its age.",
        "Young sunflowers turn to follow the Sun across the sky, but grown sunflowers mostly face east.",
        "The deodar cedar is Pakistan's national tree and jasmine is its national flower."),
    t(5, "Physics textbooks and NASA",
        "Light travels at 299,792 km per second in empty space.",
        "Water boils at 100 °C at sea level but at a lower temperature high in the mountains, because the air pressure is lower.",
        "Without air in the way, a hammer and a feather fall at the same speed: astronaut David Scott showed this on the Moon in 1971.",
        "The sky is blue because air scatters blue sunlight much more than red light (Rayleigh scattering).",
        "Sound cannot travel through empty space: it needs air, water or a solid to carry it.",
        "Sound travels about 343 m per second in air at 20 °C, and about 1,480 m per second in water.",
        "Ice floats because water expands when it freezes, so ice is about 9% less dense than liquid water.",
        "A rainbow forms when sunlight is bent and reflected inside raindrops; you see one with the Sun behind you."),
    t(6, "Chemistry textbooks and IUPAC",
        "A water molecule, H₂O, is two hydrogen atoms joined to one oxygen atom.",
        "Table salt is sodium chloride, NaCl.",
        "Diamond and the graphite in pencils are both pure carbon; only the way the atoms are arranged differs.",
        "118 chemical elements have been discovered and named; the last four names were approved by IUPAC in 2016.",
        "Hydrogen is the most common element in the universe, and helium is second.",
        "Rust is iron oxide, formed when iron reacts with oxygen and water.",
        "pH 7 is neutral; lemon juice is acidic, at about pH 2, and soap is basic.",
        "Gold is so soft that a single gram can be beaten into a sheet about one square metre in size."),
    t(7, "Nobel Prize records and histories of science",
        "Dr Abdus Salam of Pakistan shared the 1979 Nobel Prize in Physics with Sheldon Glashow and Steven Weinberg for uniting the electromagnetic and weak forces in one theory.",
        "Ibn al-Haytham (about 965-1040) showed in his Book of Optics that we see because light enters the eye, not because the eye sends out rays.",
        "The word 'algorithm' comes from the name of the 9th-century mathematician al-Khwarizmi, and 'algebra' from al-jabr in the title of his book.",
        "Marie Curie was the first person to win Nobel Prizes in two different sciences: Physics in 1903 and Chemistry in 1911.",
        "Isaac Newton set out his three laws of motion and his law of gravitation in the Principia, published in 1687.",
        "Al-Biruni worked out the size of the Earth in the 11th century from a hill near Nandana Fort in today's Jhelum District, Pakistan, getting close to the modern value."),
)

/** All facts taking turns by topic (space, earth, body, …, then the second of each), so the days mix topics. */
val ALL: List<Fact> = (0 until BY_TOPIC.maxOf { it.size }).flatMap { k -> BY_TOPIC.mapNotNull { it.getOrNull(k) } }

val TOPIC_CHOICES = listOf("All topics") + TOPICS

/** The fact shown on [date]: one a day, walking through the list and starting again when it ends. */
fun factIndex(date: LocalDate, size: Int): Int = Math.floorMod(date.toEpochDay(), size.toLong()).toInt()

fun buildSpec() = AppSpec(
    title = "Science Facts",
    tagline = "Daily science fact",
    fields = listOf(
        Field("date", "Date", FieldType.DATE, Dates.today()),
        Field("topic", "Topic", FieldType.SELECT, TOPIC_CHOICES[0], TOPIC_CHOICES),
        Field("days", "Show facts for the next N days", default = "7"),
        Field("search", "Search the facts (optional)", FieldType.TEXT, "", help = "A word like Pakistan, Moon or bones lists every fact that mentions it."),
    ),
) { v ->
    val date = Dates.parse(v["date"], "the date")
    val topic = TOPIC_CHOICES.indexOf(v["topic"]).coerceAtLeast(0)
    val days = Num.parseInt(v["days"], "Days to show", min = 1, max = 60)
    val search = v["search"].orEmpty().trim()
    if (search.length > 40) fail("Search with a word or two (40 characters or fewer).")
    val facts = if (topic == 0) ALL else BY_TOPIC[topic - 1]
    val i = factIndex(date, facts.size)
    val today = facts[i]
    val matches = if (search.isEmpty()) emptyList() else ALL.filter { it.text.contains(search, true) || it.topic.contains(search, true) }
    Output(
        items = listOf(
            "Fact for ${Dates.long(date)}" to today.text,
            "Topic" to today.topic,
            "Check it in" to today.source,
            "Fact number" to "${i + 1} of ${facts.size}" + if (topic == 0) "" else " in ${TOPICS[topic - 1]}",
        ) + if (search.isEmpty()) emptyList() else listOf("Facts that mention \"$search\"" to if (matches.isEmpty()) "None. Try another word." else "${matches.size}"),
        columns = if (search.isEmpty()) listOf("Date", "Topic", "Fact") else listOf("Topic", "Fact"),
        rows = if (search.isEmpty()) (1..days).map { k ->
            val d = date.plusDays(k.toLong()); val f = facts[factIndex(d, facts.size)]
            listOf(d.toString(), f.topic, f.text)
        } else matches.map { listOf(it.topic, it.text) },
        note = "A new fact each day, the same for everyone on that date; after ${facts.size} days the list starts again. " +
            "Figures are rounded, as in the sources named. Use Copy result to share a fact.",
    )
}
