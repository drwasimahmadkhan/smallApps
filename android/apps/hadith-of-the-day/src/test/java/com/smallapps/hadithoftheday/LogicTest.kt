package com.smallapps.hadithoftheday

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val d = buildSpec().defaults() + ("date" to "2026-01-01")
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().compute(d + m)

    @Test fun collection() {
        assertEquals(45, HADITH.size)
        assertEquals(45, HADITH.map { it.ref }.toSet().size)
        HADITH.forEach { h ->
            assertTrue(h.topic, h.ref.startsWith("Sahih al-Bukhari ") || h.ref.startsWith("Sahih Muslim "))
            assertTrue(h.topic, h.text.isNotBlank() && h.narrator.isNotBlank())
            assertFalse(h.topic, h.arabic.any { it in 'a'..'z' || it in 'A'..'Z' })
        }
        assertEquals("Sahih al-Bukhari 13; Sahih Muslim 45", HADITH[3].ref)
        assertEquals("Sahih Muslim 8", HADITH[2].ref)
    }

    @Test fun rotation() {
        // Day 0 (1970-01-01) is the first hadith; the day before wraps round to the last (-1 mod 45 = 44).
        assertEquals(1, hadithFor(LocalDate.of(1970, 1, 1)).no)
        assertEquals(45, hadithFor(LocalDate.of(1969, 12, 31)).no)
        // 2026-01-01 is day 56 x 365 + 14 leap days = 20,454; 20,454 = 45 x 454 + 24, so index 24, hadith 25.
        val o = run()
        assertEquals("Hadith of Thursday, 1 January 2026", o.items[0].first)
        assertEquals("25. Charity, forgiveness and humility", o.items[0].second)
        assertEquals("Abu Hurairah", o.items[1].second)
        assertEquals("Sahih Muslim 2588", o.items[2].second)
        assertEquals("Wed 31 Dec: True strength", o.items[3].second)
        assertEquals("Fri 2 Jan: Deeds that continue", o.items[4].second)
        assertEquals(7, o.rows.size)
        assertEquals(listOf("2026-01-07", "Like one body", "Sahih al-Bukhari 6011; Sahih Muslim 2586", ""), o.rows[6])   // index 24 + 6 = 30, hadith 31
    }

    @Test fun searchAndFavourites() {
        assertEquals(listOf(7, 24), search("angry").map { it.no })
        assertEquals(listOf(4, 39, 42), search("Anas").map { it.no })
        assertEquals(listOf(1), search("bukhari 1").map { it.no })
        assertEquals(listOf(22), search("masud").map { it.no })
        assertEquals(setOf(4, 25), parseFavourites("25 4, 4"))
        assertEquals("4, 25, 30", toggleFavourite("4, 25", 30))
        assertEquals("4", toggleFavourite("4, 25", 25))
        val f = run(mapOf("favs" to "25, 4", "list" to LISTS_FAVS))
        assertEquals("2: 4, 25", f.items[5].second)
        assertEquals(listOf("4", "Love for your brother", "Sahih al-Bukhari 13; Sahih Muslim 45", "★"), f.rows[0])
        val s = run(mapOf("search" to "fasting", "list" to LISTS_SEARCH))
        assertEquals("3 of 45 match", s.items[6].second)
        val text = shareText(LocalDate.of(1970, 1, 4))   // day 3: hadith 4, which has its Arabic
        assertTrue(text.startsWith("Hadith of the Day, Sunday, 4 January 1970\n\nلَا يُؤْمِنُ أَحَدُكُمْ"))
        assertTrue(text.endsWith("Narrated by Anas ibn Malik\nSource: Sahih al-Bukhari 13; Sahih Muslim 45 (numbering as on sunnah.com)"))
    }

    @Test fun badInput() {
        val e = assertThrows(InputError::class.java) { run(mapOf("date" to "2026-13-01")) }
        assertEquals("The date is not a real calendar date.", e.message)
        assertThrows(InputError::class.java) { run(mapOf("date" to "yesterday")) }
        assertThrows(InputError::class.java) { parseFavourites("4, 46") }
        assertThrows(InputError::class.java) { parseFavourites("four") }
        assertThrows(InputError::class.java) { search("0") }
        assertThrows(InputError::class.java) { search("...") }
        assertThrows(InputError::class.java) { toggleFavourite("", 99) }
    }
}
