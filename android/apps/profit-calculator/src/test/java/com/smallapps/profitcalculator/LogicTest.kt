package com.smallapps.profitcalculator

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun marginMarkup() { val p = profit(800.0, 1000.0); assertEquals(20.0, p.margin, 1e-9); assertEquals(25.0, p.markup, 1e-9); assertEquals(200.0, p.profit, 1e-9) }
    @Test fun target() { assertEquals(1000.0, priceForMargin(800.0, 20.0), 1e-9); assertEquals(1142.857, priceForMargin(800.0, 30.0), 1e-3) }
    @Test fun screen() {
        // 10 items bought at 800, sold at 1,000: profit 2,000; 30% margin needs 800 / 0.7 = 1,142.86.
        val o = spec.compute(spec.defaults() + ("qty" to "10"))
        assertEquals("Total profit" to "2,000.00", o.items[0]); assertEquals("20.00%", o.items[2].second); assertEquals("25.00%", o.items[3].second)
        assertEquals("10,000.00", o.items[4].second); assertEquals("1,142.86", o.items[5].second)
    }
    @Test fun loss() { val o = spec.compute(spec.defaults() + ("price" to "500")); assertEquals("Total loss" to "300.00", o.items[0]); assertEquals("-60.00%", o.items[2].second) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { priceForMargin(1.0, 100.0) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("target" to "abc")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("price" to "0")) }
    }
}
