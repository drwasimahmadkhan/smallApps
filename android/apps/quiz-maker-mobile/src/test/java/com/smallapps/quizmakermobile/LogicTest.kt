package com.smallapps.quizmakermobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun shareView() {
        val o = run()
        assertEquals("5", o.items[0].second)
        assertEquals("Reply with the letters, like 1a 2a 3a", o.items[2].second)
        val t = o.text!!
        assertTrue(t.startsWith("General Knowledge Quiz\n5 questions. Reply with your answers like 1a 2b.\n\n1. What is the capital of Pakistan?\n   a) Karachi\n   b) Islamabad\n"))
        assertFalse(t.contains("*")) // the right answers stay hidden
        assertTrue(t.endsWith("5. Water boils at 100 °C at sea level.\n   a) True\n   b) False"))
    }

    @Test fun checkAnswers() {
        // Key: 1b 2c 3a 4b 5a. Answers 1b 2a 3a 4b 5a get all but Q2: 4 / 5 = 80%.
        val o = run(mapOf("mode" to "Check answers"))
        assertEquals("4 / 5", o.items[0].second); assertEquals("80%", o.items[1].second)
        assertEquals("Pass (pass mark 50%)", o.items[2].second); assertEquals("Q2", o.items[3].second); assertEquals("None", o.items[4].second)
        assertEquals(listOf("2", "a) Allama Iqbal", "c) Hafeez Jalandhari", "0"), o.rows[1])
        // Only two answers in order, both right: 2 / 5 = 40%, below 50%.
        val p = run(mapOf("mode" to "Check answers", "answers" to "b, c"))
        assertEquals("2 / 5", p.items[0].second); assertEquals("40%", p.items[1].second)
        assertEquals("Not passed yet (pass mark 50%)", p.items[2].second); assertEquals("Q3, Q4, Q5", p.items[4].second)
    }

    @Test fun keyAndParsing() {
        val o = run(mapOf("mode" to "Answer key"))
        assertEquals("1b 2c 3a 4b 5a", o.items[2].second)
        assertTrue(o.text!!.contains("2. c) Hafeez Jalandhari"))
        val q = parseQuiz("Q1. Is the sky blue?\nA. Yes*\nB. No")
        assertEquals('a', q[0].answer); assertEquals("Yes", q[0].option('a'))
        assertEquals(listOf('c', null, 'b'), parseAnswers("1-c 3:B", parseQuiz("Q: x\na) 1\nb) 2\nc) 3 *\nQ: y\na) 1 *\nb) 2\nQ: z\na) 1\nb) 2 *")))
    }

    @Test fun badInput() {
        val e = assertThrows(InputError::class.java) { parseQuiz("Q: 2 + 2?\na) 3\nb) 4") }
        assertTrue(e.message!!.contains("put * after the right option"))
        assertThrows(InputError::class.java) { parseQuiz("Q: 2 + 2?\na) 3 *\nb) 4 *") }
        assertThrows(InputError::class.java) { parseQuiz("Q: 2 + 2?\na) 4 *") }
        assertThrows(InputError::class.java) { parseQuiz("What is 2 + 2?\na) 4 *\nb) 5") }
        assertThrows(InputError::class.java) { parseQuiz("") }
        val quiz = parseQuiz("Q: x\na) 1 *\nb) 2")
        assertThrows(InputError::class.java) { parseAnswers("1c", quiz) }
        assertThrows(InputError::class.java) { parseAnswers("a b", quiz) }
        assertThrows(InputError::class.java) { parseAnswers("1a 1b", quiz) }
        assertThrows(InputError::class.java) { run(mapOf("pass" to "150")) }
    }
}
