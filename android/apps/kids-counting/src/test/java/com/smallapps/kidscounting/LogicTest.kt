package com.smallapps.kidscounting

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private fun run(m: Map<String, String> = emptyMap()) = spec.compute(spec.defaults() + m)
    private fun nums(s: String) = Regex("\\d+").findAll(s).map { it.value.toInt() }.toList()

    @Test fun wordsAndDigits() {
        assertEquals("seventeen", numberWord(17)); assertEquals("forty-five", numberWord(45))
        assertEquals("ninety", numberWord(90)); assertEquals("one hundred", numberWord(100)); assertEquals("zero", numberWord(0))
        assertEquals("۲۵", urduDigits("25")); assertEquals("25", westernDigits("۲۵"))
        assertEquals("🍎🍎🍎🍎🍎 🍎🍎", objects("🍎", 7))
    }

    @Test fun everyQuestionHasTheRightAnswer() {
        for (seed in 1..20) for (level in 0..2) {
            val max = listOf(10, 20, 100)[level]
            makeQuestions(0, level, seed, 5, false).forEach { q ->
                val e = THINGS.first { q.prompt.contains(it.second) }.first
                assertEquals(q.prompt.split(e).size - 1, q.answer)
            }
            makeQuestions(1, level, seed, 5, false).forEach { q -> val n = nums(q.prompt); assertEquals(n[2] + 1, q.answer); assertEquals(n[0] + 1, n[1]) }
            makeQuestions(2, level, seed, 5, false).forEach { q -> assertEquals(nums(q.prompt)[0] - 1, q.answer) }
            makeQuestions(3, level, seed, 5, false).forEach { q -> val n = nums(q.prompt); assertTrue(n[0] != n[1]); assertEquals(maxOf(n[0], n[1]), q.answer) }
            makeQuestions(4, level, seed, 5, false).forEach { q -> val n = nums(q.prompt); assertEquals(n[0] + n[1], q.answer) }
            makeQuestions(5, level, seed, 5, false).forEach { q -> val n = nums(q.prompt); assertEquals(n[0] - n[1], q.answer) }
            makeQuestions(6, level, seed, 5, false).forEach { q -> val n = nums(q.prompt); assertEquals(n[3] + n[0], q.answer) }
            makeQuestions(7, level, seed, 5, false).forEach { q -> assertTrue(q.prompt.endsWith(": " + numberWord(q.answer))) }
            (0..7).forEach { g -> makeQuestions(g, level, seed, 5, false).forEach { q -> assertTrue(q.answer in 0..max) } }
        }
    }

    @Test fun scoring() {
        val qs = makeQuestions(4, 1, 3, 5, false)
        // First right, second wrong (one too many), third skipped, last two not typed yet -> 1 right, 2 answered.
        val o = run(mapOf("game" to "Add", "level" to "1 to 20", "round" to "3", "answers" to "${qs[0].answer}, ${qs[1].answer + 1} ?", "reveal" to "true"))
        assertEquals("1 of 5 ⭐☆☆☆☆", o.items[0].second)
        assertEquals("2 of 5", o.items[1].second)
        assertEquals("Question 3: " + qs[2].prompt, o.items[2].second)
        assertEquals(listOf("Right!", "Try again", "—"), o.rows.take(3).map { it[3] })
        assertEquals("${qs[0].answer} (${numberWord(qs[0].answer)})", o.rows[0][4])
        // Urdu digits are read as answers too.
        assertEquals(listOf(7, 12, null), parseAnswers("۷ ١٢ ?", 3))
    }

    @Test fun bad() {
        val e = assertThrows(InputError::class.java) { parseAnswers("3 seven", 5) }
        assertTrue(e.message!!.contains("Answer 2"))
        assertThrows(InputError::class.java) { parseAnswers("1 2 3 4 5 6", 5) }
        assertThrows(InputError::class.java) { parseAnswers("-3", 5) }
        assertThrows(InputError::class.java) { run(mapOf("round" to "0")) }
        assertThrows(InputError::class.java) { numberWord(101) }
    }
}
