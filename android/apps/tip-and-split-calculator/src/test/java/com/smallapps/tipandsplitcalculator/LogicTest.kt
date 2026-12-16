package com.smallapps.tipandsplitcalculator

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun defaults() {
        // 4,850 + 10% tip = 5,335; / 4 = 1,333.75 -> 1,340 each; 4 x 1,340 = 5,360, 25 more than the total.
        val o = spec.compute(spec.defaults())
        assertEquals("5,335.00", o.items[0].second); assertEquals("1,340.00", o.items[1].second); assertEquals("485.00", o.items[2].second); assertEquals("25.00", o.items[3].second)
        assertEquals(listOf("Collected", "5,360.00"), o.rows[4])
    }
    @Test fun noRounding() { val o = spec.compute(spec.defaults() + ("round" to "No rounding")); assertEquals("1,333.75", o.items[1].second); assertEquals(3, o.items.size) }
    @Test fun withTax() {
        // 2,000 + 16% service 320 + 10% tip 200 = 2,520 / 3 = 840.
        val o = spec.compute(mapOf("bill" to "2000", "tax" to "16", "tip" to "10", "people" to "3", "round" to "1")); assertEquals("2,520.00", o.items[0].second); assertEquals("840.00", o.items[1].second)
    }
    @Test fun exactStaysSame() { assertEquals("250.00", spec.compute(mapOf("bill" to "1000", "tax" to "0", "tip" to "0", "people" to "4", "round" to "10")).items[1].second) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("people" to "0")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("tip" to "-5")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("bill" to "abc")) }
    }
}
