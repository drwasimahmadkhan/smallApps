package com.smallapps.fastingdaystracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    // 2026-12-14 is a Monday.
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("from" to "2026-12-14") + m) }

    @Test fun monThu() {
        // 3 + 7 + 5 = 15 missed, 4 made up -> 11. Mon/Thu from 14 Dec: 14, 17, 21, 24, 28, 31 Dec, 4, 7, 11, 14, 18 Jan.
        // 14 Dec to 18 Jan inclusive is 18 + 18 = 36 days = 5.1 weeks.
        val o = run(); assertEquals("11 of 15", o.items[0].second); assertEquals("Monday, 18 January 2027", o.items[1].second)
        assertEquals("2", o.items[2].second); assertEquals("5.1", o.items[3].second); assertEquals("4 (27%)", o.items[4].second); assertEquals("0", o.items[5].second)
        assertTrue(o.text!!.startsWith("Fasting dates:\n2026-12-14\n2026-12-17")); assertTrue(o.text!!.endsWith("2027-01-18")); assertEquals(listOf("2025", "7"), o.rows[1])
    }

    @Test fun everyDayAndWeekends() {
        assertEquals("Thursday, 24 December 2026", run(mapOf("days" to "Every day")).items[1].second)
        val o = run(mapOf("days" to "Weekends", "done" to "13")); assertEquals("Sunday, 20 December 2026", o.items[1].second); assertEquals("2", o.items[2].second)
    }

    @Test fun skipsDates() {
        // Skipping 21 to 31 Dec drops 21, 24, 28 and 31 Dec. Then: 14, 17 Dec, 4, 7, 11, 14, 18, 21, 25, 28 Jan, 1 Feb = 11.
        val o = run(mapOf("skip" to "2026-12-21 to 2026-12-31"))
        assertEquals("Monday, 1 February 2027", o.items[1].second); assertEquals("4", o.items[5].second)
        assertEquals(2, parseSkips("2027-03-10\n2027-02-08 to 2027-03-09").size)
    }

    @Test fun hijriYearsAndAllDone() {
        // 10 + 6 = 16 missed, 4 made up = 12 left.
        assertEquals("12 of 16", run(mapOf("missed" to "1445, 10\n1446, 6")).items[0].second)
        val o = run(mapOf("done" to "20")); assertEquals("All made up", o.items[1].second); assertEquals("15 (100%)", o.items[4].second)
        assertTrue(o.note.startsWith("You entered 5 more")); assertEquals(null, o.text)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("missed" to "2025")) }
        assertThrows(InputError::class.java) { run(mapOf("missed" to "last year, 3")) }
        assertThrows(InputError::class.java) { run(mapOf("missed" to "2025, 31")) }
        assertThrows(InputError::class.java) { run(mapOf("missed" to "")) }
        assertThrows(InputError::class.java) { run(mapOf("missed" to "1700, 3")) }
        assertThrows(InputError::class.java) { run(mapOf("skip" to "2027-01-10 to 2027-01-01")) }
        val dup = assertThrows(InputError::class.java) { run(mapOf("missed" to "2025, 3\n2025, 4")) }
        assertEquals("2025 is on more than one line. Write each year once, with its total.", dup.message)
        val future = assertThrows(InputError::class.java) { run(mapOf("missed" to "2027, 3")) }
        assertEquals("Line 1: 2027 is after the start date, so no fasts can be missed in it yet.", future.message)
    }
}
