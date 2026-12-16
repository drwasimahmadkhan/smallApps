package com.smallapps.grocerybudget

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("month" to "2026-12") + ("today" to "16") + m) }
    @Test fun defaults() { val o = run(); assertEquals("37,300 of 60,000", o.items[0].second); assertEquals("22,700", o.items[1].second); assertEquals("1,419", o.items[2].second); assertEquals("72,269", o.items[3].second) }
    @Test fun over() { assertEquals("Over budget", run(mapOf("budget" to "30000")).items[2].second) }
    @Test fun bad() { assertThrows(InputError::class.java) { run(mapOf("spent" to "vegetables 1800")) } }
}
