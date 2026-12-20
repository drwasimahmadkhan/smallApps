package com.smallapps.fastingtracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let {
        it.compute(it.defaults() + mapOf("startDate" to "2026-12-15", "startTime" to "20:00", "nowDate" to "2026-12-16", "nowTime" to "10:30") + m)
    }

    @Test fun currentFast() {
        // 20:00 to 10:30 next day = 14 h 30 min = 870 of 960 min = 90.6%; 1 h 30 min left until 12:00 Wed 16 Dec; eat until 20:00.
        val o = run()
        assertEquals("14 h 30 min (91% of 16 h)", o.items[0].second)
        assertEquals("1 h 30 min, until Wed 16 Dec, 12:00", o.items[1].second)
        assertEquals("Wed 16 Dec, 12:00 to Wed 16 Dec, 20:00 (8 h)", o.items[2].second)
        assertEquals("[#########.] 91%", o.text)
    }

    @Test fun reachedAndNotStarted() {
        // 18:6 from 20:00 reaches its goal at 14:00; at 15:10 that was 1 h 10 min ago.
        assertEquals("Goal reached 1 h 10 min ago", run(mapOf("plan" to "18:6", "nowTime" to "15:10")).items[1].second)
        assertEquals("Not started; starts in 45 min", run(mapOf("startDate" to "2026-12-16", "startTime" to "11:15")).items[0].second)
        assertEquals(20, planHours("Custom", "20")); assertEquals(23, planHours("23:1 (one meal a day)", ""))
    }

    @Test fun history() {
        // Lengths 16 h 30, 15 h, 18 h 30, 16 h, 16 h = 4,920 min / 5 = 984 min = 16 h 24 min. 4 of 5 reach 16 h; the last three in a row.
        val o = run()
        assertEquals("5 logged, average 16 h 24 min", o.items[3].second)
        assertEquals("4 of 5 (16 h or more)", o.items[4].second)
        assertEquals("3 fasts in a row", o.items[5].second)
        assertEquals("18 h 30 min, started 2026-12-12", o.items[6].second)
        assertEquals(listOf("Fri 11 Dec, 21:00", "Sat 12 Dec, 12:00", "15 h", "Short by 1 h"), o.rows[1])
        assertEquals("None logged", run(mapOf("log" to "")).items[3].second)
    }

    @Test fun customThirtyHourFastClampsEatingWindow() {
        // Plan: Custom 30 h from Tue 15 Dec 20:00 reaches its goal Thu 17 Dec 02:00; no negative eating window.
        val o = run(mapOf("plan" to "Custom", "custom" to "30"))
        assertEquals("Thu 17 Dec, 02:00 to Thu 17 Dec, 02:00 (0 h)", o.items[2].second)
    }

    @Test fun badInput() {
        assertThrows(InputError::class.java) { parseLog("2026-12-10 20:00") }
        assertThrows(InputError::class.java) { parseLog("2026-12-11 20:00, 2026-12-10 12:00") }
        assertThrows(InputError::class.java) { run(mapOf("startTime" to "8pm")) }
        assertThrows(InputError::class.java) { run(mapOf("plan" to "Custom", "custom" to "60")) }
        val e = assertThrows(InputError::class.java) { run(mapOf("startDate" to "2026-12-01")) }
        assertEquals("This fast started more than 3 days ago; check the start date and time.", e.message)
    }
}
