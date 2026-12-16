package com.smallapps.gascylindertracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    // Gaps 35, 33, 36 days -> average 34.67, next refill 35 days after 2 December 2026.
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }
    @Test fun next() { val o = run(); assertEquals("Wednesday, 6 January 2027", o.items[0].second); assertEquals("21", o.items[1].second); assertEquals("34.7 days", o.items[2].second) }
    @Test fun cost() { assertEquals("2,769.23", run().items[4].second) }
    @Test fun one() { assertThrows(InputError::class.java) { run(mapOf("dates" to "2026-01-01")) } }
}
