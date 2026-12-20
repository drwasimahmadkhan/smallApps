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
        assertThrows(InputError::class.java) { f("1,000") }
        val e = assertThrows(InputError::class.java) { buildSpec().compute(mapOf("a" to "3/4", "op" to "÷", "b" to "0/5")) }
        assertEquals("Cannot divide by zero.", e.message)
    }
    @Test fun noOverflow() {
        val big = calc(f("1" + "0".repeat(20)), "×", f("1" + "0".repeat(20)))
        assertEquals(BigInteger.TEN.pow(40), big.n)
        // a huge numerator over a huge denominator still gives a decimal: (10^39 + 1) / (2 x 10^39) is 0.5
        assertEquals(0.5, calc(f("1" + "0".repeat(38) + "1"), "÷", f("2" + "0".repeat(39))).toDouble(), 1e-12)
        // 10^20 x 10^20 = 10^40 exactly, shown as a power of ten rather than a 41-digit double ("10000000000000000303...").
        assertEquals("1 × 10^40", big.decimal())
        assertEquals("1 × 10^-39", calc(f("1"), "÷", f("1" + "0".repeat(39))).decimal())
        // (10^39 + 1) / (2 x 10^39) is just above 0.5, so it is marked as rounded.
        assertEquals("≈ 0.5", calc(f("1" + "0".repeat(38) + "1"), "÷", f("2" + "0".repeat(39))).decimal())
    }

    @Test fun decimals() {
        // 1/3 = 0.333..., 12 significant figures; 2/3 rounds up; 1/8 ends exactly; -7/3 = -2.333...
        assertEquals("≈ 0.333333333333", f("1/3").decimal()); assertEquals("≈ 0.666666666667", f("2/3").decimal())
        assertEquals("0.125", f("1/8").decimal()); assertEquals("12.5", f("1/8").decimal(100)); assertEquals("≈ -2.33333333333", f("-7/3").decimal())
        assertEquals("0", calc(f("1/2"), "−", f("2/4")).decimal())
        // Spaces around the slash are fine.
        assertEquals("3/4", f("3 / 4").toString()); assertEquals("7/4", f("1 3 / 4").toString())
        val s = buildSpec(); assertEquals("≈ 33.3333333333%", s.compute(mapOf("a" to "1/6", "op" to "×", "b" to "2")).items[3].second)
    }
}
