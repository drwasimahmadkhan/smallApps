package com.smallapps.billreminders

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }
    @Test fun summary() {
        // Unpaid 8,500 + 2,400 + 900 + 1,500 = 13,300; mobile (14 Dec) is overdue; gas (18 Dec) and electricity (22 Dec) fall within 7 days.
        val o = run()
        assertEquals("4 bills, 13,300.00", o.items[0].second); assertEquals("Mobile postpaid", o.items[1].second); assertEquals("1,500.00", o.items[2].second)
        assertEquals("10,900.00", o.items[3].second); assertEquals("Gas, Friday, 18 December 2026", o.items[4].second)
    }
    @Test fun rows() { val o = run(); assertEquals(listOf("Internet", "2026-12-10", "Paid", "3,000.00"), o.rows[0]); assertEquals("2 days late", o.rows[1][2]); assertEquals("in 2 days", o.rows[2][2]) }
    @Test fun allPaid() { val o = run(mapOf("bills" to "Gas, 2026-12-18, paid")); assertEquals("0 bills, 0.00", o.items[0].second); assertEquals("Nothing ahead", o.items[4].second) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseBills("Gas") }
        assertThrows(InputError::class.java) { parseBills("Gas, 2026-12-32, 100") }
        assertThrows(InputError::class.java) { parseBills("Gas, 2026-12-30, -100") }
    }
}
