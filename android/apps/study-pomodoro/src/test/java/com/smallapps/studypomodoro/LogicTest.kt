package com.smallapps.studypomodoro

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private fun run(m: Map<String, String> = emptyMap()) = spec.compute(spec.defaults() + m)

    @Test fun classicEightSessions() {
        // Worked by hand: 16:00-16:25, 16:30-16:55, 17:00-17:25, 17:30-17:55, long break to 18:10,
        // 18:10-18:35, 18:40-19:05, 19:10-19:35, 19:40-20:05. Breaks after 1, 2, 3, 5, 6, 7 are short (6 x 5 = 30) plus one long (15).
        val o = run()
        assertEquals("8 × 25 min = 3 h 20 min", o.items[0].second)
        assertEquals("6 short, 1 long = 45 min", o.items[1].second)
        assertEquals("20:05, 4 h 5 min after you start", o.items[2].second)
        assertEquals("Session 1 of 8: Maths, 16:00 to 16:25", o.items[3].second)
        // Subjects take turns: Maths 1, 4, 7; Physics 2, 5, 8; English 3, 6.
        assertEquals("Maths 1 h 15 min, Physics 1 h 15 min, English 50 min", o.items[4].second)
        assertEquals(listOf("4", "Maths", "17:30 to 17:55", "Long break 15 min, until 18:10", ""), o.rows[3])
        assertEquals(listOf("5", "Physics", "18:10 to 18:35", "Break 5 min", ""), o.rows[4])
        assertEquals(listOf("8", "Physics", "19:40 to 20:05", "Finished", ""), o.rows[7])
    }

    @Test fun finishByATimeAndProgress() {
        // The 8th session would end at 20:05, after 20:00, so 7 fit; the last ends 19:35.
        val o = run(mapOf("by" to "Finish by a time", "end" to "20:00", "done" to "3"))
        assertEquals(7, o.rows.size)
        assertEquals("19:35, 3 h 35 min after you start", o.items[2].second)
        assertEquals("Session 4 of 7: Maths, 17:30 to 17:55", o.items[3].second)
        assertEquals(listOf("✓", "✓", "✓", ""), o.rows.take(4).map { it[4] })
        assertEquals("All 7 sessions done. Well done, take a proper rest!", run(mapOf("by" to "Finish by a time", "done" to "7")).items[3].second)
        assertEquals(7, fitting(960, 1200, 25, 5, 15, 4, 30))
        assertEquals(8, fitting(960, 1205, 25, 5, 15, 4, 30)) // 20:05 exactly still fits
    }

    @Test fun pastMidnightAndOwnTimes() {
        // 50/10/20 from 23:00: 23:00-23:50, 00:00-00:50, 01:00-01:50 (next day).
        val n = run(mapOf("start" to "23:00", "preset" to "Long focus 50 / 10 / 20", "count" to "3", "subjects" to ""))
        assertEquals("01:50 (next day), 2 h 50 min after you start", n.items[2].second)
        assertEquals(listOf("2", "Study", "00:00 (next day) to 00:50 (next day)", "Break 10 min", ""), n.rows[1])
        // Finish by 01:00 from 22:00 (classic): 22:00, 22:30, 23:00, 23:30, long break, 00:10 -> 5 sessions; a 6th would end 01:05.
        val f = run(mapOf("start" to "22:00", "by" to "Finish by a time", "end" to "01:00"))
        assertEquals(5, f.rows.size)
        assertEquals("00:35 (next day), 2 h 35 min after you start", f.items[2].second)
        // Own times 40/5/20, long break after every 2: 16:00-16:40, 16:45-17:25, long to 17:45, 17:45-18:25, 18:30-19:10.
        val own = run(mapOf("preset" to "My own times below", "focus" to "40", "short" to "5", "long" to "20", "every" to "2", "count" to "4"))
        assertEquals("2 short, 1 long = 30 min", own.items[1].second)
        assertEquals("19:10, 3 h 10 min after you start", own.items[2].second)
        assertEquals("Long break 20 min, until 17:45", own.rows[1][3])
    }

    @Test fun badInput() {
        val e = assertThrows(InputError::class.java) { run(mapOf("start" to "4pm")) }
        assertTrue(e.message!!.contains("HH:MM"))
        assertThrows(InputError::class.java) { run(mapOf("start" to "25:00")) }
        assertThrows(InputError::class.java) { run(mapOf("count" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("count" to "eight")) }
        assertThrows(InputError::class.java) { run(mapOf("every" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("preset" to "My own times below", "focus" to "abc")) }
        val d = assertThrows(InputError::class.java) { run(mapOf("done" to "9")) }
        assertTrue(d.message!!.contains("at most 8"))
        val t = assertThrows(InputError::class.java) { run(mapOf("by" to "Finish by a time", "end" to "16:10")) }
        assertTrue(t.message!!.contains("not enough time"))
        // 30 sessions of 120 minutes cannot fit in a 16-hour day.
        assertThrows(InputError::class.java) { run(mapOf("preset" to "My own times below", "focus" to "120", "count" to "30")) }
    }
}
