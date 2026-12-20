package com.smallapps.digitaldetoxtimer

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val spec = buildSpec()
    private val today = LocalDate.parse("2026-12-16")
    private fun run(m: Map<String, String> = emptyMap()) = spec.compute(spec.defaults() + ("today" to "2026-12-16") + m)

    @Test fun defaults() {
        // 10-16 Dec: 45 + 90 + 30 + 60 + 20 + 75 + 50 = 370 min = 6h 10m, 52.9 -> 53m a day; 60 min met on 11, 13, 15 Dec.
        // Today 50 of 60; yesterday met, 14 Dec not -> streak 1. Screen: 1500 min / 6 days = 250 = 4h 10m.
        val o = run()
        assertEquals("50m of 1h, 10m to go", o.items[0].second)
        assertEquals("1 day (reach today's goal to keep it)", o.items[1].second)
        assertEquals("6h 10m in total, 53m a day, goal met 3 of 7 days", o.items[2].second)
        assertEquals("Fri 11 Dec, 1h 30m", o.items[3].second)
        assertEquals("Family dinner, no phones, 1h 30m", o.items[4].second)
        assertEquals("4h 10m a day (6 days logged)", o.items[5].second)
        assertEquals(listOf("Wed 16 Dec", "50m", "—", "", "Fajr walk"), o.rows[0])
        assertEquals(listOf("Tue 15 Dec", "1h 15m", "Met", "3h 15m", "Reading before sleep"), o.rows[1])
    }

    @Test fun midnightAndScreenChange() {
        assertEquals(120, spanMinutes("23:00-01:00", "x")); assertEquals(90, spanMinutes("21:00-22:30", "x"))
        val o = run(mapOf("log" to "2026-12-16, 23:00-01:00, Sleep early\n2026-12-15, 2h, walk", "screen" to "2026-12-05, 5h\n2026-12-15, 4h 30m"))
        assertEquals("2h of 1h, goal met", o.items[0].second)
        assertEquals("2 days", o.items[1].second)
        assertEquals("4h 30m a day, down 30m from the week before", o.items[5].second)
    }

    @Test fun durations() {
        assertEquals(80, parseMinutes("1h 20m", "x")); assertEquals(45, parseMinutes("45", "x")); assertEquals(120, parseMinutes("2h", "x"))
        assertEquals("1h 5m", hm(65)); assertEquals("0m", hm(0))
    }

    @Test fun groupedMinutesAndNotesStayWhole() {
        // Before: split(",") read "1,200" as 1 minute with the note "200, hike, then lunch". 1,200 min = 20h.
        val s = parseSessions("2026-12-14, 1,200, Hike to Daman-e-Koh, then lunch", today)[0]
        assertEquals(1200, s.minutes); assertEquals("Hike to Daman-e-Koh, then lunch", s.what)
        assertEquals("20h", hm(s.minutes))
        // Screen time written as minutes with a comma: 1,005 min = 16h 45m.
        assertEquals(1005, parseScreen("2026-12-14, 1,005", today)[LocalDate.parse("2026-12-14")])
        // No spaces after commas still reads date, time, note.
        assertEquals(90, parseSessions("2026-12-15,90,walk", today)[0].minutes)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseSessions("2026-12-15, 12,00, x", today) }
        assertThrows(InputError::class.java) { parseSessions("2026-12-15, 1,500, x", today) } // more than 1,440 minutes in a day
        assertThrows(InputError::class.java) { parseSessions("2026-12-17, 30m, x", today) }
        assertThrows(InputError::class.java) { parseSessions("2026-12-15, a while, x", today) }
        assertThrows(InputError::class.java) { parseSessions("2026-12-15, 25:00-26:00, x", today) }
        assertThrows(InputError::class.java) { parseSessions("2026-12-15, 0m, x", today) }
        val e = assertThrows(InputError::class.java) { parseSessions("2026-12-15, 20h\n2026-12-15, 5h", today) }
        assertTrue(e.message!!.contains("more than 24 hours"))
        assertThrows(InputError::class.java) { parseScreen("2026-12-15, 4h\n2026-12-15, 5h", today) }
        assertThrows(InputError::class.java) { run(mapOf("log" to "", "screen" to "")) }
        assertThrows(InputError::class.java) { run(mapOf("goal" to "0")) }
    }
}
