package com.smallapps.eventcountdown

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

import java.time.LocalDate

class LogicTest {
    private val spec = buildSpec()
    @Test fun yearly() {
        val e = Event("B", LocalDate.of(1990, 3, 1), true)
        assertEquals(LocalDate.of(2027, 3, 1), nextDate(e, LocalDate.of(2026, 12, 16))); assertEquals(LocalDate.of(2026, 12, 16), nextDate(e.copy(date = LocalDate.of(1990, 12, 16)), LocalDate.of(2026, 12, 16)))
    }
    @Test fun leapBirthday() { assertEquals(LocalDate.of(2027, 2, 28), nextDate(Event("L", LocalDate.of(2000, 2, 29), true), LocalDate.of(2026, 12, 16))) }
    @Test fun output() {
        // 16 Dec to 1 Mar 2027 = 15 + 31 + 28 + 1 = 75 days = 10 w 5 d; the 1965 birthday comes round on 20 Aug 2027, the 62nd.
        val o = spec.compute(spec.defaults() + ("today" to "2026-12-16"))
        assertEquals("75", o.items[1].second); assertEquals(listOf("Exams", "2027-03-01", "75 days", "10 w 5 d", ""), o.rows[0])
        assertEquals(listOf("2027-08-20", "62 years"), listOf(o.rows[1][1], o.rows[1][4]))
    }
    @Test fun past() { val o = spec.compute(mapOf("events" to "Trip, 2026-12-01", "today" to "2026-12-16")); assertEquals("15 days ago", o.rows[0][2]); assertEquals("Nothing ahead", o.items[0].second) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseEvents("Exams") }
        assertThrows(InputError::class.java) { parseEvents("Exams, 2027-03-01, every month") }
        assertThrows(InputError::class.java) { parseEvents("Exams, 2027-02-30") }
    }
}
