package com.smallapps.pomodorofocus

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap(), recorded: String = "") =
        buildSpec { recorded }.let { it.compute(it.defaults() + ("today" to "2026-12-17") + m) }

    @Test fun statsFromTheLog() {
        // 13 Dec 6×25 = 150, 14 Dec 8×25 = 200, 15 Dec 4×50 = 200, 16 Dec 9×25 = 225 minutes.
        // 7 days: 27 sessions, 775 min = 12 h 55 min, 775 / 7 = 110.7 -> about 1 h 51 min a day.
        // Goal 8: 16 Dec has 9, 15 Dec only 4 -> 1 day in a row (today has none yet).
        val o = run()
        assertEquals("0 sessions, 0 min · 8 to go for your goal of 8", o.items[0].second)
        assertEquals("1 day", o.items[1].second)
        assertEquals("27 sessions, 12 h 55 min (about 1 h 51 min a day)", o.items[2].second)
        assertEquals("Wed 16 Dec: 9 sessions, 3 h 45 min", o.items[3].second)
        assertEquals("4 × 25 min focus + 3 short and 1 long break = 2 h 10 min", o.items[4].second) // 100 + 15 + 15
        assertEquals("Report 9 h 35 min, Study 3 h 20 min", o.items[5].second) // 150 + 200 + 225 = 575
        assertEquals(listOf("Today", "0", "0 min", "8 short"), o.rows[0])
        assertEquals(listOf("Tue 15 Dec", "4", "3 h 20 min", "4 short"), o.rows[2])
    }

    @Test fun timerSessionsCountToday() {
        val day = LocalDate.parse("2026-12-17")
        val line = logLine(day, 25, " Report,  draft ")
        assertEquals("2026-12-17, 1, 25, Report draft", line)
        assertEquals("2026-12-17, 1, 50", logLine(day, 50, ""))
        val o = run(recorded = List(8) { line }.joinToString("\n"))
        assertEquals("8 sessions, 3 h 20 min · goal of 8 reached", o.items[0].second)
        assertEquals("2 days", o.items[1].second)
        assertTrue(o.items[5].second.startsWith("Report 9 h 35 min, "))
        assertTrue(o.items[5].second.contains("Report draft 3 h 20 min"))
    }

    @Test fun phasesAndClock() {
        assertEquals(Phase.SHORT, nextPhase(Phase.FOCUS, 1, 4))
        assertEquals(Phase.SHORT, nextPhase(Phase.FOCUS, 3, 4))
        assertEquals(Phase.LONG, nextPhase(Phase.FOCUS, 4, 4))
        assertEquals(Phase.LONG, nextPhase(Phase.FOCUS, 8, 4))
        assertEquals(Phase.LONG, nextPhase(Phase.FOCUS, 1, 1))
        assertEquals(Phase.FOCUS, nextPhase(Phase.LONG, 4, 4))
        assertEquals("25:00", clock(1500)); assertEquals("0:59", clock(59))
        assertEquals("1:02:05", clock(3725)); assertEquals("0:00", clock(-3))
        assertEquals(50 * 2 + 10 + 20, roundMinutes(Timing(50, 10, 20, 2)))
    }

    @Test fun emptyLog() {
        val o = run(mapOf("log" to "", "task" to ""))
        assertEquals("Nothing logged yet", o.items[3].second)
        assertEquals("No tasks named", o.items[5].second)
        assertEquals("0 days", o.items[1].second)
    }

    @Test fun badInputIsRefused() {
        assertThrows(InputError::class.java) { run(mapOf("focus" to "0")) }
        val e = assertThrows(InputError::class.java) { run(mapOf("log" to "2026-12-14, 4")) }
        assertTrue(e.message!!.startsWith("Log line 1"))
        assertThrows(InputError::class.java) { run(mapOf("log" to "2026-12-18, 1, 25")) }
        assertThrows(InputError::class.java) { run(mapOf("log" to "2026-12-14, 2, 25.5")) }
        assertThrows(InputError::class.java) { run(mapOf("every" to "four")) }
    }
}
