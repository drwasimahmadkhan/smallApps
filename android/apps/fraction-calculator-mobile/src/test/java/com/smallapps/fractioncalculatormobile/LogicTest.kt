package com.smallapps.fractioncalculatormobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.math.BigInteger

class LogicTest {
    private fun f(s: String) = Frac.parse(s, "x")
    @Test fun arithmetic() {
        assertEquals("9/4", calc(f("1 1/2"), "+", f("3/4")).toString())
        assertEquals("2 1/4", calc(f("1 1/2"), "+", f("3/4")).mixed())
        assertEquals("1/2", calc(f("2/3"), "×", f("3/4")).toString())
        assertEquals("-1/4", calc(f("1/2"), "−", f("3/4")).toString())
        assertEquals("2", calc(f("1/2"), "÷", f("1/4")).toString())
    }
    @Test fun parsing() { assertEquals("3/4", f("0.75").toString()); assertEquals("-3/2", f("-1 1/2").toString()); assertEquals("-1/2", f("1/-2").toString()) }
    @Test fun errors() {
        assertThrows(InputError::class.java) { f("1/0") }
        assertThrows(InputError::class.java) { calc(f("1"), "÷", f("0")) }
        assertThrows(InputError::class.java) { f("abc") }
    }
    @Test fun noOverflow() = assertEquals(BigInteger.TEN.pow(40), calc(f("1" + "0".repeat(20)), "×", f("1" + "0".repeat(20))).n)
}
