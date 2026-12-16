package com.smallapps.billreminders

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }
    @Test fun summary() { val o = run(); assertEquals("4 bills, 13,300.00", o.items[0].second); assertEquals("Mobile postpaid", o.items[1].second); assertEquals("Gas, Friday, 18 December 2026", o.items[2].second) }
    @Test fun rows() { val o = run(); assertEquals(listOf("Internet", "2026-12-10", "Paid", "3,000.00"), o.rows[0]); assertEquals("2 days late", o.rows[1][2]) }
    @Test fun bad() { assertThrows(InputError::class.java) { parseBills("Gas") } }
}
