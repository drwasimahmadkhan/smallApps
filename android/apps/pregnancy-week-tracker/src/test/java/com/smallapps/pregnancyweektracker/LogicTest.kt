package com.smallapps.pregnancyweektracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

import java.time.LocalDate

class LogicTest {
    private val spec = buildSpec()
    private fun run(lmp: String, today: String, cycle: String = "28") = spec.compute(mapOf("lmp" to lmp, "cycle" to cycle, "today" to today))
    // Naegele: 1 Jan 2026 + 280 days = 8 Oct 2026; 1 Jan to 12 Mar is 70 days = 10 weeks 0 days.
    @Test fun naegele() { val s = status(LocalDate.of(2026, 1, 1), LocalDate.of(2026, 3, 12)); assertEquals(LocalDate.of(2026, 10, 8), s.due); assertEquals(10L, s.weeks); assertEquals(1, s.trimester) }
    @Test fun trimesters() {
        val lmp = LocalDate.of(2026, 1, 1)
        assertEquals(1, status(lmp, lmp.plusDays(13 * 7 + 6)).trimester); assertEquals(2, status(lmp, lmp.plusWeeks(14)).trimester)
        assertEquals(2, status(lmp, lmp.plusDays(27 * 7 + 6)).trimester); assertEquals(3, status(lmp, lmp.plusWeeks(28)).trimester)
    }
    @Test fun screen() {
        val o = run("2026-01-01", "2026-03-12")
        assertEquals("Thursday, 8 October 2026", o.items[0].second)
        assertEquals("10 weeks 0 days (trimester 1)", o.items[1].second); assertEquals("Days to go" to "210", o.items[2])
        // 10 weeks done means the 11th week; conception about 2 weeks after the period, 15 Jan; 70 of 280 days = 25%.
        assertEquals("Week 11", o.items[3].second); assertEquals("Thursday, 15 January 2026", o.items[4].second); assertEquals("25%", o.items[5].second)
        assertEquals(listOf("12", "2026-03-26"), o.rows[0].take(2))
        assertEquals("Days past due date" to "7", run("2026-01-01", "2026-10-15").items[2])
    }
    @Test fun longCycleShiftsDue() {
        // A 32-day cycle moves everything 4 days later: due 12 October 2026.
        val o = run("2026-01-01", "2026-03-12", "32"); assertTrue(o.items[0].second.contains("12 October 2026")); assertTrue(o.note.startsWith("Dates are moved 4 days later"))
        assertEquals("9 weeks 3 days (trimester 1)", o.items[1].second)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { run("2026-05-01", "2026-04-01") }
        assertThrows(InputError::class.java) { run("2026-01-01", "2027-01-01") }
        assertThrows(InputError::class.java) { run("2026-01-01", "2026-03-01", "10") }
        assertTrue(assertThrows(InputError::class.java) { run("01-01-2026", "2026-03-01") }.message!!.contains("YYYY-MM-DD"))
    }
}
