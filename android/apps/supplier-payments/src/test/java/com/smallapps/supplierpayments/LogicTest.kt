package com.smallapps.supplierpayments

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    val d = buildSpec().defaults() + ("today" to "2026-12-16")
    @Test fun defaults() {
        val o = buildSpec().compute(d)
        assertEquals("121,000", o.items[0].second); assertEquals("45,000 on 2 bills", o.items[1].second); assertEquals("36,000", o.items[2].second)
        assertEquals("Ahmed Traders (75,000)", o.items[3].second)
        assertEquals(listOf("City Packaging", "10,000", "2026-12-01", "15 days late"), o.rows[0]); assertEquals("In 4 days", o.rows[2][3]); assertEquals(4, o.rows.size)
    }
    @Test fun overpaid() { assertThrows(InputError::class.java) { parseBills("A, 100, 200, 2026-01-01") } }
}
