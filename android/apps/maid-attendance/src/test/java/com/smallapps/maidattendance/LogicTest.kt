package com.smallapps.maidattendance

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    // November 2026: 30 days, 5 Sundays (1, 8, 15, 22, 29) -> 25 working days, 1,000 a day.
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("month" to "2026-11") + m) }
    @Test fun defaults() { val o = run(); assertEquals("24,000.00", o.items[0].second); assertEquals("22 of 25", o.items[1].second); assertEquals("1", o.items[2].second) }
    @Test fun sundayAbsenceIgnored() { val o = run(mapOf("absent" to "8, 9, 10, 11")); assertEquals("1", o.items[2].second); assertTrue(o.note.startsWith("1 absent")) }
    @Test fun noOff() { assertEquals("Pay per day" to "833.33", run(mapOf("off" to "No weekly off")).items[3]) }
    @Test fun bad() { assertThrows(InputError::class.java) { run(mapOf("absent" to "0")) } }
}
