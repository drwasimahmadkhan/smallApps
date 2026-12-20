package com.smallapps.kidsabc

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private fun run(m: Map<String, String> = emptyMap()) = spec.compute(spec.defaults() + m)

    @Test fun learnChart() {
        val o = run(mapOf("from" to "a", "to" to "E"))
        // A, B, C, D, E: five letters, vowels A and E.
        assertEquals("A to E (5 letters)", o.items[0].second)
        assertEquals("A, E", o.items[1].second)
        assertEquals("A: name \"ay\", sound /a/ as in apple", o.items[2].second)
        assertEquals(listOf("C c", "see", "/k/ as in cat (also /s/ as in city)", "🐱 Cat"), o.rows[2])
        assertEquals(26, LETTERS.size)
        assertEquals(('A'..'Z').toList(), LETTERS.map { it.upper })
        // Every picture word starts with its letter, except X (box ends in x).
        LETTERS.filter { it.upper != 'X' }.forEach { assertEquals(it.upper, it.word[0]) }
        assertEquals("zed", LETTERS.last().name)
    }

    @Test fun questionsHaveTheRightAnswers() {
        for (round in 1..30) {
            makeQuestions(2, 'A', 'Z', round).forEach { q ->
                val shown = q.prompt.split(", ")
                assertEquals(shown[1][0] + 1, q.answer); assertEquals(shown[0][0] + 1, shown[1][0])
            }
            makeQuestions(3, 'C', 'H', round).forEach { q ->
                val shown = q.prompt.split(", ")
                assertEquals(shown[1][0] - 1, q.answer); assertTrue(q.answer in 'C'..'H')
            }
            makeQuestions(1, 'V', 'Z', round).forEach { q -> assertTrue(q.answer != 'X'); assertTrue(q.prompt.contains(" ${q.answer}")) }
            makeQuestions(4, 'A', 'Z', round).forEach { q -> assertTrue(q.exactCase) }
            assertEquals(5, makeQuestions(2, 'A', 'C', round).size) // only one question fits (A, B, ?), so it repeats
        }
        // The same round gives the same questions; another round may differ.
        assertEquals(makeQuestions(1, 'A', 'Z', 4), makeQuestions(1, 'A', 'Z', 4))
    }

    @Test fun scoring() {
        val qs = listOf(Q("A, B, ?", 'C'), Q("Small letter for G?", 'g', exactCase = true), Q("Capital letter for q?", 'Q', exactCase = true))
        val ans = parseAnswers("c G ?", 3)
        assertEquals(listOf('c', 'G', null), ans)
        assertTrue(isRight(qs[0], ans[0]))      // c for C: case does not matter here
        assertFalse(isRight(qs[1], ans[1]))     // G is not the small letter g
        assertFalse(isRight(qs[2], ans[2]))     // skipped
        val real = makeQuestions(2, 'A', 'Z', 2)
        val o = run(mapOf("game" to GAMES[2], "round" to "2", "answers" to "${real[0].answer} ${real[1].answer + 1}", "reveal" to "true"))
        assertEquals("1 of 5 ⭐☆☆☆☆", o.items[0].second)
        assertEquals("2 of 5", o.items[1].second)
        assertEquals(listOf("Right!", "Try again", "—"), o.rows.take(3).map { it[3] })
        assertEquals(real[0].answer.toString(), o.rows[0][4])
    }

    @Test fun badInput() {
        val e = assertThrows(InputError::class.java) { run(mapOf("from" to "M", "to" to "C")) }
        assertTrue(e.message!!.contains("after From letter"))
        assertThrows(InputError::class.java) { run(mapOf("from" to "AB")) }
        assertThrows(InputError::class.java) { run(mapOf("from" to "5")) }
        assertThrows(InputError::class.java) { run(mapOf("game" to GAMES[2], "from" to "A", "to" to "B")) }
        assertThrows(InputError::class.java) { run(mapOf("game" to GAMES[1], "from" to "X", "to" to "X")) }
        val a = assertThrows(InputError::class.java) { run(mapOf("game" to GAMES[2], "answers" to "c 7")) }
        assertTrue(a.message!!.contains("Answer 2"))
        assertThrows(InputError::class.java) { parseAnswers("a b c d e f", 5) }
        assertThrows(InputError::class.java) { run(mapOf("game" to GAMES[2], "round" to "0")) }
    }
}
