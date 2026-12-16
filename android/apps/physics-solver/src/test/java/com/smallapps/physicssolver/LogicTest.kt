package com.smallapps.physicssolver

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun f(t: String) = FORMULAS.first { it.title.startsWith(t) }
    @Test fun force() { val s = buildSpec(); assertEquals("F (force)" to "30 N", s.compute(s.defaults()).items[0]) }
    @Test fun ohmForR() = assertEquals(10.0, f("Ohm").solve(mapOf("V" to 230.0, "I" to 23.0)).second, 1e-12)
    @Test fun keForSpeed() = assertEquals(3.0, f("Kinetic").solve(mapOf("KE" to 18.0, "m" to 4.0)).second, 1e-12)
    @Test fun speedForTime() = assertEquals(4.0, f("Speed").solve(mapOf("v" to 25.0, "d" to 100.0)).second, 1e-12)
    @Test fun caseInsensitive() = assertEquals(setOf("KE", "m"), parseKnown("ke=1, M=2", f("Kinetic")).keys)
    @Test fun twoMissing() { assertThrows(InputError::class.java) { f("Ohm").solve(mapOf("V" to 1.0)) } }
    @Test fun unknownSymbol() { val s = buildSpec(); assertThrows(InputError::class.java) { s.compute(s.defaults() + ("known" to "x = 2")) } }
}
