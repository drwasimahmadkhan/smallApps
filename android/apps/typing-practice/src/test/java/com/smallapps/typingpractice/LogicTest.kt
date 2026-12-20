package com.smallapps.typingpractice

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private fun run(m: Map<String, String> = emptyMap()) = spec.compute(spec.defaults() + m)

    @Test fun timedPangram() {
        // "jumsp" needs 2 changes and the full stop is missing: 3 mistakes in 44 characters -> 93.2%.
        // 43 characters in 15 s: 43 / 5 / 0.25 min = 34.4 wpm; minus 3 / 0.25 = 12 -> 22.4 wpm.
        val o = run(mapOf("typed" to "The quick brown fox jumsp over the lazy dog", "seconds" to "15"))
        assertEquals("22.4 words a minute (after mistakes)", o.items[0].second)
        assertEquals("93.2%", o.items[1].second)
        assertEquals("3 letters (missing, extra or wrong)", o.items[2].second)
        assertEquals("34.4 words a minute", o.items[3].second)
        assertEquals("jumps, dog.", o.items[4].second)
        assertEquals(listOf(listOf("jumps", "jumsp"), listOf("dog.", "dog")), o.rows)
    }

    @Test fun perfectUntimedAndEmpty() {
        val o = run(mapOf("typed" to "The  quick brown fox jumps over the lazy dog."))
        assertEquals("Not timed", o.items[0].second); assertEquals("100.0%", o.items[1].second); assertEquals("None, perfect!", o.items[4].second)
        val e = run()
        assertEquals("Pangram, 44 characters, 9 words", e.items[1].second); assertEquals("The quick brown fox jumps over the lazy dog.", e.text)
    }

    @Test fun missedAndExtraWords() {
        assertEquals(3, charErrors("kitten", "sitting"))
        val o = run(mapOf("drill" to "My own text", "own" to "one two three four", "typed" to "one three four five"))
        assertEquals(listOf(listOf("two", "(missed)"), listOf("(nothing)", "five")), o.rows)
        assertEquals("two", o.items[4].second)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("typed" to "x", "seconds" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("typed" to "x", "seconds" to "fast")) }
        val e = assertThrows(InputError::class.java) { run(mapOf("typed" to "x", "seconds" to "1,5")) }
        assertTrue(e.message!!.contains("without commas"))
        assertThrows(InputError::class.java) { run(mapOf("drill" to "My own text")) }
    }
}
