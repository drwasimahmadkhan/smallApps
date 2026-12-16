package com.smallapps.fastingdaystracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    // 2026-12-14 is a Monday.
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("from" to "2026-12-14") + m) }
    @Test fun monThu() {
        // 3 + 7 + 5 = 15 missed, 4 made up -> 11. Mon/Thu from 14 Dec: 14, 17, 21, 24, 28, 31 Dec, 4, 7, 11, 14, 18 Jan.
        val o = run(); assertEquals("11 of 15", o.items[0].second); assertEquals("Monday, 18 January 2027", o.items[1].second)
        assertEquals("2", o.items[2].second); assertEquals("4 (27%)", o.items[3].second)
        assertTrue(o.text!!.startsWith("Fasting dates:\n2026-12-14\n2026-12-17")); assertEquals(listOf("2025", "7"), o.rows[1])
    }
    @Test fun everyDay() { assertEquals("Thursday, 24 December 2026", run(mapOf("days" to "Every day")).items[1].second) }
    @Test fun weekends() { val o = run(mapOf("days" to "Weekends", "done" to "13")); assertEquals("Sunday, 20 December 2026", o.items[1].second); assertEquals("2", o.items[2].second) }
    @Test fun allDone() { val o = run(mapOf("done" to "20")); assertEquals("All made up", o.items[1].second); assertTrue(o.note.startsWith("You entered 5 more")); assertEquals(null, o.text) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("missed" to "2025")) }
        assertThrows(InputError::class.java) { run(mapOf("missed" to "last year, 3")) }
        assertThrows(InputError::class.java) { run(mapOf("missed" to "2025, 31")) }
        assertThrows(InputError::class.java) { run(mapOf("missed" to "")) }
    }
}
