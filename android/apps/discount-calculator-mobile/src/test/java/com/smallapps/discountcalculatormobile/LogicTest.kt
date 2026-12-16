package com.smallapps.discountcalculatormobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun stacked() { val d = discount(100.0, listOf(20.0, 10.0)); assertEquals(72.0, d.finalPrice, 1e-9); assertEquals(28.0, d.effectivePct, 1e-9) }
    @Test fun parse() { assertEquals(listOf(20.0, 10.0, 5.0), parseDiscounts("20% + 10, 5")) }
    @Test fun withTax() {
        // 5,000 less 20% then 10% = 3,600; 17% tax = 612 -> 4,212.
        val o = spec.compute(spec.defaults() + ("tax" to "17"))
        assertEquals("3,600.00", o.items[0].second); assertEquals("1,400.00", o.items[1].second); assertEquals("28.00%", o.items[2].second)
        assertEquals("612.00", o.items[3].second); assertEquals("4,212.00", o.items[4].second); assertEquals(3, spec.compute(spec.defaults()).items.size)
    }
    @Test fun over100() {
        assertThrows(InputError::class.java) { parseDiscounts("120") }; assertThrows(InputError::class.java) { parseDiscounts("") }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("price" to "-10")) }
    }
}
