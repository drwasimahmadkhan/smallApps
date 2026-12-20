package com.smallapps.spellingbee

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private fun run(m: Map<String, String> = emptyMap()) = spec.compute(spec.defaults() + m)

    @Test fun distanceAndHints() {
        assertEquals(3, distance("kitten", "sitting"))   // the textbook example: k->s, e->i, add g
        assertEquals(0, distance("cat", "cat"))
        assertEquals(3, distance("", "cat"))
        assertEquals(2, distance("receive", "recieve"))  // two letters swapped places = two changes
        assertEquals("1 letter off; first mistake at letter 4", hint("necessary", "neccessary"))
        assertEquals("2 letters off; first mistake at letter 4", hint("receive", "recieve"))
        assertEquals("1 letter off; first mistake at letter 4", hint("ship", "shi")) // missing last letter
    }

    @Test fun scoringOwnWords() {
        val own = "cat\ndog | The dog barks.\nsun\nCAT"
        assertEquals(listOf("cat", "dog", "sun"), parseOwnWords(own).map { it.word }) // repeat CAT kept once
        val order = pickWords(parseOwnWords(own), 5, 3).map { it.word }
        assertEquals(setOf("cat", "dog", "sun"), order.toSet())
        // First right (in capitals), second wrong, third skipped.
        val wrongOf = mapOf("cat" to "kat", "dog" to "dgo", "sun" to "son")
        val o = run(mapOf("list" to "My own words", "own" to own, "count" to "3", "round" to "5",
            "spellings" to "${order[0].uppercase()}, ${wrongOf[order[1]]}"))
        assertEquals("1 of 3 (50% of those spelt)", o.items[0].second)
        assertEquals("Word 3 of 3: ask the reader to say it", o.items[1].second)
        assertEquals(order[1], o.items[2].second)
        assertEquals("Right!", o.rows[0][3])
        // Worked by hand: kat for cat (k for c at letter 1), dgo for dog (o and g swapped: 2 changes), son for sun (letter 2).
        val hints = mapOf("cat" to "1 letter off; first mistake at letter 1", "dog" to "2 letters off; first mistake at letter 2", "sun" to "1 letter off; first mistake at letter 2")
        assertEquals(hints[order[1]], o.rows[1][3])
        assertEquals("", o.rows[2][4]) // the right spelling stays hidden until spelt
        assertNull(o.text)
    }

    @Test fun builtInLists() {
        assertEquals(3, BUILT_IN.size)
        BUILT_IN.forEach { l -> assertEquals(20, l.size); assertEquals(20, l.map { it.word.lowercase() }.toSet().size) }
        assertTrue(isRight(BUILT_IN[2].first { it.word == "neighbour" }, "neighbor"))
        assertFalse(isRight(Word("receive"), "recieve"))
        val o = run(mapOf("list" to "Hard (Class 6-8)", "count" to "4", "show" to "true"))
        assertEquals(4, o.rows.size)
        assertTrue(o.text!!.startsWith("For the reader:\n1. "))
        assertTrue(o.items[1].second.startsWith("Word 1: read \""))
        assertEquals(o.rows[0][4].count { it.isLetter() }.toString(), o.rows[0][1])
    }

    @Test fun badInput() {
        val e = assertThrows(InputError::class.java) { run(mapOf("spellings" to "cat, d0g")) }
        assertTrue(e.message!!.contains("Spelling 2"))
        assertThrows(InputError::class.java) { run(mapOf("count" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("count" to "abc")) }
        assertThrows(InputError::class.java) { run(mapOf("list" to "My own words", "own" to "  ")) }
        assertThrows(InputError::class.java) { parseOwnWords("ice cream") }
        assertThrows(InputError::class.java) { parseSpellings("a b c", 2) }
    }
}
