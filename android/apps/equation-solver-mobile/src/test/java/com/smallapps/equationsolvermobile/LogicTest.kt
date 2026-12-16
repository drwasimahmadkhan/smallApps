package com.smallapps.equationsolvermobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun twoRoots() = assertEquals(listOf("x = 2", "x = 3"), quadratic(1.0, -5.0, 6.0))
    @Test fun complex() = assertEquals(listOf("x = -1 ± 2i"), quadratic(1.0, 2.0, 5.0))
    @Test fun double() = assertEquals(listOf("x = 3 (double root)"), quadratic(1.0, -6.0, 9.0))
    @Test fun stable() { val r = quadratic(1.0, -1e8, 1.0); assertTrue(r[0].startsWith("x = 0.00000001")) }
    @Test fun lin() { assertEquals("x = -2", linear(3.0, 6.0)); assertEquals("No solution", linear(0.0, 4.0)) }
    @Test fun bad() { val s = buildSpec(); assertThrows(InputError::class.java) { s.compute(s.defaults() + ("a" to "x")) } }
}
