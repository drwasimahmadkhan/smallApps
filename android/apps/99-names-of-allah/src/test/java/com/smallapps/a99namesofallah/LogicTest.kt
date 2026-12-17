package com.smallapps.a99namesofallah

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val s = buildSpec()
    private fun run(m: Map<String, String> = emptyMap()) = s.compute(s.defaults() + ("date" to "2026-12-16") + m)

    // Checked against the Tirmidhi list: 1 Ar-Rahman, 2 Ar-Rahim, 67 Al-Ahad, 84 Malik-ul-Mulk, 85 Dhul-Jalali wal-Ikram, 99 As-Sabur.
    @Test fun listIsCompleteAndOrdered() {
        assertEquals(99, NAMES.size); assertEquals((1..99).toList(), NAMES.map { it.no })
        assertEquals(99, NAMES.map { it.arabic }.toSet().size); assertEquals(99, NAMES.map { it.name }.toSet().size)
        assertEquals("الرحمن", NAMES[0].arabic); assertEquals("Ar-Rahim", NAMES[1].name)
        assertEquals("Al-Ahad", NAMES[66].name); assertEquals("مالك الملك", NAMES[83].arabic)
        assertEquals("Dhul-Jalali wal-Ikram", NAMES[84].name); assertEquals("الصبور", NAMES[98].arabic)
    }

    @Test fun searching() {
        assertEquals(listOf(1), search("rahman").map { it.no }); assertEquals(listOf(1), search("Ar-Rahman").map { it.no })
        assertEquals(listOf(14, 34), search("forgiving").map { it.no }) // Al-Ghaffar, Al-Ghafur
        assertEquals(listOf(93), search("النور").map { it.no }); assertEquals(listOf(40), search("40").map { it.no })
        assertEquals(listOf(19, 32), search("Al-Alim").map { it.no }) // Al-Alim, and Al-Halim contains "alim"
    }

    @Test fun screen() {
        // 20803 days from 1970-01-01 to 2026-12-16; 20803 mod 99 = 13, so the 14th name, Al-Ghaffar.
        val o = run(mapOf("learned" to "12", "from" to "10", "to" to "15"))
        assertEquals("6 of 99", o.items[0].second)
        assertEquals("14. Al-Ghaffar (الغفار): The Ever-Forgiving", o.items[1].second)
        assertEquals("12 of 99 (12%)", o.items[2].second); assertTrue(o.items[3].second.startsWith("13. Al-Musawwir"))
        assertEquals(listOf("12", "البارئ", "Al-Bari", "The Maker, The Producer", "Yes"), o.rows[2]); assertEquals("", o.rows[3][4])
        assertEquals(nameOfTheDay(LocalDate.of(2026, 12, 17)).no, 15)
    }

    @Test fun emptyResultsAndAllLearned() {
        assertEquals("No name matches. Try another spelling, like Raheem or Rahim.", run(mapOf("search" to "zzz")).items[0].second)
        assertEquals("All 99 learned. MashaAllah!", run(mapOf("learned" to "99")).items[3].second)
        assertEquals(99, run().rows.size)
        assertTrue(run().note.contains("al-Tirmidhi (Jami' at-Tirmidhi, hadith 3507)"))
        // Searching by number 99 gives the last name; "Malik" finds Al-Malik (3) and Malik-ul-Mulk (84).
        assertEquals("As-Sabur", search("99").single().name)
        assertEquals(listOf(3, 84), search("Malik").map { it.no })
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { search("100") }
        assertThrows(InputError::class.java) { search("0") }
        assertThrows(InputError::class.java) { search("---") }
        assertThrows(InputError::class.java) { run(mapOf("from" to "50", "to" to "10")) }
        assertThrows(InputError::class.java) { run(mapOf("learned" to "-1")) }
        val e = assertThrows(InputError::class.java) { run(mapOf("to" to "abc")) }
        assertEquals("Enter a valid number for Show to.", e.message)
    }
}
