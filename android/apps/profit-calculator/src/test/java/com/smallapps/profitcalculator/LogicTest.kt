package com.smallapps.profitcalculator

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private fun run(m: Map<String, String>) = spec.compute(spec.defaults() + m)
    @Test fun marginMarkup() { val p = profit(800.0, 1000.0); assertEquals(20.0, p.margin, 1e-9); assertEquals(25.0, p.markup, 1e-9); assertEquals(200.0, p.profit, 1e-9) }
    @Test fun target() { assertEquals(1000.0, priceForMargin(800.0, 20.0), 1e-9); assertEquals(1142.857, priceForMargin(800.0, 30.0), 1e-3) }
    @Test fun screen() {
        // 10 items bought at 800, sold at 1,000: profit 2,000; sales 10,000; cost 8,000; 30% margin needs 800 / 0.7 = 1,142.86.
        val o = run(mapOf("qty" to "10"))
        assertEquals("Total profit" to "2,000.00", o.items[0]); assertEquals("200.00", o.items[1].second); assertEquals("20.00%", o.items[2].second); assertEquals("25.00%", o.items[3].second)
        assertEquals("10,000.00", o.items[4].second); assertEquals("8,000.00", o.items[5].second); assertEquals("Price for 30% margin" to "1,142.86", o.items[6])
    }
    @Test fun otherCosts() {
        // 800 + 100 delivery and fees = 900 full cost: profit 100 an item, margin 10%, markup 11.11%; 30% margin needs 900 / 0.7 = 1,285.71.
        val o = run(mapOf("other" to "100"))
        assertEquals("100.00", o.items[1].second); assertEquals("10.00%", o.items[2].second); assertEquals("11.11%", o.items[3].second); assertEquals("1,285.71", o.items[6].second)
        assertTrue(o.note.contains("800.00 + 100.00 other costs = 900.00"))
    }
    @Test fun loss() {
        val o = run(mapOf("price" to "500")); assertEquals("Total loss" to "300.00", o.items[0]); assertEquals("-60.00%", o.items[2].second)
        // Free stock (cost 0): markup has no meaning, shown as a dash; blank target adds no price line.
        val free = run(mapOf("cost" to "0", "target" to "")); assertEquals("—", free.items[3].second); assertEquals(6, free.items.size)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { priceForMargin(1.0, 100.0) }
        assertThrows(InputError::class.java) { run(mapOf("target" to "abc")) }
        assertThrows(InputError::class.java) { run(mapOf("target" to "100")) }
        assertThrows(InputError::class.java) { run(mapOf("price" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("other" to "-5")) }
    }
}
