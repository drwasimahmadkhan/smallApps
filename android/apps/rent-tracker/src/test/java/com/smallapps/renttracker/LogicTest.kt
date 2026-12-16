package com.smallapps.renttracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("now" to "2026-12") + m) }
    @Test fun owed() { val o = run(); assertEquals("50,000 still due", o.items[0].second); assertEquals("220,000", o.items[2].second) }
    @Test fun increase() { val o = run(mapOf("now" to "2027-07", "paid" to "")); assertEquals("49,500", o.items[1].second); assertEquals(13, o.rows.size) }
    @Test fun before() { assertThrows(InputError::class.java) { run(mapOf("now" to "2026-06")) } }
}
