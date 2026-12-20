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
    @Test fun noOff() { assertEquals("No off day in the rotation", spec.compute(d + ("pattern" to "A, B")).items[2].second); assertEquals("Saturday, 5 December 2026 (the first day shown)", spec.compute(d + ("from" to "2026-12-05")).items[2].second) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parsePattern(" , ") }
        assertThrows(InputError::class.java) { spec.compute(d + ("days" to "0")) }
        assertThrows(InputError::class.java) { spec.compute(d + ("check" to "tomorrow")) }
    }

    @Test fun fourOnFourOff() {
        // 4 on, 4 off from 2026-12-01: 1-4 Dec Day, 5-8 Dec Rest, 9 Dec Day again. From 7 Dec for 6 days: Rest, Rest, Day x 4.
        val o = spec.compute(mapOf("pattern" to "Day, Day, Day, Day, Rest, Rest, Rest, Rest", "start" to "2026-12-01", "from" to "2026-12-07", "days" to "6", "check" to "2027-01-01"))
        assertEquals("On 2026-12-07" to "Rest", o.items[0])
        // 1 Jan 2027 is 31 days on: 31 mod 8 = 7 -> Rest. Next off from 7 Dec is 7 Dec itself.
        assertEquals("On 2027-01-01" to "Rest", o.items[1]); assertEquals("Monday, 7 December 2026 (the first day shown)", o.items[2].second)
        assertEquals("4 Day, 2 Rest", o.items[3].second); assertEquals(listOf("2026-12-09", "Wed", "Day"), o.rows[2])
        assertEquals("Days to show must be at most 366.", assertThrows(InputError::class.java) { spec.compute(d + ("days" to "400")) }.message)
    }
}
