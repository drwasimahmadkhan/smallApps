package com.smallapps.datecalculator

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

import java.time.LocalDate

class LogicTest {
    private val spec = buildSpec()
    @Test fun leapYear() { assertEquals(366L, span(LocalDate.of(2024, 1, 1), LocalDate.of(2025, 1, 1), false).days); assertEquals(365L, span(LocalDate.of(2025, 1, 1), LocalDate.of(2026, 1, 1), false).days) }
    @Test fun weekdays() { assertEquals(5L, span(LocalDate.of(2026, 12, 14), LocalDate.of(2026, 12, 21), false).weekdays); assertEquals(0L, span(LocalDate.of(2026, 12, 19), LocalDate.of(2026, 12, 21), false).weekdays) }
    @Test fun swappedAndInclusive() { assertEquals(10L, span(LocalDate.of(2026, 2, 10), LocalDate.of(2026, 2, 1), true).days) }
    @Test fun screen() {
        // 1 Jan to 1 Apr 2026 = 31 + 28 + 31 = 90 days = 12 weeks 6 days, 64 weekdays; +100 days = 11 April 2026.
        val o = spec.compute(mapOf("a" to "2026-01-01", "b" to "2026-04-01", "inc" to "false", "add" to "100"))
        assertEquals("90", o.items[0].second); assertEquals("0 y, 3 m, 0 d", o.items[1].second); assertEquals("64", o.items[2].second); assertEquals("12 weeks 6 days", o.items[3].second)
        assertEquals("26", o.items[4].second); assertEquals("Saturday, 11 April 2026", o.items[5].second)
    }
    @Test fun backwardsAndSingular() {
        // 8 to 1 March 2026, end date counted: 8 days = 1 week 1 day; 2 to 6 March is Mon-Fri = 5 weekdays, plus Sun 1, Sat 7 and Sun 8 -> 3 weekend days.
        val o = spec.compute(mapOf("a" to "2026-03-08", "b" to "2026-03-01", "inc" to "true", "add" to "-1"))
        assertEquals("8", o.items[0].second); assertEquals("1 week 1 day", o.items[3].second); assertEquals("5", o.items[2].second); assertEquals("3", o.items[4].second)
        assertEquals("Start date − 1 day" to "Saturday, 7 March 2026", o.items[5]); assertTrue(o.note.startsWith("The end date is before the start date"))
        // 28 Feb to 1 Mar 2028 crosses the leap day: 2 days.
        assertEquals(2L, span(LocalDate.of(2028, 2, 28), LocalDate.of(2028, 3, 1), false).days)
    }
    @Test fun badDate() {
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("a" to "2026-02-30")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("add" to "1.5")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("b" to "2026/04/01")) }
        val e = assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("add" to "200000")) }
        assertTrue(e.message!!.contains("at most 100,000"))
    }
}
