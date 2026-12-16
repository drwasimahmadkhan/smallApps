package com.smallapps.chorerotation

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun weekly() {
        // Start Mon 7 Dec; 16 Dec is 9 days later -> turn 1 (14-20 Dec). Chore i goes to person (i + 1) mod 3:
        // dishes Sara, sweep Hamza, rubbish Ali, plants Sara. Turn 2: Hamza, Ali, Sara, Hamza. Turn 3: Ali, Sara, Hamza, Ali.
        val o = run()
        assertEquals("2026-12-14 to 2026-12-20", o.items[0].second)
        assertEquals("Monday, 21 December 2026", o.items[1].second)
        assertEquals("Ali 1, Sara 2, Hamza 1", o.items[2].second)
        assertEquals("Nobody", o.items[3].second)
        assertEquals("3 weeks", o.items[4].second)
        assertEquals(listOf("Chore", "This week", "2026-12-21", "2026-12-28"), o.columns)
        assertEquals(listOf("Wash dishes", "Sara", "Hamza", "Ali"), o.rows[0])
        assertEquals(listOf("Water the plants", "Sara", "Hamza", "Ali"), o.rows[3])
        assertTrue(o.note.endsWith("one chore more than others."))
    }

    @Test fun daily() {
        // Daily from 7 Dec: 16 Dec is turn 9, and 9 mod 2 = 1, so dishes go to Bano and sweeping to Asif.
        val o = run(mapOf("every" to "Day", "people" to "Asif, Bano", "chores" to "Dishes\nSweep", "ahead" to "2"))
        assertEquals("2026-12-16", o.items[0].second)
        assertEquals(listOf("Dishes", "Bano", "Asif"), o.rows[0])
        assertEquals(listOf("Chore", "This day", "2026-12-17"), o.columns)
        assertTrue(o.note.endsWith("evens out."))
    }

    @Test fun morePeopleThanChores() {
        val o = run(mapOf("people" to "A, B, C, D", "chores" to "Cook", "today" to "2026-12-07"))
        assertEquals("A 1, B 0, C 0, D 0", o.items[2].second); assertEquals("B, C, D", o.items[3].second)
    }

    @Test fun rule() { assertEquals(0, assign(2, 1L, 3)); assertEquals(2, assign(0, 5L, 3)) }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parsePeople(" , ") }
        assertThrows(InputError::class.java) { parsePeople("Ali, ali") }
        assertThrows(InputError::class.java) { parseChores("") }
        assertThrows(InputError::class.java) { run(mapOf("ahead" to "9")) }
        val e = assertThrows(InputError::class.java) { run(mapOf("start" to "2026-12-20")) }
        assertTrue(e.message!!.contains("after today"))
    }
}
