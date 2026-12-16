package com.smallapps.savingsgoals

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-01") + m) }
    @Test fun totals() { val o = run(); assertEquals("210,000", o.items[0].second); assertEquals("690,000", o.items[1].second); assertEquals("27%", o.rows[0][1]) }
    @Test fun perMonth() { val o = run(mapOf("goals" to "Bike, 120000, 0, 2027-12-01")); assertEquals("10,007", o.rows[0][3]) }
    @Test fun passed() { assertEquals("Date passed", run(mapOf("goals" to "X, 100, 0, 2026-01-01")).rows[0][3]) }
    @Test fun bad() { assertThrows(InputError::class.java) { parseGoals("Laptop, 1000") } }
}
