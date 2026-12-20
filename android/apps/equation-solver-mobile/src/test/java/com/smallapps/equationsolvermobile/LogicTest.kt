package com.smallapps.equationsolvermobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    // x² − 5x + 6 = (x − 2)(x − 3); 2x² − 5x − 3 = (2x + 1)(x − 3).
    @Test fun twoRoots() { assertEquals(listOf("x = 2", "x = 3"), quadratic(1.0, -5.0, 6.0)); assertEquals(listOf("x = -0.5", "x = 3"), quadratic(2.0, -5.0, -3.0)) }
    // x² + 2x + 5: D = 4 − 20 = −16, roots −1 ± 4/2 i.
    @Test fun complex() = assertEquals(listOf("x = -1 ± 2i"), quadratic(1.0, 2.0, 5.0))
    @Test fun double() {
        assertEquals(listOf("x = 3 (double root)"), quadratic(1.0, -6.0, 9.0))
        // (x + 0.1)² = x² + 0.2x + 0.01: in floating point b² − 4ac is about 7e-18, which must count as 0.
        assertEquals(listOf("x = -0.1 (double root)"), quadratic(1.0, 0.2, 0.01)); assertEquals(0.0, discriminant(1.0, 0.2, 0.01), 0.0)
    }
    @Test fun stable() { val r = quadratic(1.0, -1e8, 1.0); assertTrue(r[0].startsWith("x = 0.00000001")); assertEquals("x = 100,000,000", r[1]) }
    @Test fun lin() { assertEquals("x = -2", linear(3.0, 6.0)); assertEquals("No solution", linear(0.0, 4.0)); assertEquals("Every x is a solution", linear(0.0, 0.0)) }
    @Test fun equationText() {
        assertEquals("x² − 5x + 6 = 0", equation(listOf(1.0, -5.0, 6.0))); assertEquals("−2x² + 0.5 = 0", equation(listOf(-2.0, 0.0, 0.5)))
        assertEquals("4x − 10 = 0", equation(listOf(4.0, -10.0))); assertEquals("0 = 0", equation(listOf(0.0, 0.0)))
    }
    @Test fun screen() {
        // x² − 5x + 6: D = 25 − 24 = 1, vertex (2.5, 6 − 25/4 = −0.25), sum 5, product 6.
        val s = buildSpec(); val o = s.compute(s.defaults())
        assertEquals("x = 2", o.items[0].second); assertEquals("x = 3", o.items[1].second); assertEquals("x² − 5x + 6 = 0", o.items[2].second)
        assertEquals("1, two real roots", o.items[3].second); assertEquals("(2.5, -0.25)", o.items[4].second); assertTrue(o.items[5].second.startsWith("Upward"))
        assertEquals("5 and 6", o.items[6].second)
        // 4x − 10 = 0 -> x = 2.5; check 4 × 2.5 − 10 = 0. 3x + 6 = 0 -> x = −2.
        val l = s.compute(mapOf("type" to "ax + b = 0", "a" to "4", "b" to "-10", "c" to "")); assertEquals("x = 2.5", l.items[0].second); assertEquals("4 × 2.5 − 10 = 0", l.items[2].second)
        assertEquals("3 × (−2) + 6 = 0", s.compute(mapOf("type" to "ax + b = 0", "a" to "3", "b" to "6", "c" to "")).items[2].second)
        assertEquals("x = 2", s.compute(s.defaults() + ("a" to "0") + ("b" to "3") + ("c" to "-6")).items[0].second)
    }
    @Test fun bad() {
        val s = buildSpec()
        assertThrows(InputError::class.java) { s.compute(s.defaults() + ("a" to "x")) }
        assertThrows(InputError::class.java) { s.compute(s.defaults() + ("b" to "1e200")) }
        assertThrows(InputError::class.java) { s.compute(s.defaults() + ("c" to "")) }
        assertThrows(InputError::class.java) { s.compute(s.defaults() + ("a" to "0x10")) }
    }
}
