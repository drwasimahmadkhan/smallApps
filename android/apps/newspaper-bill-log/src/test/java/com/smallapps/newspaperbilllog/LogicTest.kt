package com.smallapps.newspaperbilllog

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    // November 2026 has 30 days and 5 Sundays (1, 8, 15, 22, 29).
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("month" to "2026-11") + m) }
    @Test fun defaults() {
        // missed 3 and 17 (Tue, Tue): 23 weekdays x 40 = 920 + 5 Sundays x 50 = 250 -> 1,170 papers + 100 fee = 1,270.
        // Without misses 25 x 40 + 250 = 1,250, so 80 saved.
        val o = run(); assertEquals("28", o.items[0].second); assertEquals("1,170.00", o.items[2].second); assertEquals("1,270.00", o.items[1].second)
        assertEquals("2", o.items[3].second); assertEquals("80.00", o.items[4].second); assertEquals("Still to pay" to "1,270.00", o.items[5])
        assertEquals(listOf("Weekdays", "23", "920.00"), o.rows[0]); assertEquals(listOf("Sundays", "5", "250.00"), o.rows[1])
        assertEquals(listOf("Missed (not charged)", "2", "80.00"), o.rows[3]); assertEquals(listOf("Bill", "28", "1,270.00"), o.rows[4])
    }
    @Test fun sundayMissed() { val o = run(mapOf("missed" to "1, 1")); assertEquals("1,200.00", o.items[2].second); assertEquals("50.00", o.items[4].second); assertEquals("1", o.items[3].second) }
    @Test fun paid() {
        assertEquals("Paid in advance" to "30.00", run(mapOf("paid" to "1300")).items[5]); assertEquals("270.00", run(mapOf("paid" to "1000")).items[5].second)
        // Blank charge and blank payment count as 0: 1,170 to pay.
        assertEquals("Still to pay" to "1,170.00", run(mapOf("paid" to "", "fee" to "")).items[5])
    }
    @Test fun february() {
        // February 2027: 28 days, 4 Sundays (7, 14, 21, 28) -> 24 x 40 + 4 x 50 = 1,160 + 100 = 1,260.
        assertEquals("1,260.00", run(mapOf("month" to "2027-02", "missed" to "")).items[1].second)
    }
    @Test fun badDay() {
        assertThrows(InputError::class.java) { run(mapOf("missed" to "31")) }
        assertThrows(InputError::class.java) { run(mapOf("missed" to "two")) }
        assertThrows(InputError::class.java) { run(mapOf("week" to "-1")) }
        assertThrows(InputError::class.java) { run(mapOf("month" to "2026-13")) }
        assertTrue(assertThrows(InputError::class.java) { run(mapOf("missed" to "3.5")) }.message!!.contains("whole number"))
    }
}
