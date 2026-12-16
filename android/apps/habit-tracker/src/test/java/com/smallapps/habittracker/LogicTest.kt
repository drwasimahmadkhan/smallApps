package com.smallapps.habittracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val today = LocalDate.parse("2026-12-16")
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun defaults() {
        // Fajr: 15 marks = 1-15 Dec, one N on 4 Dec, then 11 Y -> streak 11, best 11, 14/15 = 93%. Today not yet marked.
        // Walk: 5-15 Dec, YY-YN then 6 Y -> streak 6, best 6, 9 of 10 = 90%. Read: 10-16 Dec all Y -> 7, done today.
        // No sugar: 1-12 Dec, last marked 12 Dec, so 13, 14, 15 Dec unmarked -> streak 0, best 6, 10/12 = 83% (below 85%).
        val o = run()
        assertEquals(listOf("Fajr on time", "11", "11", "93%", "YYYYYY·", "Mark today"), o.rows[0])
        assertEquals(listOf("Walk 30 minutes", "6", "6", "90%", "YYYYYY·", "Mark today"), o.rows[1])
        assertEquals(listOf("Read 10 pages", "7", "7", "100%", "YYYYYYY", "Done today"), o.rows[2])
        assertEquals(listOf("No sugar", "0", "6", "83%", "YYY····", "Not marked for 3 days"), o.rows[3])
        assertEquals("1 of 4", o.items[0].second)
        assertEquals("Fajr on time, Walk 30 minutes, No sugar", o.items[1].second)
        assertEquals("Fajr on time, 11 days", o.items[2].second)
        assertEquals("No sugar", o.items[4].second)
    }

    @Test fun restDaysAndMisses() {
        assertEquals(3, currentStreak(Habit("Gym", LocalDate.parse("2026-12-11"), "NY-YY-"), today))
        assertEquals(4, bestStreak("YY-YYNY")); assertEquals(3, bestStreak("YY-YNY"))
        val o = run(mapOf("habits" to "Gym, 2026-12-14, YYN"))
        assertEquals("0", o.rows[0][1]); assertEquals("Missed today", o.rows[0][5]); assertEquals("67%", o.rows[0][3])
    }

    @Test fun startsToday() {
        val o = run(mapOf("habits" to "Drink water, 2026-12-16", "days" to "3"))
        assertEquals(listOf("Drink water", "0", "0", "—", "···", "Mark today"), o.rows[0])
        assertEquals("No streak running", o.items[2].second); assertEquals("None", o.items[4].second)
    }

    @Test fun unmarkedGap() { assertEquals(2L, unlogged(Habit("X", LocalDate.parse("2026-12-10"), "YYYY"), today)) }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseHabits("", today) }
        assertThrows(InputError::class.java) { parseHabits("Walk, 2026-12-17, Y", today) }
        assertThrows(InputError::class.java) { parseHabits("Walk, 2026-12-15, YYY", today) }
        assertThrows(InputError::class.java) { parseHabits("Walk, 2026-12-15, YX", today) }
        val e = assertThrows(InputError::class.java) { run(mapOf("days" to "0")) }
        assertTrue(e.message!!.contains("Days to show"))
    }
}
