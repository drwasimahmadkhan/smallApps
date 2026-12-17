package com.smallapps.unitcirclequiz

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

import kotlin.math.sqrt
class LogicTest {
    @Test fun defaultCorrect() { val s = buildSpec(); val o = s.compute(s.defaults()); assertEquals("Correct", o.items[0].second); assertEquals("−1/2", o.items[1].second) }
    @Test fun forms() {
        assertEquals(sqrt(3.0) / 2, readAnswer("sqrt(3)/2")!!, 1e-12); assertEquals(sqrt(2.0) / 2, readAnswer("1/√2")!!, 1e-12)
        assertEquals(sqrt(3.0) / 3, readAnswer("2√3/6")!!, 1e-12); assertEquals(null, readAnswer("undefined"))
    }
    @Test fun tan90() { val s = buildSpec(); assertEquals("Correct", s.compute(mapOf("fn" to "tan", "deg" to "90° (π/2)", "ans" to "undefined")).items[0].second) }
    @Test fun wrongSign() { val s = buildSpec(); assertEquals("Not quite", s.compute(mapOf("fn" to "cos", "deg" to "120° (2π/3)", "ans" to "1/2")).items[0].second) }
    @Test fun table() {
        val s = buildSpec()
        val o = s.compute(s.defaults() + ("show" to "true")); assertEquals(listOf("315° (7π/4)", "−√2/2", "√2/2", "−1"), o.rows[14])
        assertTrue(s.compute(s.defaults()).rows.isEmpty())
    }
    @Test fun wrongAnswerStaysHidden() {
        // cos 150° = −√3/2 (quadrant II, reference angle 30°); a wrong answer does not reveal it unless asked.
        val s = buildSpec(); val q = mapOf("fn" to "cos", "deg" to "150° (5π/6)", "ans" to "1/2")
        val o = s.compute(q)
        assertEquals("Not quite", o.items[0].second); assertTrue(o.items[1].second.startsWith("Hidden"))
        assertEquals("150° is in quadrant 2, where only sin is positive. Its reference angle is 30°, so use cos 30° with the right sign.", o.items[3].second)
        assertEquals("−√3/2", s.compute(q + ("show" to "true")).items[1].second)
        assertEquals("-0.8660", s.compute(q + ("show" to "true")).items[2].second)
    }
    @Test fun garbage() {
        assertThrows(InputError::class.java) { readAnswer("abc") }; assertThrows(InputError::class.java) { readAnswer("1/0") }; assertThrows(InputError::class.java) { readAnswer("") }
        // An angle that is not on the list is refused instead of crashing.
        assertThrows(InputError::class.java) { buildSpec().compute(mapOf("fn" to "sin", "deg" to "37° (x)", "ans" to "1")) }
    }
    @Test fun decimals() { val s = buildSpec(); assertEquals("Correct", s.compute(mapOf("fn" to "cos", "deg" to "30° (π/6)", "ans" to "0.866")).items[0].second); assertEquals("√3", s.compute(mapOf("fn" to "tan", "deg" to "60° (π/3)", "ans" to "1", "show" to "true")).items[1].second) }
}
