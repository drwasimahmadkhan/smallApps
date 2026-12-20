package com.smallapps.giftplanner

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun defaults() {
        // Bought 4,500 + 2,200 = 6,700; all six add to 24,800, so 18,100 is left to buy and 200 of 25,000 remains.
        val o = spec.compute(spec.defaults())
        assertEquals("6,700", o.items[0].second); assertEquals("18,100 for 4 gifts", o.items[1].second); assertEquals("Left after all gifts" to "200", o.items[2])
        assertEquals("perfume for Hina", o.items[3].second); assertEquals("6", o.items[4].second)
        assertEquals(listOf("Hina", "perfume", "6,500", "No"), o.rows[0]); assertEquals("Yes", o.rows[5][3])
    }
    @Test fun over() { assertEquals("Over budget by" to "4,800", spec.compute(spec.defaults() + ("budget" to "20000")).items[2]) }
    @Test fun oneLeft() { assertEquals("100 for 1 gift", spec.compute(mapOf("budget" to "500", "list" to "A, pen, 100\nB, book, 300, y")).items[1].second) }
    @Test fun badBought() {
        assertThrows(InputError::class.java) { parseGifts("A, b, 5, maybe") }
        assertThrows(InputError::class.java) { parseGifts("A, b") }
        assertThrows(InputError::class.java) { parseGifts("A, b, -5") }
        assertEquals("Line 1: write person, idea, price, bought, like \"Ammi, shawl, 4500, yes\" (no commas inside the price).",
            assertThrows(InputError::class.java) { parseGifts("Ammi, shawl, 4, 500, yes") }.message)
    }

    @Test fun groupedPriceIsRead() {
        val g = parseGifts("Ammi, shawl, 4,500, yes")[0]
        assertEquals(4500.0, g.price, 0.0); assertTrue(g.bought)
    }
}
