package com.smallapps.profitmarginmobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val s = buildSpec()
    @Test fun margin() { assertEquals(1000.0, priceForMargin(750.0, 25.0), 1e-9); assertEquals(1600.0, priceForMargin(800.0, 50.0), 1e-9) }
    @Test fun markup() { assertEquals(1000.0, priceForMarkup(800.0, 25.0), 1e-9); assertEquals(400.0, priceForMarkup(800.0, -50.0), 1e-9) }
    @Test fun fromPrice() {
        // cost 800, price 1000: profit 200, margin 200/1000 = 20%, markup 200/800 = 25%
        val o = s.compute(s.defaults())
        assertEquals("1,000.00", o.items[0].second); assertEquals("200.00", o.items[1].second); assertEquals("20.00%", o.items[2].second); assertEquals("25.00%", o.items[3].second)
        assertEquals("20.00% (200.00 off)", o.items[4].second)
        val q = s.compute(s.defaults() + ("qty" to "50")); assertEquals("50,000.00", q.items[5].second); assertEquals("40,000.00", q.items[6].second); assertEquals("10,000.00", q.items[7].second)
    }
    @Test fun modes() {
        // 25% margin on 800 -> 1,066.67 (markup 33.33%); 25% markup -> 1,000
        val m = s.compute(s.defaults() + ("mode" to "Cost and margin I want")); assertEquals("1,066.67", m.items[0].second); assertEquals("33.33%", m.items[3].second)
        assertEquals("1,000.00", s.compute(s.defaults() + ("mode" to "Cost and markup I want")).items[0].second)
        val loss = s.compute(s.defaults() + ("price" to "700")); assertEquals("You are selling below cost.", loss.note); assertTrue(loss.items[4].second.startsWith("None"))
    }
    @Test fun badMargin() {
        assertThrows(InputError::class.java) { priceForMargin(10.0, 100.0) }
        assertThrows(InputError::class.java) { s.compute(s.defaults() + ("mode" to "Cost and markup I want") + ("pct" to "-100")) }
        assertThrows(InputError::class.java) { s.compute(s.defaults() + ("cost" to "0")) }
        assertThrows(InputError::class.java) { s.compute(s.defaults() + ("qty" to "-1")) }
    }

    @Test fun handWorkedSuit() {
        // A suit bought at 1,250 and sold at 1,500: profit 250, margin 250/1,500 = 16.67%, markup 250/1,250 = 20%.
        // 12 sold: sales 18,000, cost 15,000, profit 3,000. A 40% margin on 1,250 needs 1,250 / 0.6 = 2,083.33.
        val o = s.compute(mapOf("mode" to "Cost and selling price", "cost" to "1,250", "price" to "1,500", "pct" to "", "qty" to "12"))
        assertEquals("250.00", o.items[1].second); assertEquals("16.67%", o.items[2].second); assertEquals("20.00%", o.items[3].second)
        assertEquals("16.67% (250.00 off)", o.items[4].second); assertEquals("18,000.00", o.items[5].second); assertEquals("3,000.00", o.items[7].second)
        assertEquals("2,083.33", s.compute(mapOf("mode" to "Cost and margin I want", "cost" to "1250", "price" to "", "pct" to "40", "qty" to "")).items[0].second)
        assertEquals("Enter a valid number for Selling price.", assertThrows(InputError::class.java) { s.compute(s.defaults() + ("price" to "Rs fifteen hundred")) }.message)
    }
}
