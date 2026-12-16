package com.smallapps.eventcountdown

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

import java.time.LocalDate

class LogicTest {
    @Test fun yearly() { val e = Event("B", LocalDate.of(1990, 3, 1), true); assertEquals(LocalDate.of(2027, 3, 1), nextDate(e, LocalDate.of(2026, 12, 16))); assertEquals(LocalDate.of(2026, 12, 16), nextDate(e.copy(date = LocalDate.of(1990, 12, 16)), LocalDate.of(2026, 12, 16))) }
    @Test fun leapBirthday() = assertEquals(LocalDate.of(2027, 2, 28), nextDate(Event("L", LocalDate.of(2000, 2, 29), true), LocalDate.of(2026, 12, 16)))
    @Test fun output() { val s = buildSpec(); val o = s.compute(s.defaults() + ("today" to "2026-12-16")); assertEquals("75", o.items[1].second); assertEquals("Exams", o.rows[0][0]) }
    @Test fun bad() { assertThrows(InputError::class.java) { parseEvents("Exams") } }
}
