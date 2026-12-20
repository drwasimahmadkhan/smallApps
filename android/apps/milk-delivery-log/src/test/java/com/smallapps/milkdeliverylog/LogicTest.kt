package com.smallapps.milkdeliverylog

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("month" to "2026-11") + m) }
    @Test fun november() {
        // 30 days: 27 usual days x 2 L + day 4 (0) + days 15 and 16 (3 each) = 54 + 6 = 60 L; 60 x 220 = 13,200; 29 delivery days, 60 / 29 = 2.07 L.
        val o = run()
        assertEquals("60 L", o.items[0].second); assertEquals("13,200.00", o.items[1].second); assertEquals("Still to pay" to "13,200.00", o.items[2])
        assertEquals("29 of 30", o.items[3].second); assertEquals("2.07 L", o.items[4].second); assertEquals("1", o.items[5].second)
        assertEquals(listOf("2026-11-15", "3", "660.00"), o.rows[1])
        assertEquals(listOf("Other 27 days at 2 L", "54", "11,880.00"), o.rows[3]); assertEquals(listOf("Month total", "60", "13,200.00"), o.rows[4])
    }
    @Test fun paid() { assertEquals("3,200.00", run(mapOf("paid" to "10000")).items[2].second); assertEquals("Paid in advance" to "800.00", run(mapOf("paid" to "14000")).items[2]) }
    @Test fun february() {
        // February 2027 has 28 days: 28 x 2 = 56 L. Half litres: 28 x 1.5 = 42 L x 220 = 9,240.
        assertEquals("56 L", run(mapOf("month" to "2027-02", "changes" to "")).items[0].second)
        assertEquals("9,240.00", run(mapOf("month" to "2027-02", "changes" to "", "usual" to "1.5")).items[1].second)
        // No milk at all: average shows 0, not a division by zero.
        assertEquals("0 L", run(mapOf("usual" to "0", "changes" to "")).items[4].second)
    }
    @Test fun badDay() {
        assertThrows(InputError::class.java) { run(mapOf("changes" to "31: 1")) }
        assertThrows(InputError::class.java) { run(mapOf("changes" to "5: 1\n5: 2")) }
        assertThrows(InputError::class.java) { run(mapOf("changes" to "5")) }
        assertThrows(InputError::class.java) { run(mapOf("changes" to "5: two")) }
    }
    @Test fun badMonth() {
        assertThrows(InputError::class.java) { run(mapOf("month" to "Nov")) }
        assertThrows(InputError::class.java) { run(mapOf("month" to "1850-01")) }
        assertThrows(InputError::class.java) { run(mapOf("rate" to "-1")) }
    }
}
