package com.smallapps.planktimer

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun progress() {
        // Best 65 s on 14 Dec. Next: 65 + 10% (6.5, rounded to 5) = 70 s = 1:10; easier holds at 80% = 56 -> 55 s.
        // 65 of 120 s = 54%. From 30 s on 23 Nov to 65 s on 14 Dec: +35 s in 21 days = 11.7 s a week.
        // 55 s to go at 35/21 s a day = 33 days after Mon 14 Dec = Sat 16 Jan 2027.
        val o = run()
        assertEquals("1:05 (2026-12-14)", o.items[0].second)
        assertEquals("1:10, then 2 x 0:55, with 60 s rest between", o.items[1].second)
        assertEquals("54% of 2:00", o.items[2].second)
        assertEquals("+35 s since 2026-11-23 (about 12 s a week)", o.items[3].second)
        assertEquals("About Saturday, 16 January 2027 at this pace", o.items[4].second)
    }

    @Test fun totals() {
        // 75 + 90 + 102 + 120 + 135 + 140 + 165 = 827 s = 13 min 47 s. Sessions on 10 and 14 Dec are in the last 7 days.
        val o = run()
        assertEquals("13 min 47 s over 7 sessions", o.items[6].second)
        assertEquals("2; last one 2 days ago", o.items[5].second)
        assertEquals(listOf("2026-12-14", "1:05", "1:05, 0:55, 0:45", "2 min 45 s"), o.rows[0])
        assertEquals("Mon 14 Dec  #############" + " ".repeat(11) + "  1:05", o.text!!.lines().last())
    }

    @Test fun targetsAndGoal() {
        assertEquals(35, nextTarget(30, 120)); assertEquals(100, nextTarget(90, 100)); assertEquals(130, nextTarget(120, 120))
        assertEquals(65, parseSecs("1:05", "x")); assertEquals(45, parseSecs("45s", "x"))
        val o = run(mapOf("log" to "2026-12-16, 2:05", "sets" to "1"))
        assertEquals("Goal of 2:00 reached; set a new goal or try a harder plank", o.items[2].second)
        assertEquals("2:20", o.items[1].second)
        assertEquals("Log another session on a later day to see progress", o.items[3].second)
    }

    @Test fun badInput() {
        val today = LocalDate.of(2026, 12, 16)
        assertThrows(InputError::class.java) { parseLog("2026-12-14", today) }
        assertThrows(InputError::class.java) { parseLog("2026-12-14, 1:75", today) }
        assertThrows(InputError::class.java) { parseLog("2026-12-14, 0", today) }
        assertThrows(InputError::class.java) { parseLog("2026-12-18, 40", today) }
        assertThrows(InputError::class.java) { run(mapOf("goal" to "two minutes")) }
        val e = assertThrows(InputError::class.java) { parseLog("", today) }
        assertEquals("Add at least one session, like \"2026-12-14, 45\".", e.message)
    }
}
