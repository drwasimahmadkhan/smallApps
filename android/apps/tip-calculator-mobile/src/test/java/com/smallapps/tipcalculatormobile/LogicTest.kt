package com.smallapps.tipcalculatormobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun split() { assertEquals(275.0, tip(1000.0, 10.0, 4, 0.0).each, 1e-9); assertEquals(100.0, tip(1000.0, 10.0, 4, 0.0).tip, 1e-9) }
    @Test fun roundUp() { assertEquals(370.0, tip(1000.0, 10.0, 3, 10.0).each, 1e-9); assertEquals(400.0, tip(1000.0, 10.0, 3, 100.0).each, 1e-9) }
    @Test fun defaults() {
        // 4,850 + 10% = 5,335; / 3 = 1,778.33 -> 1,780 each; 5,340 collected, so the real tip is 490 = 10.1%.
        val o = spec.compute(spec.defaults())
        assertEquals("1,780.00", o.items[0].second); assertEquals("485.00", o.items[1].second); assertEquals("5,335.00", o.items[2].second)
        assertEquals("5,340.00", o.items[3].second); assertEquals("490.00 (10.1%)", o.items[4].second)
    }
    @Test fun noRounding() {
        // 1,000 + 15% = 1,150 / 4 = 287.50 each, nothing extra collected.
        val o = spec.compute(mapOf("bill" to "1,000", "pct" to "15", "people" to "4", "round" to "No rounding"))
        assertEquals("287.50", o.items[0].second); assertEquals("1,150.00", o.items[3].second); assertEquals("150.00 (15.0%)", o.items[4].second)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("people" to "2.5")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("people" to "0")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("bill" to "")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("pct" to "150")) }
    }
}
