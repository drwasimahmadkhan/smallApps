package com.smallapps.habitbreaker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun streak() {
        // 1 Oct -> 16 Dec 2026 = 30 + 30 + 16 = 76 days; 76 x 450 = 34,200; 76 x 40 min = 50.67 h; day 90 = 30 Dec.
        val o = run()
        assertEquals("Smoking-free" to "76 days", o.items[0]); assertEquals("34,200", o.items[1].second); assertEquals("50.7 hours", o.items[2].second)
        assertEquals("90 days on Wednesday, 30 December 2026 (14 days to go)", o.items[3].second); assertEquals("New record", o.items[4].second); assertEquals("164,250", o.items[5].second)
    }

    @Test fun early() {
        // 6 days so far against a best of 21: day 22 beats it, 16 more days
        val o = run(mapOf("since" to "2026-12-10")); assertEquals("16 days to beat it", o.items[4].second); assertTrue(o.items[3].second.startsWith("7 days on Thursday, 17 December 2026 (1 day to go)"))
        assertEquals("Equal to your best; one more day beats it", run(mapOf("since" to "2026-11-25")).items[4].second)
        // 20 days against 21: day 22 is 2 days away; 1 day against a best of 1 is equal.
        assertEquals("2 days to beat it", run(mapOf("since" to "2026-11-26")).items[4].second)
        assertEquals("1 day", run(mapOf("since" to "2026-12-15")).items[0].second)
    }

    @Test fun anniversaries() {
        // 1 Jan 2020 to 16 Dec 2026: 1,000 days are long past; the 7th anniversary, 1 Jan 2027 (a Friday), is 16 days away.
        assertEquals("7 years on Friday, 1 January 2027 (16 days to go)", run(mapOf("since" to "2020-01-01")).items[3].second)
        // 16 Dec 2025 to 16 Dec 2026 = 365 days, so the next one is 2 years.
        assertTrue(run(mapOf("since" to "2025-12-16")).items[3].second.startsWith("2 years on Thursday, 16 December 2027 (365 days to go)"))
        assertEquals("Habit-free" to "0 days", run(mapOf("habit" to " ", "since" to "2026-12-16")).items[0])
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("since" to "2027-01-01")) }
        assertThrows(InputError::class.java) { run(mapOf("cost" to "-1")) }
        assertThrows(InputError::class.java) { run(mapOf("time" to "2000")) }
        assertThrows(InputError::class.java) { run(mapOf("best" to "2.5")) }
        assertThrows(InputError::class.java) { run(mapOf("habit" to "x".repeat(41))) }
        val e = assertThrows(InputError::class.java) { run(mapOf("since" to "2026-12-17")) }
        assertEquals("The last time is after today.", e.message)
    }
}
