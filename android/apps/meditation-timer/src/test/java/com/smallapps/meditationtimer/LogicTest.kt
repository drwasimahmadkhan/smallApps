package com.smallapps.meditationtimer

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap(), recorded: String = "") =
        buildSpec { recorded }.let { it.compute(it.defaults() + ("today" to "2026-12-17") + m) }

    @Test fun defaults() {
        // 15 s settling in, then 20 minutes: interval bells 5, 10, 15 min into the sit (5:15, 10:15, 15:15 after Start);
        // the 20-minute one is the end bell at 20:15.
        // Log: 12 Dec 10, 14 Dec 15, 15 Dec 20, 16 Dec 10 + 5 = 15. Goal 10: 16, 15, 14 met, 13 empty -> 3 days.
        // 11-17 Dec: 10 + 15 + 20 + 15 = 60 min on 4 days.
        val o = run()
        assertEquals("Start 0:15 · every 5 min: 5:15, 10:15, 15:15 · end 20:15 (3 strikes)", o.items[0].second)
        assertEquals("0 min of your 10 min goal", o.items[1].second)
        assertEquals("3 days", o.items[2].second)
        assertEquals("1 h over 4 of 7 days", o.items[3].second)
        assertEquals("5 sits, 1 h, longest 20 min", o.items[4].second)
        assertEquals(listOf("Wed 16 Dec", "15", "✓"), o.rows[1])
        assertEquals(listOf("Sun 13 Dec", "0", "10 short"), o.rows[4])
    }

    @Test fun bellSchedule() {
        val s = Sit(0, 600, 300, 1)
        val b = bells(s)
        assertEquals(listOf(Bell(0, BellKind.START), Bell(300, BellKind.INTERVAL), Bell(600, BellKind.END)), b)
        assertEquals(2, bells(Sit(0, 600, 0, 1)).size) // no interval bells
        assertEquals(2, bells(Sit(0, 600, 900, 1)).size) // gap longer than the sit
        assertEquals(listOf(Bell(0, BellKind.START)), due(b, -1, 0))
        assertEquals(listOf(Bell(300, BellKind.INTERVAL)), due(b, 299, 301)) // a late tick still rings it once
        assertTrue(due(b, 300, 300).isEmpty())
        assertTrue(run(mapOf("sit" to "60", "interval" to "1")).items[0].second.contains("… (59 in all)"))
    }

    @Test fun partsOfTheSit() {
        val s = Sit(15, 1200, 300, 3)
        assertEquals("Settle in" to 5, partAt(s, 10))
        assertEquals("Sitting" to 1200, partAt(s, 15))
        assertEquals("Sitting" to 1, partAt(s, 1214))
        assertEquals("Done" to 0, partAt(s, 1215))
        assertEquals(2, minutesSat(s, 15 + 125)) // 2 min 5 s sat
        assertEquals(0, minutesSat(s, 10))
        assertEquals(20, minutesSat(s, 5000))
        assertEquals("1:02:05", clock(3725))
    }

    @Test fun timerSitsCount() {
        val o = run(recorded = "2026-12-17, 20")
        assertEquals("20 min of your 10 min goal, done", o.items[1].second)
        assertEquals("4 days", o.items[2].second)
        assertEquals("None yet", run(mapOf("log" to "")).items[4].second)
    }

    @Test fun badInputIsRefused() {
        assertThrows(InputError::class.java) { run(mapOf("sit" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("interval" to "five")) }
        val e = assertThrows(InputError::class.java) { run(mapOf("log" to "2026-12-14")) }
        assertTrue(e.message!!.contains("date and the minutes"))
        assertThrows(InputError::class.java) { run(mapOf("strikes" to "6")) }
    }
}
