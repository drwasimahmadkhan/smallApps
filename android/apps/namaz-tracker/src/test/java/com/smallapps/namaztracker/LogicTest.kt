package com.smallapps.namaztracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val s = buildSpec()
    private val d = s.defaults() + ("today" to "2026-12-16")
    @Test fun defaults() {
        // 7 days x 5 = 35 prayers. Fajr J J J J J + one M (11th) + one Q (13th). Every other prayer on time.
        // Prayed 34/35 = 97.1%, on time 33 = 94.3%. Jamaat: Fajr 5 + Zuhr 1 + Asr 1 + Maghrib 7 + Isha 5 = 19.
        // Full days: all but the 11th and 13th = 5; streak 14, 15, 16 = 3.
        val o = s.compute(d)
        assertEquals("34 of 35 (97.1%)", o.items[0].second); assertEquals("33 (94.3%)", o.items[1].second)
        assertEquals("19", o.items[2].second); assertEquals("1, prayed late 1", o.items[3].second)
        assertEquals("5 of 7 logged (7 days in period)", o.items[4].second); assertEquals("3 days", o.items[5].second)
        assertEquals("Fajr", o.items[6].second); assertEquals("1", o.items[7].second)
        assertEquals(listOf("Fajr", "5", "5", "1", "1", "71%"), o.rows[0]); assertEquals(listOf("Isha", "7", "5", "0", "0", "100%"), o.rows[4])
    }
    @Test fun streakAndGaps() {
        val log = parseLog("2026-12-14: JJJJJ\n2026-12-15: p p p p p", LocalDate.of(2026, 12, 16))
        // Today not logged yet: the streak counts back from yesterday.
        assertEquals(2, streak(log, LocalDate.of(2026, 12, 16))); assertEquals(0, streak(log, LocalDate.of(2026, 12, 18)))
        val o = s.compute(mapOf("log" to "2026-12-15: PPPPP", "period" to "Last 30 days", "madeUp" to "0", "today" to "2026-12-16"))
        assertEquals("1 of 1 logged (30 days in period)", o.items[4].second); assertEquals("None, well done", o.items[6].second)
    }
    @Test fun oldDaysOutsidePeriod() {
        val o = s.compute(mapOf("log" to "2026-11-01: MMMMM\n2026-12-16: JJJJJ", "period" to "Last 7 days", "madeUp" to "2", "today" to "2026-12-16"))
        assertEquals("5 of 5 (100.0%)", o.items[0].second); assertEquals("3", o.items[7].second)
        val all = s.compute(mapOf("log" to "2026-11-01: MMMMM\n2026-12-16: JJJJJ", "period" to "All days logged", "madeUp" to "9", "today" to "2026-12-16"))
        assertEquals("5 of 10 (50.0%)", all.items[0].second); assertEquals("0", all.items[7].second)
        assertEquals("1 of 2 logged (46 days in period)", all.items[4].second)
    }
    @Test fun bad() {
        val t = LocalDate.of(2026, 12, 16)
        assertThrows(InputError::class.java) { parseLog("2026-12-14: JJJJ", t) }
        assertThrows(InputError::class.java) { parseLog("2026-12-14: JJJJX", t) }
        assertThrows(InputError::class.java) { parseLog("2026-12-17: JJJJJ", t) }
        assertThrows(InputError::class.java) { parseLog("2026-12-14: JJJJJ\n2026-12-14: PPPPP", t) }
        val e = assertThrows(InputError::class.java) { parseLog("", t) }
        assertEquals("Add at least one day.", e.message)
    }
}
