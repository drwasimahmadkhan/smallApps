package com.smallapps.quotescollection

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private fun run(m: Map<String, String> = emptyMap()) = spec.compute(spec.defaults() + ("date" to "2026-12-16") + m)

    @Test fun summaryOfTheDefaultList() {
        val o = run()
        assertEquals("5 quotes, 2 favourites", o.items[0].second)
        assertEquals("All 5", o.items[1].second)
        assertEquals("Benjamin Franklin (2), 4 people in all", o.items[2].second)
        // work on lines 1, 3, 4; learning on 2 and 5; family and time once each.
        assertEquals("work 3, learning 2, family 1, time 1", o.items[3].second)
        assertEquals("None", o.items[4].second)
        // Epoch day 20,803 is odd, so the second of the two favourites (line 4).
        assertEquals("“Mehnat ka phal meetha hota hai.” — Ammi (from your favourites)", o.items[5].second)
        assertEquals(listOf("1", "★", "Well done is better than well said.", "Benjamin Franklin", "work"), o.rows[0])
    }

    @Test fun searchTagAndOrder() {
        val s = run(mapOf("search" to "FRANKLIN"))
        assertEquals("2 of 5", s.items[1].second)
        assertEquals(listOf("1", "3"), s.rows.map { it[0] })
        assertEquals(listOf("1", "4"), run(mapOf("tag" to "#Work", "show" to "Favourites only")).rows.map { it[0] })
        assertEquals(listOf("2", "5"), run(mapOf("search" to "knowledge")).rows.map { it[0] })
        assertEquals(listOf("4"), run(mapOf("search" to "meetha family")).rows.map { it[0] }) // every word must match
        // Lengths counted by hand: 26 (Bacon), 31 (line 3), 31 (line 4), 35 (line 1), 45 (Einstein).
        assertEquals(listOf("5", "3", "4", "1", "2"), run(mapOf("sort" to "Shortest first")).rows.map { it[0] })
        assertEquals(listOf("2", "4", "1", "3", "5"), run(mapOf("sort" to "By who said it")).rows.map { it[0] }) // Albert, Ammi, Benjamin, Francis
        assertEquals(listOf("1", "4", "2", "3", "5"), run(mapOf("sort" to "Favourites first")).rows.map { it[0] })
        val none = run(mapOf("search" to "unicorn"))
        assertEquals("0 of 5", none.items[1].second)
        assertTrue(none.text!!.startsWith("No quotes match"))
    }

    @Test fun parsingAndRepeats() {
        val q = parseQuotes("“Be kind.”\n\n*Be kind!|Me|a, #B b")
        assertEquals("Unknown", q[0].by)
        assertEquals(3, q[1].line)
        assertEquals(listOf("a", "b"), q[1].tags)
        assertEquals(listOf(1 to 3), repeats(q))
        val o = run(mapOf("quotes" to "Patience pays. | Nani\nPatience, pays!"))
        assertEquals("lines 1 and 2", o.items[4].second)
        // No favourites, so the day's quote comes from all of them: 20,803 is odd, so line 2.
        assertEquals("“Patience, pays!” — Unknown", o.items[5].second)
    }

    @Test fun badInput() {
        assertThrows(InputError::class.java) { run(mapOf("quotes" to "  \n ")) }
        val e = assertThrows(InputError::class.java) { run(mapOf("quotes" to "ok | me\n | nobody")) }
        assertTrue(e.message!!.startsWith("Line 2"))
        assertThrows(InputError::class.java) { parseQuotes("a | b | c | d") }
        assertThrows(InputError::class.java) { parseQuotes("a | b | work!") }
        assertThrows(InputError::class.java) { parseQuotes("x".repeat(501)) }
        assertThrows(InputError::class.java) { run(mapOf("tag" to "two words")) }
        assertThrows(InputError::class.java) { run(mapOf("date" to "yesterday")) }
    }
}
