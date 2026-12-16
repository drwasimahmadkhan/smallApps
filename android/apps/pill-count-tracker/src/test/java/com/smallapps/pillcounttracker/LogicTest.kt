package com.smallapps.pillcounttracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private val base = mapOf("left" to "45", "date" to "2026-12-01", "times" to "2", "per" to "1", "lead" to "5", "today" to "2026-12-01")
    @Test fun sameDay() {
        // 45 tablets at 2 a day = 22 full days: 1 to 22 December; refill 5 days earlier, 18 December; 60 - 45 = 15 more for 30 days.
        val o = spec.compute(base)
        assertEquals("22", o.items[1].second); assertEquals("Tuesday, 22 December 2026", o.items[2].second); assertEquals("Friday, 18 December 2026", o.items[3].second)
        assertEquals("15", o.items[4].second)
    }
    @Test fun laterDay() { val o = spec.compute(base + ("today" to "2026-12-11")); assertEquals("25", o.items[0].second); assertEquals("12", o.items[1].second) }
    @Test fun halfTablets() { val o = spec.compute(base + mapOf("left" to "10", "times" to "3", "per" to "0.5")); assertEquals("6", o.items[1].second); assertEquals("35", o.items[4].second) }
    @Test fun out() {
        val o = spec.compute(base + ("today" to "2027-01-30")); assertEquals("Already out", o.items[2].second); assertEquals("Now", o.items[3].second)
        assertEquals("Not enough for a full day", spec.compute(base + ("left" to "1")).items[2].second)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { spec.compute(base + ("today" to "2026-11-30")) }
        assertThrows(InputError::class.java) { spec.compute(base + ("left" to "1e12")) }
        assertThrows(InputError::class.java) { spec.compute(base + ("times" to "0")) }
    }
}
