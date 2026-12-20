package com.smallapps.pushupcounter

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val today = LocalDate.parse("2026-12-17")
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-17") + m) }

    @Test fun countsRepsFromProximity() {
        val c = RepCounter()
        assertFalse(c.feed(0, false))
        c.feed(1000, true); assertTrue(c.feed(1400, false)) // down then up: 1 rep
        c.feed(1500, true); assertFalse(c.feed(1600, false)) // only 200 ms after the last rep: a bounce
        c.feed(2000, true); assertTrue(c.feed(2600, false)) // 2 reps
        c.feed(3500, true); assertFalse(c.feed(3550, false)) // near for 50 ms: a glitch
        assertEquals(2, c.count)
        assertTrue(isNear(0.0, 5.0)); assertFalse(isNear(5.0, 5.0))
        assertTrue(isNear(2.9, 10.0)); assertFalse(isNear(3.0, 10.0)) // centimetre sensor: near under 3 cm
        assertTrue(isNear(0.0, 1.0)); assertFalse(isNear(1.0, 1.0))
    }

    @Test fun defaultLog() {
        // Totals: 37, 45, 50, 53, 58, 45 (today, 25 + 20). Last 7 days (11-17 Dec): 45 + 50 + 53 + 58 + 45 = 251.
        // Streak 14-17 Dec = 4 days (13 Dec missed). Average 288 / 6 = 48.0.
        val o = run()
        assertEquals("45 in 2 sets", o.items[0].second)
        assertEquals("45 of 60, 15 to go (75%)", o.items[1].second)
        assertEquals("251 push-ups", o.items[2].second)
        assertEquals("4 days", o.items[3].second)
        assertEquals("25 on 2026-12-17", o.items[4].second)
        assertEquals("58 on 2026-12-16", o.items[5].second)
        assertEquals("48.0", o.items[6].second)
        assertEquals(listOf("2026-12-17", "25 20", "45", "25"), o.rows[0])
    }

    @Test fun savingSetsAndStreaks() {
        val log = buildSpec().defaults()["log"]
        assertTrue(addSet(log, today, 18).endsWith("2026-12-17, 25 20 18"))
        assertTrue(addSet(log, LocalDate.parse("2026-12-18"), 10).endsWith("2026-12-17, 25 20\n2026-12-18, 10"))
        assertEquals("2026-12-17, 5", addSet("", today, 5))
        // The next day before any push-ups, the streak is still alive.
        val next = run(mapOf("today" to "2026-12-18"))
        assertEquals("4 days (do today's to keep it)", next.items[3].second)
        assertEquals("None yet", next.items[0].second)
        val done = run(mapOf("goal" to "40"))
        assertEquals("Done (45 of 40)", done.items[1].second)
        // Two lines for one day are added together.
        assertEquals("30 in 3 sets", run(mapOf("log" to "2026-12-17, 10\n2026-12-17, 10+10")).items[0].second)
    }

    @Test fun badInputIsRefused() {
        val e = assertThrows(InputError::class.java) { run(mapOf("log" to "2026-12-18, 10")) }
        assertTrue(e.message!!.contains("after today"))
        assertThrows(InputError::class.java) { run(mapOf("log" to "2026-12-17 10 10")) }
        assertThrows(InputError::class.java) { run(mapOf("log" to "2026-12-17, ten")) }
        assertThrows(InputError::class.java) { run(mapOf("log" to "2026-12-17, 0")) }
        assertThrows(InputError::class.java) { run(mapOf("log" to "17/12/2026, 10")) }
        assertThrows(InputError::class.java) { run(mapOf("goal" to "0")) }
        assertEquals("No streak running", run(mapOf("log" to "")).items[3].second)
    }
}
