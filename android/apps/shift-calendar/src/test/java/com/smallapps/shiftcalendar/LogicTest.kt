package com.smallapps.shiftcalendar

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

import java.time.LocalDate

class LogicTest {
    private val spec = buildSpec()
    val d = spec.defaults() + mapOf("from" to "2026-12-16", "check" to "2027-01-01")
    @Test fun defaults() {
        // 1 Dec + 15 days -> position 15 mod 6 = 3 = Night; 1 Jan is 31 days on -> 31 mod 6 = 1 = Day.
        val o = spec.compute(d)
        assertEquals("On 2026-12-16" to "Night", o.items[0]); assertEquals("On 2027-01-01" to "Day", o.items[1])
        assertEquals("Thursday, 17 December 2026", o.items[2].second); assertEquals("4 Day, 5 Night, 5 Off", o.items[3].second)
        assertEquals(listOf("2026-12-16", "Wed", "Night"), o.rows[0]); assertEquals(14, o.rows.size)
    }
    @Test fun before() { assertEquals("Off", shiftOn(parsePattern("D, D, N, N, Off, Off"), LocalDate.of(2026, 12, 1), LocalDate.of(2026, 11, 30))) }
    @Test fun noOff() { assertEquals("No off day in the rotation", spec.compute(d + ("pattern" to "A, B")).items[2].second); assertEquals("Today", spec.compute(d + ("from" to "2026-12-05")).items[2].second) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parsePattern(" , ") }
        assertThrows(InputError::class.java) { spec.compute(d + ("days" to "0")) }
        assertThrows(InputError::class.java) { spec.compute(d + ("check" to "tomorrow")) }
    }
}
