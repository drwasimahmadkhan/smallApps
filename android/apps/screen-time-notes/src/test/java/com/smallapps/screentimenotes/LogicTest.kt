package com.smallapps.screentimenotes

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val today = LocalDate.parse("2026-12-16")
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun defaults() {
        // This week 190 + 170 + 255 + 210 + 165 + 160 + 150 = 1,300 min / 7 = 185.7 = 3:06; goal 3:00 met on 11, 14, 15, 16 Dec.
        // Week before 270 + 250 + 320 + 230 + 240 + 220 + 210 = 1,740 / 7 = 248.6; 62.9 min less = 1:03, 25% down.
        // YouTube 80 + 65 + 120 + 90 + 50 + 55 + 45 = 505 min = 8:25, 72 a day = 1:12; over 1:00 on 10, 11, 12, 13 Dec.
        // A year: 185.7 x 365 / 60 = 1,130 hours = 47 days.
        val o = run()
        assertEquals("2:30 of your 3:00 goal (0:30 under)", o.items[0].second)
        assertEquals("3:06 a day on average, goal met 4 of 7 days", o.items[1].second)
        assertEquals("1:03 less a day (down 25%)", o.items[2].second)
        assertEquals("3", o.items[3].second)
        assertEquals("YouTube, 8:25 (1:12 a day)", o.items[4].second)
        assertEquals("YouTube over 1:00 on 4 days", o.items[5].second)
        assertEquals("About 1,130 hours, 47 whole days", o.items[6].second)
        assertEquals(listOf("Wed 16 Dec", "2:30", "Met", "YouTube 0:45"), o.rows[0])
        assertEquals(listOf("Sat 12 Dec", "4:15", "1:15 over", "YouTube 2:00"), o.rows[4])
        assertEquals(14, o.rows.size)
    }

    @Test fun nextDayNotLogged() {
        // 17 Dec: the week is 11-17 Dec with 6 days logged, 1,110 / 6 = 185 = 3:05. The streak still counts up to yesterday.
        val o = run(mapOf("today" to "2026-12-17"))
        assertEquals("Not logged yet", o.items[0].second)
        assertEquals("3:05 a day on average, goal met 4 of 6 days", o.items[1].second)
        assertEquals("3", o.items[3].second)
        assertEquals(listOf("Thu 17 Dec", "—", "Not logged", ""), o.rows[0])
        assertEquals("Log two weeks to compare", run(mapOf("log" to "2026-12-16, 1:00")).items[2].second)
    }

    @Test fun timeFormats() {
        assertEquals(225, parseMinutes("3:45", "t")); assertEquals(45, parseMinutes("45m", "t")); assertEquals(150, parseMinutes("2h 30m", "t"))
        assertEquals(120, parseMinutes("2 hours", "t")); assertEquals(90, parseMinutes("90 min", "t"))
        val d = parseLog("2026-12-16, 3:00, Google Chrome 0:30, YouTube 1h 5m, youtube 10m", today)[0]
        assertEquals(30, d.apps["Google Chrome"]); assertEquals(65, d.apps["YouTube"]); assertEquals(10, d.apps["youtube"])
        assertEquals("No limits set", run(mapOf("limits" to "")).items[5].second)
        assertEquals("4:00 of your 3:00 goal (1:00 over)", run(mapOf("log" to "2026-12-16, 4:00")).items[0].second)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseLog("", today) }
        assertThrows(InputError::class.java) { parseLog("2026-12-17, 2:00", today) }
        assertThrows(InputError::class.java) { parseLog("2026-12-16, 25:00", today) }
        assertThrows(InputError::class.java) { parseLog("2026-12-16, 2:75", today) }
        assertThrows(InputError::class.java) { parseLog("2026-12-16, 1:00, YouTube 2:00", today) }
        assertThrows(InputError::class.java) { parseLog("2026-12-16, 1:00\n2026-12-16, 2:00", today) }
        assertThrows(InputError::class.java) { parseLog("2026-12-16, a lot", today) }
        assertThrows(InputError::class.java) { run(mapOf("goal" to "0:00")) }
        assertThrows(InputError::class.java) { run(mapOf("limits" to "YouTube")) }
        val e = assertThrows(InputError::class.java) { parseLog("2026-12-16, 1:00, YouTube", today) }
        assertEquals("Line 1: write each app with its time, like \"YouTube 0:45\".", e.message)
    }
}
