package com.smallapps.squatchallenge

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun planShape() { val p = plan(20, 5, 4, 8); assertEquals(listOf(20, 25, 30, null, 35, 40, 45, null), p) }
    @Test fun today() {
        val o = buildSpec().compute(mapOf("start" to "20", "step" to "5", "rest" to "4", "days" to "30", "begin" to "2026-12-01", "today" to "2026-12-05"))
        assertEquals("Day 5: 35 squats", o.items[0].second); assertEquals("75", o.items[2].second); assertEquals(30, o.rows.size)
        assertEquals("Rest", o.rows[3][2])
    }
    @Test fun notStarted() { val o = buildSpec().compute(buildSpec().defaults() + ("begin" to "2027-01-10") + ("today" to "2027-01-07")); assertEquals("Starts in 3 days", o.items[0].second) }
    @Test fun bad() { assertThrows(InputError::class.java) { buildSpec().compute(buildSpec().defaults() + ("start" to "0")) } }
}
