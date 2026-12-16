package com.smallapps.maidattendance

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    // November 2026: 30 days, 5 Sundays (1, 8, 15, 22, 29) -> 25 working days, 25,000 / 25 = 1,000 a day.
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("month" to "2026-11") + m) }
    @Test fun defaults() {
        // absent 6, 7, 20 (none a Sunday) = 3, 2 paid leaves -> 1 unpaid day: 25,000 - 1,000 = 24,000
        val o = run(); assertEquals("24,000.00", o.items[0].second); assertEquals("22 of 25", o.items[1].second); assertEquals("1", o.items[2].second); assertEquals("2 of 2", o.items[4].second)
        assertEquals(listOf("− 1 unpaid days", "1,000.00"), o.rows[1])
    }
    @Test fun sundayAbsenceIgnored() { val o = run(mapOf("absent" to "8, 9, 10, 11")); assertEquals("1", o.items[2].second); assertTrue(o.note.startsWith("1 absent")) }
    @Test fun noOff() { assertEquals("Pay per day" to "833.33", run(mapOf("off" to "No weekly off")).items[3]) }
    @Test fun extraAndAdvance() {
        // 24,000 + 2 extra days x 1,000 - 5,000 advance = 21,000
        assertEquals("21,000.00", run(mapOf("extra" to "2", "advance" to "5000")).items[0].second)
        val o = run(mapOf("advance" to "30000")); assertEquals("-6,000.00", o.items[0].second); assertTrue(o.note.contains("carries to next month"))
        assertEquals("1 of 2", run(mapOf("absent" to "6")).items[4].second)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("absent" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("extra" to "6")) }
        assertThrows(InputError::class.java) { run(mapOf("off" to "No weekly off", "extra" to "1")) }
        assertThrows(InputError::class.java) { run(mapOf("pay" to "-5")) }
    }
}
