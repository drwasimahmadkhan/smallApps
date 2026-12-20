package com.smallapps.mathquiz

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    /** Works the question out from its printed text, independently of the app. */
    private fun solve(s: String): Long {
        val (a, op, b) = s.split(" ")
        val x = a.toLong(); val y = b.toLong()
        return when (op) { "+" -> x + y; "-" -> x - y; "×" -> x * y; else -> { assertEquals("divides exactly: $s", 0L, x % y); x / y } }
    }

    @Test fun handChecked() {
        assertEquals(15, Q(7, '+', 8).answer); assertEquals(3, Q(10, '-', 7).answer); assertEquals(56, Q(7, '×', 8).answer); assertEquals(9, Q(63, '÷', 7).answer)
        assertEquals(75, parseSeconds("1:15")); assertEquals(90, parseSeconds("90"))
        assertEquals(listOf(12L, null, 30L), parseAnswers("12, , 30", 10)); assertEquals(listOf(4L, 5L), parseAnswers("4 5", 10))
    }

    @Test fun scoring() {
        // Answer the 10 mixed questions correctly except #3 (one too many) and leave #10 empty: 8 of 9 right = 89%.
        // 1:30 = 90 s for 9 answers = 10 s each, 4 s over the 6 s target.
        val qs = run().text!!.lines().map { it.substringAfter(". ").removeSuffix(" = ?") }
        assertEquals(10, qs.size); assertEquals(10, qs.toSet().size)
        val ans = qs.mapIndexed { i, q -> when (i) { 2 -> "${solve(q) + 1}"; 9 -> ""; else -> "${solve(q)}" } }.joinToString(", ")
        val o = run(mapOf("answers" to ans, "time" to "1:30"))
        assertEquals("8 of 9 right (89%)", o.items[0].second)
        assertEquals("1: #10", o.items[1].second)
        assertEquals("10 s (1:30 for 9 answers)", o.items[2].second)
        assertEquals("4 s slower than your target", o.items[3].second)
        assertEquals("Finish all 10 questions", o.items[4].second)
        assertEquals("#3 ${qs[2]} = ${solve(qs[2])} (you wrote ${solve(qs[2]) + 1})", o.items[5].second)
        assertEquals("✗", o.rows[2][4]); assertEquals("?", o.rows[9][3])
        val all = run(mapOf("answers" to qs.joinToString(" ") { "${solve(it)}" }, "time" to "50"))
        assertEquals("10 of 10 right (100%)", all.items[0].second); assertEquals("Excellent. Try the next level", all.items[4].second)
    }

    @Test fun questionsAreFair() {
        for (op in OPS) for (lv in LEVELS.indices) {
            val qs = makeQuiz(op, lv, 30, 7)
            assertEquals(30, qs.size)
            qs.forEach { q -> val r = solve("$q"); assertTrue("not below zero: $q", r >= 0) }
            if (op == "Division") assertTrue(qs.all { it.op == '÷' })
        }
        assertEquals(makeQuiz("Mixed", 1, 10, 3), makeQuiz("Mixed", 1, 10, 3))
        assertNotEquals(makeQuiz("Mixed", 1, 10, 3), makeQuiz("Mixed", 1, 10, 4))
        assertTrue(makeQuiz("Addition", 2, 10, 1).all { it.a in 100..999 && it.b in 100..999 })
    }

    @Test fun timeWithoutAnswersAndOneAnswer() {
        // A time typed before any answer must not claim it needs a time.
        assertEquals("Type your answers to see your speed", run(mapOf("time" to "0:30")).items[2].second)
        // One answer in 7 s: 7 s each, 1 s over a 6 s target; the clock part is 0:07 for 1 answer.
        val first = run().text!!.lines()[0].substringAfter(". ").removeSuffix(" = ?")
        val o = run(mapOf("answers" to "${solve(first)}", "time" to "7"))
        assertEquals("7 s (0:07 for 1 answer)", o.items[2].second); assertEquals("1 s slower than your target", o.items[3].second)
        assertEquals("1 of 1 right (100%)", o.items[0].second)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("answers" to "1,2,3,4,5,6,7,8,9,10,11")) }
        assertThrows(InputError::class.java) { run(mapOf("answers" to "12, abc")) }
        assertThrows(InputError::class.java) { run(mapOf("answers" to "2.5")) }
        assertThrows(InputError::class.java) { run(mapOf("time" to "1:75")) }
        assertThrows(InputError::class.java) { run(mapOf("time" to "fast")) }
        assertThrows(InputError::class.java) { run(mapOf("count" to "4")) }
        assertThrows(InputError::class.java) { run(mapOf("target" to "0")) }
    }
}
