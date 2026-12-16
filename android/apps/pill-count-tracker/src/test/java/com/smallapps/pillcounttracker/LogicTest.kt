package com.smallapps.pillcounttracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val base = mapOf("left" to "45", "date" to "2026-12-01", "times" to "2", "per" to "1", "lead" to "5", "today" to "2026-12-01")
    @Test fun sameDay() {
        val o = buildSpec().compute(base)
        assertEquals("22", o.items[1].second); assertEquals("Tuesday, 22 December 2026", o.items[2].second); assertEquals("Friday, 18 December 2026", o.items[3].second)
    }
    @Test fun laterDay() { val o = buildSpec().compute(base + ("today" to "2026-12-11")); assertEquals("25", o.items[0].second); assertEquals("12", o.items[1].second) }
    @Test fun out() { val o = buildSpec().compute(base + ("today" to "2027-01-30")); assertEquals("Already out", o.items[2].second); assertEquals("Now", o.items[3].second) }
    @Test fun futureCount() { assertThrows(InputError::class.java) { buildSpec().compute(base + ("today" to "2026-11-30")) } }
}
