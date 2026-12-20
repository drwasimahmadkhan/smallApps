package com.smallapps.hydrationforramadan

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private fun run(m: Map<String, String>) = spec.compute(spec.defaults() + m)
    @Test fun defaults() {
        val o = spec.compute(spec.defaults())
        // 2.5 l / 250 ml = 10 glasses; awake 17:30-23:30 (360) + 04:15-05:15 (60) = 420 min; glass k at (k+0.5)*42 min:
        // first 21 min after 17:30 = 17:51; last at 399 min = 360 + 39, so 39 min after 04:15 = 04:54.
        assertEquals("10", o.items[0].second); assertEquals("17:51", o.items[1].second); assertEquals("04:54", o.items[2].second)
        assertEquals("2.5 L", o.items[3].second); assertEquals("7 h 0 min", o.items[4].second); assertEquals("42 min", o.items[5].second)
        assertEquals(10, o.rows.size); assertEquals(listOf("2", "18:33"), o.rows[1])
    }
    @Test fun noSleepWindow() { assertEquals(listOf(18 * 60 + 60, 18 * 60 + 180), plan(18 * 60, 22 * 60, 23 * 60, 3 * 60, 2)) }
    @Test fun sleepsThroughSehri() {
        // Sleeps 23:30 to 06:00, after sehri: glasses only in the 360 awake minutes 17:30-23:30, at 90 and 270 minutes.
        assertEquals(listOf("19:00", "22:00"), plan(17 * 60 + 30, 5 * 60 + 15, 23 * 60 + 30, 6 * 60, 2).map { hhmm(it) })
        assertEquals(360, awakeMinutes(17 * 60 + 30, 5 * 60 + 15, 23 * 60 + 30, 6 * 60))
    }
    @Test fun roundsUp() {
        // 2,000 ml / 230 ml = 8.7, so 9 glasses holding 9 x 230 = 2,070 ml.
        val o = run(mapOf("goal" to "2", "glass" to "230")); assertEquals("9", o.items[0].second); assertEquals("2.07 L", o.items[3].second)
        // 8 litres in 50 ml sips over 420 minutes is a sip every 2.6 minutes, which the note flags.
        assertTrue(run(mapOf("goal" to "8", "glass" to "50")).note.startsWith("That is a glass less than every 10 minutes"))
    }
    @Test fun sleepAtIftarThroughSehriHasNoAwakeTime() {
        // Asleep from iftar (17:30) until 06:00, after sehri (05:15): no awake window, so no glasses are planned.
        val e = assertThrows(InputError::class.java) { plan(17 * 60 + 30, 5 * 60 + 15, 17 * 60 + 30, 6 * 60, 2) }
        assertEquals("There is no time awake between iftar and sehri. Check the times.", e.message)
        assertEquals(0, awakeMinutes(17 * 60 + 30, 5 * 60 + 15, 17 * 60 + 30, 6 * 60))
        // Waking before sehri leaves just the awake stretch from wake to sehri.
        assertEquals(60, awakeMinutes(17 * 60 + 30, 5 * 60 + 15, 17 * 60 + 30, 4 * 60 + 15))
    }
    @Test fun badTime() {
        assertThrows(InputError::class.java) { run(mapOf("iftar" to "25:00")) }
        assertThrows(InputError::class.java) { plan(300, 300, 0, 0, 2) }
        assertThrows(InputError::class.java) { run(mapOf("glass" to "10")) }
        assertThrows(InputError::class.java) { run(mapOf("goal" to "lots")) }
        // Waking at 22:00 before going to sleep at 23:30 is a mistake in the times.
        assertTrue(assertThrows(InputError::class.java) { run(mapOf("wake" to "22:00")) }.message!!.contains("before you go to sleep"))
    }
}
