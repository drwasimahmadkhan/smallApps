package com.smallapps.milkdeliverylog

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("month" to "2026-11") + m) }
    @Test fun november() { val o = run(); assertEquals("60 L", o.items[0].second); assertEquals("13,200.00", o.items[1].second); assertEquals("1", o.items[3].second) }
    @Test fun paid() = assertEquals("3,200.00", run(mapOf("paid" to "10000")).items[2].second)
    @Test fun badDay() { assertThrows(InputError::class.java) { run(mapOf("changes" to "31: 1")) } }
    @Test fun badMonth() { assertThrows(InputError::class.java) { run(mapOf("month" to "Nov")) } }
}
