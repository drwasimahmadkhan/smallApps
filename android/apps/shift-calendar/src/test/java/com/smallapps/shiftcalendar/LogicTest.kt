package com.smallapps.shiftcalendar

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    val d = buildSpec().defaults() + mapOf("from" to "2026-12-16", "check" to "2027-01-01")
    @Test fun defaults() {
        val o = buildSpec().compute(d)
        assertEquals("On 2026-12-16" to "Night", o.items[0]); assertEquals("On 2027-01-01" to "Day", o.items[1])
        assertEquals("Thursday, 17 December 2026", o.items[2].second); assertEquals("4 Day, 5 Night, 5 Off", o.items[3].second)
        assertEquals(listOf("2026-12-16", "Wed", "Night"), o.rows[0])
    }
    @Test fun before() = assertEquals("Off", shiftOn(parsePattern("D, D, N, N, Off, Off"), java.time.LocalDate.of(2026, 12, 1), java.time.LocalDate.of(2026, 11, 30)))
    @Test fun noOff() = assertEquals("No off day in the rotation", buildSpec().compute(d + ("pattern" to "A, B")).items[2].second)
}
