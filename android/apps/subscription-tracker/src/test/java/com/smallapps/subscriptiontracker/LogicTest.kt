package com.smallapps.subscriptiontracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }
    @Test fun totals() { val o = run(); assertEquals("7,120.67", o.items[0].second); assertEquals("YouTube Premium", o.rows[0][0]); assertEquals("2027-01-02", o.rows[0][1]) }
    @Test fun soon() { assertEquals("YouTube Premium, Gym", run(mapOf("soon" to "20")).items[3].second) }
    @Test fun monthEnd() { val s = Sub("x", 1.0, 1, java.time.LocalDate.parse("2026-01-31")); assertEquals("2026-03-31", nextRenewal(s, java.time.LocalDate.parse("2026-03-01")).toString()) }
    @Test fun badCycle() { assertThrows(InputError::class.java) { parseSubs("A, 1, weekly, 2026-01-01") } }
}
