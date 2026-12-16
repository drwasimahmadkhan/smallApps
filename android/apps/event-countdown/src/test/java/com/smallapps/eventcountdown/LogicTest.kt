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
    @Test fun yearlyStartingLater() {
        // A yearly event first held on 2028-05-01 must not show a 2027 date that is before it ever happens.
        val e = Event("Shop anniversary", LocalDate.of(2028, 5, 1), true)
        assertEquals(LocalDate.of(2028, 5, 1), nextDate(e, LocalDate.of(2026, 12, 16)))
        val o = spec.compute(mapOf("events" to "Shop anniversary, 2028-05-01, every year\nTrip, 2026-12-30\nOld, 2026-01-01", "today" to "2026-12-16"))
        assertEquals("", o.rows.first { it[0] == "Shop anniversary" }[4]); assertEquals("1", o.items[2].second); assertEquals("1", o.items[3].second)
        // Within 10 days of 16 Dec the 30 Dec trip (14 days) no longer counts.
        assertEquals("Within the next 10 days" to "0", spec.compute(mapOf("events" to "Trip, 2026-12-30", "soon" to "10", "today" to "2026-12-16")).items[2])
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseEvents("Exams") }
        assertThrows(InputError::class.java) { parseEvents("Exams, 2027-03-01, every month") }
        assertThrows(InputError::class.java) { parseEvents("Exams, 2027-02-30") }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("soon" to "0")) }
    }
}
