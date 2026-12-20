package com.smallapps.maidattendance

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    // November 2026: 30 days, 1 November is a Sunday, so 5 Sundays (1, 8, 15, 22, 29) -> 25 working days, 25,000 / 25 = 1,000 a day.
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("month" to "2026-11") + m) }
    @Test fun defaults() {
        // absent 6, 7, 20 (none a Sunday) = 3, 2 paid leaves -> 1 unpaid day: 25,000 - 1,000 = 24,000
        val o = run(); assertEquals("24,000.00", o.items[0].second); assertEquals("22 of 25", o.items[1].second); assertEquals("1", o.items[2].second); assertEquals("2 of 2", o.items[4].second)
        assertEquals(listOf("− 1 day unpaid", "1,000.00"), o.rows[1]); assertEquals(listOf("Pay due", "24,000.00"), o.rows[4])
    }
    @Test fun halfDays() {
        // Half day on Thursday 12th: 3.5 days off, 2 paid leaves -> 1.5 unpaid = 1,500; 25,000 - 1,500 = 23,500. Half day on Sunday 15th is ignored.
        val o = run(mapOf("half" to "12, 15"))
        assertEquals("23,500.00", o.items[0].second); assertEquals("21.5 of 25", o.items[1].second); assertEquals("1.5", o.items[2].second)
        assertTrue(o.note.contains("1 day(s) you listed fell on the weekly off day"))
    }
    @Test fun sundayAbsenceIgnored() { val o = run(mapOf("absent" to "8, 9, 10, 11")); assertEquals("1", o.items[2].second); assertTrue(o.note.contains("1 day(s) you listed fell")) }
    @Test fun noOff() { assertEquals("Pay per day" to "833.33", run(mapOf("off" to "No weekly off")).items[3]) }
    @Test fun extraAndAdvance() {
        // 24,000 + 2 extra days x 1,000 - 5,000 advance = 21,000
        assertEquals("21,000.00", run(mapOf("extra" to "2", "advance" to "5000")).items[0].second)
        val o = run(mapOf("advance" to "30000")); assertEquals("-6,000.00", o.items[0].second); assertTrue(o.note.contains("carries to next month"))
        assertEquals("1 of 2", run(mapOf("absent" to "6")).items[4].second)
        // February 2027: 28 days, 4 Sundays -> 24 working days.
        assertEquals("Pay per day" to "1,041.67", run(mapOf("month" to "2027-02", "absent" to "")).items[3])
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("absent" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("absent" to "31")) }
        assertThrows(InputError::class.java) { run(mapOf("extra" to "6")) }
        assertThrows(InputError::class.java) { run(mapOf("off" to "No weekly off", "extra" to "1")) }
        assertThrows(InputError::class.java) { run(mapOf("pay" to "-5")) }
        assertThrows(InputError::class.java) { run(mapOf("month" to "0026-11")) }
        assertTrue(assertThrows(InputError::class.java) { run(mapOf("half" to "6")) }.message!!.contains("both absent and a half day"))
    }
}
