package com.smallapps.discountcalculatormobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun stacked() {
        // 100 less 20% = 80, less 10% = 72: 28% off in all.
        val d = discount(100.0, listOf(20.0, 10.0)); assertEquals(72.0, d.finalPrice, 1e-9); assertEquals(28.0, d.effectivePct, 1e-9)
        // Order does not matter: 10% then 20% is also 72.
        assertEquals(72.0, discount(100.0, listOf(10.0, 20.0)).finalPrice, 1e-9)
    }
    @Test fun parse() { assertEquals(listOf(20.0, 10.0, 5.0), parseDiscounts("20% + 10, 5")); assertEquals(listOf(12.5), parseDiscounts("12.5%")) }
    @Test fun withTax() {
        // 5,000 less 20% (1,000) = 4,000, less 10% (400) = 3,600; 17% tax = 612 -> 4,212.
        val o = spec.compute(spec.defaults() + ("tax" to "17%"))
        assertEquals("3,600.00", o.items[0].second); assertEquals("1,400.00", o.items[1].second); assertEquals("28.00%", o.items[2].second)
        assertEquals("612.00", o.items[3].second); assertEquals("4,212.00", o.items[4].second); assertEquals(3, spec.compute(spec.defaults()).items.size)
        assertEquals(listOf("1", "20%", "1,000.00", "4,000.00"), o.rows[0]); assertEquals(listOf("2", "10%", "400.00", "3,600.00"), o.rows[1])
    }
    @Test fun edges() {
        // 100% off leaves nothing to pay; a price of 0 stays 0 without dividing by zero.
        assertEquals("0.00", spec.compute(spec.defaults() + ("discounts" to "100")).items[0].second)
        val z = spec.compute(spec.defaults() + ("price" to "0")); assertEquals("0.00", z.items[0].second); assertEquals("0.00%", z.items[2].second)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseDiscounts("120") }; assertThrows(InputError::class.java) { parseDiscounts("") }
        val e = assertThrows(InputError::class.java) { parseDiscounts("12,5") }
        assertTrue(e.message!!.contains("point for decimals"))
        assertThrows(InputError::class.java) { parseDiscounts("Rs 500") }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("price" to "-10")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("tax" to "150")) }
    }
}
