package com.smallapps.eyeexercisereminder

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap(), recorded: String = "") =
        buildSpec { recorded }.let { it.compute(it.defaults() + ("today" to "2026-12-17") + m) }

    @Test fun officeDay() {
        // 09:00 to 17:00 is 480 min = 24 steps of 20; the one at 17:00 is the end of work, so 23 breaks (09:20 to 16:40).
        // 23 × 20 s = 460 s = 7 min 40 s. 20 ft × 0.3048 = 6.096 m -> 6.1 m.
        val o = run()
        assertEquals("23 (every 20 min from 09:00 to 17:00)", o.items[0].second)
        assertEquals("7 min 40 s in the whole day", o.items[1].second)
        assertEquals("Look at something 20 feet (6.1 m) away for 20 seconds", o.items[2].second)
        assertEquals("0 of 23 (0%)", o.items[3].second)
        assertEquals(listOf("1", "09:20"), o.rows[0])
        assertEquals(listOf("23", "16:40"), o.rows[22])
    }

    @Test fun nightShiftAndTimerBreaks() {
        // 22:00 to 06:00 is 8 h = 16 steps of 30 min; the last is 06:00 itself -> 15 breaks, the last at 05:30.
        val n = run(mapOf("start" to "22:00", "end" to "06:00", "every" to "30"))
        assertEquals("15 (every 30 min from 22:00 to 06:00 (next day))", n.items[0].second)
        assertEquals(listOf("15", "05:30 (next day)"), n.rows.last())
        // Two timer breaks today (yesterday's does not count) + 2 typed = 4 of 23 = 17.4% -> 17%.
        val o = run(mapOf("extra" to "2"), recorded = "2026-12-17\n2026-12-17\n2026-12-16")
        assertEquals("4 of 23 (17%), 2 by the timer", o.items[3].second)
    }

    @Test fun liveCycle() {
        assertEquals(Cycle(false, 1200, 0), cycleAt(1200, 20, 0))
        assertEquals(Cycle(false, 1, 0), cycleAt(1200, 20, 1199))
        assertEquals(Cycle(true, 20, 0), cycleAt(1200, 20, 1200))
        assertEquals(Cycle(true, 1, 0), cycleAt(1200, 20, 1219))
        assertEquals(Cycle(false, 1200, 1), cycleAt(1200, 20, 1220))
        assertEquals(1200L, breakNow(1200, 20, 500))
        assertEquals(1205L, breakNow(1200, 20, 1205)) // already looking away
        assertEquals(2420L, breakNow(1200, 20, 1230)) // 10 s into the second round
        assertEquals("7 min 40 s", minSec(460))
    }

    @Test fun shortDay() {
        // 10 minutes of screen work with breaks every 20: no break falls inside.
        val o = run(mapOf("start" to "09:00", "end" to "09:10"))
        assertEquals("0 of 0", o.items[3].second)
        assertTrue(o.rows.isEmpty())
    }

    @Test fun badInputIsRefused() {
        val e = assertThrows(InputError::class.java) { run(mapOf("start" to "9am")) }
        assertTrue(e.message!!.contains("HH:MM"))
        assertThrows(InputError::class.java) { run(mapOf("end" to "09:00")) }
        assertThrows(InputError::class.java) { run(mapOf("end" to "25:00")) }
        assertThrows(InputError::class.java) { run(mapOf("every" to "2")) }
        assertThrows(InputError::class.java) { run(mapOf("look" to "abc")) }
    }
}
