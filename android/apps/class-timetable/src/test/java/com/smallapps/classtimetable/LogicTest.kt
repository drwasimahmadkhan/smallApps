package com.smallapps.classtimetable

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + mapOf("today" to "2026-12-16", "now" to "09:10") + m) }

    @Test fun wednesday() {
        // 16 Dec 2026 is a Wednesday. At 09:10 Chemistry (09:00-09:45) is on; Computer at 09:45 is next.
        // Week: 5 assemblies x 15 min + 14 periods x 45 min = 75 + 630 = 705 min = 11 h 45 min in 19 periods. Maths 4 x 45 = 3 h.
        val o = run()
        assertEquals("Chemistry until 09:45, Lab 1", o.items[0].second)
        assertEquals("Computer at 09:45, Lab 3", o.items[1].second)
        assertEquals("Classes on Wednesday", o.items[2].first)
        assertEquals("4 classes, 08:00 to 10:30", o.items[2].second)
        assertEquals("11 h 45 min in 19 periods", o.items[3].second)
        assertEquals("Maths, 3 h a week (4 periods)", o.items[4].second)
        assertEquals("None", o.items[5].second)
        assertEquals(listOf("Wed", "08:00-08:15", "Assembly", "", ""), o.rows[0])
        assertEquals(listOf("Wed", "09:00-09:45", "Chemistry", "Lab 1", "Now"), o.rows[2])
        assertEquals("Next", o.rows[3][4])
    }

    @Test fun otherDays() {
        assertEquals("3 classes, 08:00 to 09:45", run(mapOf("show" to "Fri")).items[2].second)
        assertEquals("No classes", run(mapOf("show" to "Sun")).items[2].second)
        assertEquals(19, run(mapOf("show" to "Whole week")).rows.size)
        val after = run(mapOf("now" to "11:00"))
        assertEquals("No class right now", after.items[0].second); assertEquals("No more classes today", after.items[1].second)
        // Sunday 20 Dec: nothing on.
        assertEquals("No more classes today", run(mapOf("today" to "2026-12-20", "now" to "07:00")).items[1].second)
    }

    @Test fun clash() {
        val o = run(mapOf("table" to "Monday, 10:00-11:00, Maths\nmon, 10:30-11:15, Tuition, Sir Imran", "show" to "Mon"))
        assertEquals("Mon Maths and Tuition", o.items[5].second)
        assertEquals("Clash", o.rows[1][4]); assertEquals("Sir Imran", o.rows[1][3])
    }

    @Test fun dayRanges() {
        assertEquals(listOf(0, 1, 2, 3, 4), days("Mon-Fri", 1)); assertEquals(listOf(5), days("saturday", 1))
        // En dashes as typed on phones, and a room note that has its own comma.
        val p = parseTimetable("Sat–Sun, 10:00–11:30, Quran class, Masjid hall, upstairs")
        assertEquals(listOf(5, 6), p.map { it.day }); assertEquals(600, p[0].start); assertEquals(690, p[0].end)
        assertEquals("Masjid hall, upstairs", p[1].place)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseTimetable("") }
        assertThrows(InputError::class.java) { parseTimetable("Funday, 08:00-09:00, Maths") }
        assertThrows(InputError::class.java) { parseTimetable("Fri-Mon, 08:00-09:00, Maths") }
        assertThrows(InputError::class.java) { parseTimetable("Mon, 09:00-08:00, Maths") }
        assertThrows(InputError::class.java) { parseTimetable("Mon, 08:00, Maths") }
        val e = assertThrows(InputError::class.java) { run(mapOf("now" to "9 am")) }
        assertTrue(e.message!!.contains("HH:MM"))
    }
}
