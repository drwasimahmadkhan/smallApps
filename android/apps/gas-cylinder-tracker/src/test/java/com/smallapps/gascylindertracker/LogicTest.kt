package com.smallapps.gascylindertracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    // Gaps 35, 33, 36 days -> average 34.67, next refill 35 days after 2 December 2026 = 6 January 2027.
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }
    @Test fun next() {
        val o = run(); assertEquals("Wednesday, 6 January 2027", o.items[0].second); assertEquals("21", o.items[1].second); assertEquals("34.7 days", o.items[2].second)
        // 11.8 / 34.667 = 0.34 kg a day; 365 / 34.667 = 10.5 refills a year
        assertEquals("0.34 kg", o.items[3].second); assertEquals("33 and 36 days", o.items[4].second); assertEquals("10.5", o.items[5].second)
    }
    @Test fun cost() {
        // 3,200 x 30 / 34.667 = 2,769.23 a month; x 365 = 33,692 a year
        val o = run(); assertEquals("2,769.23", o.items[6].second); assertEquals("33,692", o.items[7].second)
        assertEquals(6, run(mapOf("price" to "")).items.size)
    }
    @Test fun overdue() { assertEquals("Due 4 days ago", run(mapOf("today" to "2027-01-10")).items[1].second) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("dates" to "2026-01-01")) }
        assertThrows(InputError::class.java) { run(mapOf("dates" to "2026-01-01\n2026-01-01")) }
        assertThrows(InputError::class.java) { run(mapOf("price" to "cheap")) }
        assertThrows(InputError::class.java) { run(mapOf("kg" to "0")) }
    }
}
