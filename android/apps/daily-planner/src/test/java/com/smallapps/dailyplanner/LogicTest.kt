package com.smallapps.dailyplanner

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("now" to "15:10") + m) }

    @Test fun defaults() {
        // Blocks: 30 + 60 + 300 + 60 + 180 + 60 + 60 + 30 = 780 min = 13 h. Day 05:30-23:00 = 1,050 min, so 270 min = 4 h 30 min free
        // (07:00-08:00, 17:00-17:30, 18:30-20:00, 21:00-22:30). At 15:10 the 14:00-17:00 office block has 1 h 50 min left.
        val o = run()
        assertEquals("Office, until 17:00 (1 h 50 min left)", o.items[0].second)
        assertEquals("17:30 Kids' homework", o.items[1].second)
        assertEquals("13 h", o.items[2].second)
        assertEquals("4 h 30 min", o.items[3].second)
        assertEquals("None", o.items[4].second)
        assertEquals(12, o.rows.size)
        assertEquals(listOf("07:00-08:00", "1 h", "Free", ""), o.rows[2])
        assertEquals(listOf("14:00-17:00", "3 h", "Office", "Now"), o.rows[5])
        assertEquals("Next", o.rows[7][3])
    }

    @Test fun freeAndLate() {
        assertEquals("Free until 08:00", run(mapOf("now" to "07:15")).items[0].second)
        val late = run(mapOf("now" to "23:30", "gaps" to "false"))
        assertEquals("Nothing more planned today", late.items[0].second); assertEquals("Nothing more today", late.items[1].second)
        assertEquals(8, late.rows.size)
        assertEquals("—", run(mapOf("now" to "")).items[1].second)
    }

    @Test fun overlap() {
        val o = run(mapOf("plan" to "09:00-10:30, Meeting\n10:00-11:00, Bank visit\n23:00-24:00, Sleep prep", "dayStart" to "09:00", "dayEnd" to "24:00", "now" to "10:15"))
        // Covered 09:00-11:00 (120) + 23:00-24:00 (60) = 3 h; free 15 h - 3 h = 12 h.
        assertEquals("Meeting and Bank visit", o.items[4].second)
        assertEquals("3 h", o.items[2].second); assertEquals("12 h", o.items[3].second)
        assertEquals("Overlap", o.rows[0][3]); assertEquals("Overlap", o.rows[1][3])
    }

    @Test fun dashesAndCommasInActivities() {
        // An en dash between times is read like "-"; the activity keeps its own commas and amounts. 09:15 to 10:45 is 1 h 30 min.
        val b = parsePlan("09:15–10:45, Bank: deposit Rs 8,400, pay bills")[0]
        assertEquals(555, b.start); assertEquals(645, b.end)
        assertEquals("Bank: deposit Rs 8,400, pay bills", b.what)
        assertEquals("1 h 30 min", length(b.end - b.start))
    }

    @Test fun helpers() { assertEquals(450, minutes("7:30", "t")); assertEquals("1 h 5 min", length(65)); assertEquals("45 min", length(45)) }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parsePlan("") }
        assertThrows(InputError::class.java) { parsePlan("9 to 10, Gym") }
        assertThrows(InputError::class.java) { parsePlan("10:00-09:00, Gym") }
        val e75 = assertThrows(InputError::class.java) { parsePlan("09:00-09:75, Gym") }
        assertEquals("The end time on line 1 is not a real time of day.", e75.message)
        assertThrows(InputError::class.java) { parsePlan("24:00-24:00, Gym") }
        val e = assertThrows(InputError::class.java) { run(mapOf("dayEnd" to "05:00")) }
        assertTrue(e.message!!.contains("end after"))
    }
}
