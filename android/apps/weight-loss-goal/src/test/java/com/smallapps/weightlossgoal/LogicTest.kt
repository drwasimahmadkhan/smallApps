package com.smallapps.weightlossgoal

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

import java.time.LocalDate

class LogicTest {
    private val spec = buildSpec()
    // 10 kg at 0.5 kg/week = 20 weeks = 140 days after 1 Jan = 21 May; 0.5 * 7,700 / 7 = 550 kcal a day.
    @Test fun plan10kg() { val p = plan(85.0, 75.0, 0.5, LocalDate.of(2026, 1, 1)); assertEquals(20.0, p.weeks, 1e-9); assertEquals(LocalDate.of(2026, 5, 21), p.target); assertEquals(550.0, p.dailyDeficit, 1e-9) }
    @Test fun rows() { val o = spec.compute(spec.defaults() + ("start" to "2026-01-01")); assertEquals(20, o.rows.size); assertEquals("75.0", o.rows.last()[2]); assertEquals(listOf("Week 1", "2026-01-08", "84.5"), o.rows[0]) }
    @Test fun fractional() {
        // 10.3 kg / 0.5 = 20.6 weeks -> ceil(144.2) = 145 days -> 26 May; last row stops at the goal.
        val o = spec.compute(mapOf("now" to "85", "goal" to "74.7", "rate" to "0.5", "start" to "2026-01-01"))
        assertEquals("Tuesday, 26 May 2026", o.items[0].second); assertEquals(21, o.rows.size); assertEquals("74.7", o.rows.last()[2])
    }
    @Test fun fast() { val o = spec.compute(spec.defaults() + mapOf("rate" to "1", "start" to "2026-01-01")); assertEquals("10.0 weeks", o.items[1].second); assertEquals("about 1,100 kcal", o.items[2].second) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("goal" to "90")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("now" to "20")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("start" to "2026-13-01")) }
    }
}
