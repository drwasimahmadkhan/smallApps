package com.smallapps.fractioncalculatormobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

import java.math.BigInteger

class LogicTest {
    private fun f(s: String) = Frac.parse(s, "x")
    @Test fun arithmetic() {
        // 1 1/2 + 3/4 = 6/4 + 3/4 = 9/4 = 2 1/4
        assertEquals("9/4", calc(f("1 1/2"), "+", f("3/4")).toString())
        assertEquals("2 1/4", calc(f("1 1/2"), "+", f("3/4")).mixed())
        assertEquals("1/2", calc(f("2/3"), "×", f("3/4")).toString())
        assertEquals("-1/4", calc(f("1/2"), "−", f("3/4")).toString())
        assertEquals("2", calc(f("1/2"), "÷", f("1/4")).toString())
        assertEquals("-2 1/3", f("-7/3").mixed())
    }
    @Test fun screen() {
        val s = buildSpec(); val o = s.compute(s.defaults())
        assertEquals("2.25", o.items[2].second); assertEquals("225%", o.items[3].second); assertEquals("6/4 + 3/4", o.items[4].second)
        // 1/6 + 1/4: LCD 12 -> 2/12 + 3/12 = 5/12
        val o2 = s.compute(mapOf("a" to "1/6", "op" to "+", "b" to "1/4")); assertEquals("5/12", o2.items[0].second); assertEquals("2/12 + 3/12", o2.items[4].second)
        assertEquals("2/3 × 4/3", s.compute(mapOf("a" to "2/3", "op" to "÷", "b" to "3/4")).items[4].second)
    }
    @Test fun parsing() { assertEquals("3/4", f("0.75").toString()); assertEquals("-3/2", f("-1 1/2").toString()); assertEquals("-1/2", f("1/-2").toString()); assertEquals("1/3", f("4/12").toString()) }
    @Test fun errors() {
        assertThrows(InputError::class.java) { f("1/0") }
        assertThrows(InputError::class.java) { calc(f("1"), "÷", f("0")) }
        assertThrows(InputError::class.java) { f("abc") }
        assertThrows(InputError::class.java) { f("") }
        assertThrows(InputError::class.java) { f("1".repeat(50)) }
    }
    @Test fun noOverflow() {
        val big = calc(f("1" + "0".repeat(20)), "×", f("1" + "0".repeat(20)))
        assertEquals(BigInteger.TEN.pow(40), big.n)
        // a huge numerator over a huge denominator still gives a decimal: (10^39 + 1) / (2 x 10^39) is 0.5
        assertEquals(0.5, calc(f("1" + "0".repeat(38) + "1"), "÷", f("2" + "0".repeat(39))).toDouble(), 1e-12)
    }
}
