package com.smallapps.newspaperbilllog

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    // November 2026 has 30 days and 5 Sundays (1, 8, 15, 22, 29).
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("month" to "2026-11") + m) }
    @Test fun defaults() { val o = run(); assertEquals("28", o.items[0].second); assertEquals("1,170.00", o.items[2].second); assertEquals("1,270.00", o.items[1].second) }
    @Test fun sundayMissed() { assertEquals("1,200.00", run(mapOf("missed" to "1")).items[2].second) }
    @Test fun badDay() { assertThrows(InputError::class.java) { run(mapOf("missed" to "31")) } }
}
