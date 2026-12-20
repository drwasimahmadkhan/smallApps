package com.smallapps.vocabularybuildermobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private fun run(m: Map<String, String> = emptyMap()) = spec.compute(spec.defaults() + ("today" to "2026-12-16") + m)

    @Test fun day16() {
        // 1 to 16 Dec is day 16; 2 a day -> words 31-32 (essential, evident).
        // Reviews: day 15 -> 29-30 (endure, enhance); day 13 -> 25-26; day 9 -> 17-18; day 2 -> 3-4; no day -14.
        val o = run()
        assertEquals("essential, evident", o.items[0].second)
        assertEquals("Day 16 (words 31-32 of 90)", o.items[1].second)
        assertEquals("endure, enhance, diligent, diminish, consequence, consistent, adequate, advocate", o.items[2].second)
        assertEquals("32 of 90 words", o.items[3].second)
        assertEquals(listOf("essential", "adjective", "absolutely necessary", "ضروری", "Water is essential for life.", "New"), o.rows[0])
        assertEquals("Review: new yesterday", o.rows[2][5]); assertEquals("Review: new 14 days ago", o.rows[9][5])
    }

    @Test fun firstDayAndQuiz() {
        val o = run(mapOf("start" to "2026-12-16", "perDay" to "1", "quiz" to "true"))
        assertEquals("abundant", o.items[0].second); assertEquals("Day 1 (word 1 of 90)", o.items[1].second); assertEquals("Nothing yet", o.items[2].second)
        assertEquals(listOf("abundant", "adjective", "?", "?", "Mangoes are abundant in Multan in June.", "New"), o.rows[0])
    }

    @Test fun wrapsAroundWithMyWords() {
        // 91 words (90 + 1 of mine), 3 a day: day 31 starts at word 91, then 1 and 2 again.
        val o = run(mapOf("start" to "2026-11-16", "perDay" to "3", "mine" to "serene = calm and peaceful = The lake was serene."))
        assertEquals("serene, abundant, accurate", o.items[0].second)
        assertEquals("Day 31 (words 91, 1, 2 of 91), round 2", o.items[1].second)
        assertEquals("All 91 words; now going round again", o.items[3].second)
        assertEquals(listOf(90, 0, 1), wordsFor(31, 3, WORDS + parseMine("x = y")))
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("start" to "2026-12-17")) }
        assertThrows(InputError::class.java) { run(mapOf("perDay" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("perDay" to "11")) }
        val e = assertThrows(InputError::class.java) { run(mapOf("mine" to "serene calm")) }
        assertTrue(e.message!!.contains("line 1"))
        assertEquals(WORDS.size, WORDS.map { it.word }.toSet().size)
    }
}
