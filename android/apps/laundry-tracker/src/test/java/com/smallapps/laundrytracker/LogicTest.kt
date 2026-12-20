package com.smallapps.laundrytracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    private val s = buildSpec()
    private val d = s.defaults() + ("today" to "2026-12-16")
    @Test fun defaults() {
        // Suits 5 given, 4 back (the 1 left is from 8 Dec, 8 days); shirts 9 given, 4 back (5 from 12 Dec, 4 days);
        // bedsheets 2 given, 1 back (from 1 Dec, 15 days); dupattas 3 and 3. Out 7, late (> 7 days) 2.
        // Bill: 4 x 150 + 4 x 60 + 1 x 100 + 3 x 50 = 600 + 240 + 100 + 150 = 1,090; paid 500, so 590 to pay.
        val o = s.compute(d)
        assertEquals("7", o.items[0].second); assertEquals("2", o.items[1].second)
        assertEquals("2026-12-01 (15 days)", o.items[2].second); assertEquals("1,090", o.items[3].second)
        assertEquals("Still to pay" to "590", o.items[4])
        assertEquals(listOf("suit", "5", "4", "1", "150", "600"), o.rows[0]); assertEquals(4, o.rows.size)
        assertEquals(listOf("bedsheet", "2", "1", "1", "100", "100"), o.rows[2])
    }
    @Test fun allBackAndAdvance() {
        val o = s.compute(d + mapOf("given" to "2026-12-01: 2 Shirt", "back" to "2026-12-03: shirt 2", "paid" to "200"))
        assertEquals("0", o.items[0].second); assertEquals("Nothing out", o.items[2].second); assertEquals("Paid in advance" to "80", o.items[4])
    }
    @Test fun parsing() {
        val r = parseRates("Suit, 150\nshirt, 60")
        val b = parseBatches("2026-12-01: suit 3, 2 shirt", r, "Given")
        assertEquals(listOf("suit" to 3, "shirt" to 2), b.map { it.second to it.third })
    }
    @Test fun bad() {
        val r = parseRates("suit, 150")
        assertThrows(InputError::class.java) { parseBatches("2026-12-01: coat 2", r, "Given") }
        assertThrows(InputError::class.java) { parseBatches("2026-12-01 suit 2", r, "Given") }
        assertThrows(InputError::class.java) { parseBatches("2026-12-01: suit", r, "Given") }
        assertThrows(InputError::class.java) { parseRates("suit, 150\nSuit, 100") }
        val e = assertThrows(InputError::class.java) { s.compute(d + ("back" to "2026-12-05: suit 9")) }
        assertEquals("More suit came back (9) than were given (5). Check the lists.", e.message)
        assertThrows(InputError::class.java) { s.compute(d + ("given" to "")) }
    }

    @Test fun groupedRateIsRead() {
        assertEquals(1200.0, parseRates("Wedding suit, 1,200")["wedding suit"]!!.second, 0.0)
    }
}
