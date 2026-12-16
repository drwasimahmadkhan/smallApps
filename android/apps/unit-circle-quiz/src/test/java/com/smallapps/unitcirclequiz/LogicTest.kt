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
    @Test fun table() { val o = buildSpec().compute(buildSpec().defaults()); assertEquals(listOf("315° (7π/4)", "−√2/2", "√2/2", "−1"), o.rows[14]) }
    @Test fun garbage() { assertThrows(InputError::class.java) { readAnswer("abc") }; assertThrows(InputError::class.java) { readAnswer("1/0") }; assertThrows(InputError::class.java) { readAnswer("") } }
    @Test fun decimals() { val s = buildSpec(); assertEquals("Correct", s.compute(mapOf("fn" to "cos", "deg" to "30° (π/6)", "ans" to "0.866")).items[0].second); assertEquals("√3", s.compute(mapOf("fn" to "tan", "deg" to "60° (π/3)", "ans" to "1")).items[1].second) }
}
