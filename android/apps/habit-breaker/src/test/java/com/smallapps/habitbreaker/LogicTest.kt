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
        assertEquals("90 days on Wednesday, 30 December 2026 (14 to go)", o.items[3].second); assertEquals("New record", o.items[4].second); assertEquals("164,250", o.items[5].second)
    }
    @Test fun early() {
        // 6 days so far against a best of 21: day 22 beats it, 16 more days
        val o = run(mapOf("since" to "2026-12-10")); assertEquals("16 days to beat it", o.items[4].second); assertTrue(o.items[3].second.startsWith("7 days"))
        assertEquals("Equal to your best; one more day beats it", run(mapOf("since" to "2026-11-25")).items[4].second)
    }
    @Test fun long() { assertEquals("Past 1,000 days", run(mapOf("since" to "2020-01-01")).items[3].second); assertEquals("Habit-free" to "0 days", run(mapOf("habit" to " ", "since" to "2026-12-16")).items[0]) }
    @Test fun future() {
        assertThrows(InputError::class.java) { run(mapOf("since" to "2027-01-01")) }
        assertThrows(InputError::class.java) { run(mapOf("cost" to "-1")) }
        assertThrows(InputError::class.java) { run(mapOf("time" to "2000")) }
    }
}
