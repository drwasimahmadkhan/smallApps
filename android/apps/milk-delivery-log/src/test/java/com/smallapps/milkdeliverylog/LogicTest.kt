package com.smallapps.milkdeliverylog

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("month" to "2026-11") + m) }
    @Test fun november() {
        // 30 days: 27 usual days x 2 L + day 4 (0) + days 15 and 16 (3 each) = 54 + 6 = 60 L; 60 x 220 = 13,200
        val o = run()
        assertEquals("60 L", o.items[0].second); assertEquals("13,200.00", o.items[1].second); assertEquals("Still to pay" to "13,200.00", o.items[2])
        assertEquals("29 of 30", o.items[3].second); assertEquals("2.07 L", o.items[4].second); assertEquals("1", o.items[5].second)
        assertEquals(listOf("2026-11-15", "3", "660.00"), o.rows[1])
    }
    @Test fun paid() { assertEquals("3,200.00", run(mapOf("paid" to "10000")).items[2].second); assertEquals("Paid in advance" to "800.00", run(mapOf("paid" to "14000")).items[2]) }
    @Test fun february() { assertEquals("56 L", run(mapOf("month" to "2027-02", "changes" to "")).items[0].second) }
    @Test fun badDay() {
        assertThrows(InputError::class.java) { run(mapOf("changes" to "31: 1")) }
        assertThrows(InputError::class.java) { run(mapOf("changes" to "5: 1\n5: 2")) }
        assertThrows(InputError::class.java) { run(mapOf("changes" to "5")) }
    }
    @Test fun badMonth() { assertThrows(InputError::class.java) { run(mapOf("month" to "Nov")) }; assertThrows(InputError::class.java) { run(mapOf("rate" to "-1")) } }
}
