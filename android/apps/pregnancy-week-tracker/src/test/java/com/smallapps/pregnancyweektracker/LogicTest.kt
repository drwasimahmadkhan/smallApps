package com.smallapps.pregnancyweektracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

import java.time.LocalDate

class LogicTest {
    private val spec = buildSpec()
    // Naegele: 1 Jan 2026 + 280 days = 8 Oct 2026; 1 Jan to 12 Mar is 70 days = 10 weeks 0 days.
    @Test fun naegele() { val s = status(LocalDate.of(2026, 1, 1), LocalDate.of(2026, 3, 12)); assertEquals(LocalDate.of(2026, 10, 8), s.due); assertEquals(10L, s.weeks); assertEquals(1, s.trimester) }
    @Test fun trimesters() {
        val lmp = LocalDate.of(2026, 1, 1)
        assertEquals(1, status(lmp, lmp.plusDays(13 * 7 + 6)).trimester); assertEquals(2, status(lmp, lmp.plusWeeks(14)).trimester)
        assertEquals(2, status(lmp, lmp.plusDays(27 * 7 + 6)).trimester); assertEquals(3, status(lmp, lmp.plusWeeks(28)).trimester)
    }
    @Test fun screen() {
        val o = spec.compute(mapOf("lmp" to "2026-01-01", "cycle" to "28", "today" to "2026-03-12"))
        assertEquals("10 weeks 0 days (trimester 1)", o.items[1].second); assertEquals("Days to go" to "210", o.items[2]); assertEquals(listOf("12", "2026-03-26"), o.rows[0].take(2))
        assertEquals("Days past due date" to "7", spec.compute(mapOf("lmp" to "2026-01-01", "cycle" to "28", "today" to "2026-10-15")).items[2])
    }
    @Test fun longCycleShiftsDue() { val o = spec.compute(mapOf("lmp" to "2026-01-01", "cycle" to "32", "today" to "2026-03-12")); assertTrue(o.items[0].second.contains("12 October 2026")) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { spec.compute(mapOf("lmp" to "2026-05-01", "cycle" to "28", "today" to "2026-04-01")) }
        assertThrows(InputError::class.java) { spec.compute(mapOf("lmp" to "2026-01-01", "cycle" to "28", "today" to "2027-01-01")) }
        assertThrows(InputError::class.java) { spec.compute(mapOf("lmp" to "2026-01-01", "cycle" to "10", "today" to "2026-03-01")) }
    }
}
