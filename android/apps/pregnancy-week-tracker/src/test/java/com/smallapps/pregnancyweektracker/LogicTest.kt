package com.smallapps.pregnancyweektracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

import java.time.LocalDate

class LogicTest {
    @Test fun naegele() { val s = status(LocalDate.of(2026, 1, 1), LocalDate.of(2026, 3, 12)); assertEquals(LocalDate.of(2026, 10, 8), s.due); assertEquals(10L, s.weeks); assertEquals(1, s.trimester) }
    @Test fun longCycleShiftsDue() { val s = buildSpec(); val o = s.compute(mapOf("lmp" to "2026-01-01", "cycle" to "32", "today" to "2026-03-12")); assertTrue(o.items[0].second.contains("12 October 2026")) }
    @Test fun future() { val s = buildSpec(); assertThrows(InputError::class.java) { s.compute(mapOf("lmp" to "2026-05-01", "cycle" to "28", "today" to "2026-04-01")) } }
}
