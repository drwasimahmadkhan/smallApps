package com.smallapps.hydrationforramadan

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun defaults() {
        val o = spec.compute(spec.defaults())
        // 2.5 l / 250 ml = 10 glasses; awake 17:30-23:30 (360) + 04:15-05:15 (60) = 420 min; glass k at (k+0.5)*42 min.
        assertEquals("10", o.items[0].second); assertEquals("17:51", o.items[1].second); assertEquals(10, o.rows.size); assertEquals("04:54", o.items[2].second)
    }
    @Test fun noSleepWindow() { assertEquals(listOf(18 * 60 + 60, 18 * 60 + 180), plan(18 * 60, 22 * 60, 23 * 60, 3 * 60, 2)) }
    @Test fun sleepsThroughSehri() {
        // Sleeps 23:30 to 06:00, after sehri: glasses only in the 360 awake minutes 17:30-23:30, at 90 and 270 minutes.
        assertEquals(listOf("19:00", "22:00"), plan(17 * 60 + 30, 5 * 60 + 15, 23 * 60 + 30, 6 * 60, 2).map { hhmm(it) })
    }
    @Test fun roundsUp() { assertEquals("9", spec.compute(spec.defaults() + mapOf("goal" to "2", "glass" to "230")).items[0].second) }
    @Test fun sleepAtIftarThroughSehriHasNoAwakeTime() {
        // Asleep from iftar (17:30) until 06:00, after sehri (05:15): no awake window, so no glasses are planned.
        val e = assertThrows(InputError::class.java) { plan(17 * 60 + 30, 5 * 60 + 15, 17 * 60 + 30, 6 * 60, 2) }
        assertEquals("There is no time awake between iftar and sehri. Check the times.", e.message)
        assertEquals(0, awakeMinutes(17 * 60 + 30, 5 * 60 + 15, 17 * 60 + 30, 6 * 60))
        // Waking before sehri leaves just the awake stretch from wake to sehri.
        assertEquals(60, awakeMinutes(17 * 60 + 30, 5 * 60 + 15, 17 * 60 + 30, 4 * 60 + 15))
    }
    @Test fun badTime() {
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("iftar" to "25:00")) }
        assertThrows(InputError::class.java) { plan(300, 300, 0, 0, 2) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("glass" to "10")) }
    }
}
