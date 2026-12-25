package com.smallapps.islamicduascollection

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
    private fun nos(l: List<Dua>) = l.map { it.no }

    @Test fun collection() {
        // 47 duas: 20 Qur'an verses (11, 20, 23-26, 28, 29, 32-40, 42-44) and 27 from hadith.
        assertEquals(47, DUAS.size)
        assertEquals(20, DUAS.count { it.fromQuran })
        assertEquals((1..47).toList(), DUAS.map { it.no })
        assertEquals(47, DUAS.map { it.title }.toSet().size)
        DUAS.forEach { du ->
            assertTrue(du.title, du.arabic.isNotBlank() && du.translit.isNotBlank() && du.meaning.isNotBlank() && du.ref.isNotBlank())
            // Arabic text holds no Latin letters, and has vowel marks (fatha, kasra, damma, sukun, shadda or tanwin).
            assertFalse(du.title, du.arabic.any { it in 'a'..'z' || it in 'A'..'Z' })
            assertTrue(du.title, du.arabic.any { it in '\u064B'..'\u0652' })
            assertTrue(du.title, du.occasion in OCCASIONS)
        }
        assertEquals("Qur'an, Al-Baqarah 2:201", DUAS[41].ref)
        assertEquals("رَبِّ زِدْنِي عِلْمًا", DUAS[38].arabic)
    }

    @Test fun searching() {
        assertEquals(listOf(42), nos(search("2:201")))
        assertEquals(listOf(40), nos(search("20:26")))           // inside the range Ta-Ha 20:25-28
        assertEquals(listOf(14, 15), nos(search("sleep")))       // "Before sleeping" and the "Sleep and waking" occasion
        assertEquals(listOf(42, 44), nos(search("ربنا آتنا")))  // Arabic typed without vowel marks: 2:201 and 18:10
        assertEquals(listOf(14, 15), nos(search("bukhari 6324")))
        assertEquals(listOf(7), nos(search("7")))
        assertEquals(emptyList<Int>(), nos(search("zzzz")))
    }

    @Test fun formResult() {
        val o = run(mapOf("occasion" to FOOD))
        assertEquals("4 of 47 duas", o.items[0].second)
        assertEquals("0 / 4", o.items[1].second)
        // 2026-01-01 is day 20,454 after 1970-01-01 (56 years of 365 days + 14 leap days); 20,454 mod 47 = 9, the 10th dua.
        assertEquals("10. Leaving the toilet (Sunan Abi Dawud 30; Jami' at-Tirmidhi 7)", o.items[2].second)
        assertEquals(listOf("3", "Before eating", FOOD, "Sahih al-Bukhari 5376; Sahih Muslim 2022", ""), o.rows[0])
        assertTrue(o.text!!.contains("بِسْمِ اللَّهِ أَوَّلَهُ وَآخِرَهُ"))
        val f = run(mapOf("favs" to "42, 3", "onlyFavs" to "true"))
        assertEquals("2 of 47 duas", f.items[0].second)
        assertEquals("2: 3, 42", f.items[3].second)
        assertEquals("1 / 1", f.items[1].second)
        assertEquals(DUAS[0], duaOfTheDay(LocalDate.of(1970, 1, 1)))
        assertEquals(DUAS[46], duaOfTheDay(LocalDate.of(1969, 12, 31)))
    }

    @Test fun favourites() {
        assertEquals(setOf(1, 3), parseFavourites("3, 1 3"))
        assertEquals(emptySet<Int>(), parseFavourites(" "))
        assertEquals("3, 12", toggleFavourite("12", 3))
        assertEquals("12", toggleFavourite("3, 12", 3))
        val c = copyText(DUAS[41])
        assertTrue(c.startsWith("Good in this world and the Hereafter (Guidance and the Hereafter)"))
        assertTrue(c.endsWith("Source: Qur'an, Al-Baqarah 2:201\nThe dua the Prophet ﷺ made most often (Sahih al-Bukhari 6389)."))
    }

    @Test fun badInput() {
        val e = assertThrows(InputError::class.java) { parseFavourites("3, two") }
        assertEquals("Enter a valid number for the favourite \"two\".", e.message)
        assertThrows(InputError::class.java) { parseFavourites("48") }
        assertThrows(InputError::class.java) { parseFavourites("1.5") }
        assertThrows(InputError::class.java) { search("0") }
        assertThrows(InputError::class.java) { search("x".repeat(61)) }
        assertThrows(InputError::class.java) { search("!!!") }
        assertThrows(InputError::class.java) { run(mapOf("date" to "2026-02-30")) }
        assertThrows(InputError::class.java) { run(mapOf("occasion" to "Shopping")) }
    }
}
