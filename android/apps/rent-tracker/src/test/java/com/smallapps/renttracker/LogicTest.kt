package com.smallapps.renttracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("now" to "2026-12") + m) }
    @Test fun owed() {
        // Jul-Dec = 6 x 45,000 = 270,000 due; paid 45,000 x 4 + 40,000 = 220,000; 50,000 still due.
        val o = run(); assertEquals("50,000 still due", o.items[0].second); assertEquals("220,000", o.items[2].second); assertEquals("270,000", o.items[3].second)
        assertEquals(listOf("2026-10", "45,000", "40,000", "5,000"), o.rows[3])
    }
    @Test fun increase() { val o = run(mapOf("now" to "2027-07", "paid" to "")); assertEquals("49,500", o.items[1].second); assertEquals(13, o.rows.size) }
    @Test fun ahead() {
        assertEquals("5,000 paid ahead", run(mapOf("now" to "2026-07", "paid" to "2026-07 50000")).items[0].second)
        assertEquals("45,000", run(mapOf("now" to "2026-07", "paid" to "2026-06 45000\n2026-07 45000")).items[2].second)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("now" to "2026-06")) }
        assertThrows(InputError::class.java) { run(mapOf("paid" to "2026-07")) }
        assertThrows(InputError::class.java) { run(mapOf("now" to "2099-01")) }
    }

    @Test fun groupedPaymentsAreRead() {
        // "2026-10 40,000" used to split into three parts and was refused.
        val o = run(mapOf("paid" to "2026-07 45,000\n2026-08, 45,000\n2026-09 45000\n2026-10 40,000\n2026-11,45,000"))
        assertEquals("50,000 still due", o.items[0].second); assertEquals("220,000", o.items[2].second)
        assertEquals(listOf("2026-10", "45,000", "40,000", "5,000"), o.rows[3])
        assertEquals("50,000 still due", run(mapOf("paid" to "2026-07 1,80,000\n2026-11 40,000")).items[0].second)
    }
}
