package com.smallapps.habitbreaker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }
    @Test fun streak() { val o = run(); assertEquals("76 days", o.items[0].second); assertEquals("34,200", o.items[1].second); assertEquals("50.7 hours", o.items[2].second); assertEquals("90 days on Wednesday, 30 December 2026", o.items[3].second); assertEquals("New record", o.items[4].second) }
    @Test fun early() { val o = run(mapOf("since" to "2026-12-10")); assertEquals("15 days to beat it", o.items[4].second); assertTrue(o.items[3].second.startsWith("7 days")) }
    @Test fun future() { assertThrows(InputError::class.java) { run(mapOf("since" to "2027-01-01")) } }
}
