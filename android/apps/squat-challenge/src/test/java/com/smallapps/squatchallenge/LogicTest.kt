package com.smallapps.squatchallenge

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private val base = mapOf("start" to "20", "step" to "5", "rest" to "4", "days" to "30", "begin" to "2026-12-01", "today" to "2026-12-05")
    @Test fun planShape() { assertEquals(listOf(20, 25, 30, null, 35, 40, 45, null), plan(20, 5, 4, 8)); assertEquals(listOf(10, 10, 10), plan(10, 0, 0, 3)) }
    @Test fun today() {
        val o = spec.compute(base)
        assertEquals("Day 5: 35 squats", o.items[0].second); assertEquals("75", o.items[2].second); assertEquals(30, o.rows.size); assertEquals("Rest", o.rows[3][2])
        // 23 training days: 23*20 + 5*(0+1+...+22) = 460 + 1,265 = 1,725; last training day 20 + 22*5 = 130.
        assertEquals("1,725", o.items[1].second); assertEquals("130 squats", o.items[3].second)
    }
    @Test fun notStarted() { assertEquals("Starts in 3 days", spec.compute(base + ("begin" to "2027-01-10") + ("today" to "2027-01-07")).items[0].second) }
    @Test fun finished() { assertEquals("Finished", spec.compute(base + ("today" to "2027-01-15")).items[0].second) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { spec.compute(base + ("start" to "0")) }
        assertThrows(InputError::class.java) { spec.compute(base + ("rest" to "1")) }
        assertThrows(InputError::class.java) { spec.compute(base + ("days" to "2.5")) }
    }
}
