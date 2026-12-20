package com.smallapps.flashcardsmobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val today = LocalDate.parse("2026-12-16")
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun dueCards() {
        // Waits 1, 2, 4, 8, 16 days. #1 box 3 from 12 Dec + 4 = 16 Dec (due); #2 box 1 from 15 Dec + 1 = 16 Dec (due);
        // #3 box 5 from 5 Dec + 16 = 21 Dec; #4 box 2 from 14 Dec + 2 = 16 Dec (due); #5 box 4 from 10 Dec + 8 = 18 Dec;
        // #6 is new (due); #7 box 2 from 15 Dec + 2 = 17 Dec.
        val o = run()
        assertEquals("4 cards: #1, #2, #4, #6", o.items[0].second)
        assertEquals("Not marked yet", o.items[1].second)
        assertEquals("2026-12-17 (1 card)", o.items[3].second)
        assertEquals("1 card", o.items[4].second); assertEquals("1 card of 7", o.items[5].second)
        assertEquals("Study now:\n1. Capital of Turkey\n2. Largest planet\n4. Quaid-e-Azam was born in\n6. Photosynthesis needs", o.text)
        assertEquals(listOf("1", "Capital of Turkey", "•••", "3", "Now", "Due"), o.rows[0])
        assertEquals(listOf("3", "H2O is", "•••", "5", "2026-12-21", ""), o.rows[2])
    }

    @Test fun afterStudying() {
        // Right: #1 box 3 -> 4 (next 16 + 8 = 24 Dec), #2 -> box 2 (18 Dec), #6 -> box 2 (18 Dec). Wrong: #4 -> box 1 (17 Dec).
        // 17 Dec then has #4 and #7.
        val o = run(mapOf("right" to "1, 2, #6", "wrong" to "4", "show" to "true"))
        assertEquals("3 of 4 right (75%)", o.items[1].second)
        assertEquals("Nothing", o.items[2].second)
        assertEquals("2026-12-17 (2 cards)", o.items[3].second)
        assertEquals("0 cards", o.items[4].second)
        assertEquals(listOf("1", "Capital of Turkey", "Ankara", "4", "2026-12-24", "Right, now box 4"), o.rows[0])
        assertEquals(listOf("4", "Quaid-e-Azam was born in", "1876, Karachi", "1", "2026-12-17", "Wrong, back to box 1"), o.rows[3])
        assertEquals("Photosynthesis needs | Sunlight, water, carbon dioxide | 2 | 2026-12-16", o.text!!.lines()[6])
    }

    @Test fun topBoxStays() {
        val c = Card("Q", "A", 5, LocalDate.parse("2026-12-01"))
        assertEquals(5, review(c, true, 5, today).box); assertEquals(1, review(c, false, 5, today).box)
        assertEquals(LocalDate.parse("2026-12-17"), review(c, false, 5, today).next(listOf(1, 2, 4, 8, 16)))
        assertEquals(listOf(1, 3), parseIntervals("1 3"))
    }

    @Test fun studiedAheadAndFewerBoxes() {
        // #3 is in the top box (5) and not due until 21 Dec; marking it right today keeps it in box 5 and the next review is 16 + 16 days = 1 Jan 2027.
        val o = run(mapOf("right" to "3", "show" to "true"))
        assertEquals(listOf("3", "H2O is", "Water", "5", "2027-01-01", "Right, now box 5"), o.rows[2])
        assertEquals("1 of 1 right (100%)", o.items[1].second)
        // With only 3 boxes, card 3 (saved in box 5) is refused with a clear message rather than crashing.
        val e = assertThrows(InputError::class.java) { run(mapOf("intervals" to "1, 3, 7")) }
        assertEquals("The box of card 3 must be at most 3.", e.message)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseDeck("", 5, today) }
        assertThrows(InputError::class.java) { parseDeck("Just a question", 5, today) }
        assertThrows(InputError::class.java) { parseDeck("Q | A | 6", 5, today) }
        assertThrows(InputError::class.java) { parseDeck("Q | A | 2 | 2026-12-20", 5, today) }
        assertThrows(InputError::class.java) { parseIntervals("1") }
        assertThrows(InputError::class.java) { run(mapOf("right" to "9")) }
        assertThrows(InputError::class.java) { run(mapOf("right" to "1", "wrong" to "1")) }
        assertThrows(InputError::class.java) { run(mapOf("right" to "one")) }
    }
}
